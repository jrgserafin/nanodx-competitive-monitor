"""A5: AI relevance triage + threat level, cached by item id. The API is mocked; no key or network is used."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor  # noqa: E402


def item(n, title, comp="Quanterix"):
    return {"id": f"id{n}", "competitor": comp, "source": "News", "title": title, "url": f"https://x/{n}",
            "date": "2026-12-01", "first_seen": "2026-12-02T00:00:00+00:00", "snippet": "", "signal": []}


class Fake:
    """Fake of requests.post: answers triage prompts from a table keyed by item title text."""

    def __init__(self, answers, usage=None):
        self.answers, self.calls = answers, []
        self.usage = usage or {"input_tokens": 2000, "output_tokens": 300}

    def __call__(self, url, **kw):
        body = kw["json"]
        self.calls.append(body)
        prompt = body["messages"][0]["content"]
        rows = []
        for line in prompt.splitlines():
            head, _, rest = line.partition(". [")
            if head.isdigit() and rest:
                title = rest.split("] ", 1)[1]
                for key, (rel, threat) in self.answers.items():
                    if key in title:
                        rows.append({"n": int(head), "relevant": rel, "threat": threat, "why": f"why {key}"})
        outer = self

        class R:
            def raise_for_status(self): pass

            def json(self):
                return {"content": [{"type": "text", "text": "Here you go:\n" + json.dumps(rows)}], "usage": outer.usage}

        return R()


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(monitor, "DATA", tmp_path)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    monitor.BUDGET.reset()
    monitor._TRIAGE_MEM.clear()
    cfg = monitor.load_config()
    yield cfg, tmp_path
    monitor.BUDGET.reset()
    monitor._TRIAGE_MEM.clear()


def install(monkeypatch, answers):
    f = Fake(answers)
    monkeypatch.setattr(monitor.requests, "post", f)
    return f


def test_parse_handles_noise_and_bad_rows():
    items = [item(1, "a"), item(2, "b")]
    text = 'sure\n[{"n":1,"relevant":true,"threat":"HIGH","why":"w"},{"n":9,"relevant":true,"threat":"low"},' \
           '{"n":2,"relevant":"yes","threat":"low"}]'
    out = monitor.parse_triage(text, items)
    assert out == {"id1": {"relevant": True, "threat": "high", "why": "w"}}      # bad index and non-boolean dropped
    assert monitor.parse_triage("not json at all", items) == {}
    assert monitor.parse_triage("[1,2", items) == {}


def test_each_new_item_gets_relevance_threat_and_why(env, monkeypatch):
    cfg, _ = env
    cfg["settings"]["publish_strategy"] = True
    f = install(monkeypatch, {"FDA clearance": (True, "high"), "stock chatter": (False, "low")})
    items = [item(1, "Quanterix gets FDA clearance"), item(2, "Weekly stock chatter roundup")]
    res = monitor.triage_items(items, cfg)
    assert res["id1"] == {"relevant": True, "threat": "high", "why": "why FDA clearance"}
    assert res["id2"]["relevant"] is False
    assert f.calls[0]["model"] == "claude-haiku-5-5"                      # the triage model, not the brief model
    assert "high = a direct competitor" in f.calls[0]["messages"][0]["content"]   # DESIGN.md definitions are in the prompt


def test_results_are_cached_by_item_id(env, monkeypatch):
    cfg, tmp = env
    cfg["settings"]["publish_strategy"] = True
    f = install(monkeypatch, {"FDA": (True, "high")})
    state = {}
    items = [item(1, "Quanterix gets FDA nod")]
    monitor.triage_items(items, cfg, state)
    monitor.triage_items(items, cfg, state)
    monitor._TRIAGE_MEM.clear()
    monitor.triage_items(items, cfg, state)                              # a new process would read the state cache
    assert len(f.calls) == 1 and state["triage"]["id1"]["t"] == "high"


def test_public_repo_never_stores_threat_or_why(env, monkeypatch):
    cfg, _ = env                                                          # publish_strategy defaults to False
    install(monkeypatch, {"FDA": (True, "high"), "chatter": (False, "low")})
    state = {}
    monitor.triage_items([item(1, "Quanterix FDA nod"), item(2, "stock chatter")], cfg, state)
    assert state["triage"]["id1"] == {"r": True}                          # no threat, no why in the committed file
    assert state["triage"]["id2"] == {"r": False}


def test_irrelevant_items_move_to_filtered_list_and_stay_hidden(env, monkeypatch):
    cfg, tmp = env
    install(monkeypatch, {"FDA": (True, "high"), "chatter": (False, "low")})
    history = [item(1, "Quanterix FDA nod"), item(2, "stock chatter"), item(3, "old item", comp="Roche")]
    kept = monitor.apply_triage(history, {"id1", "id2"}, cfg)
    assert [h["id"] for h in kept] == ["id1", "id3"]                      # id3 was not new, so it is never judged
    audit = json.loads((tmp / "filtered.json").read_text(encoding="utf-8"))
    assert [a["id"] for a in audit] == ["id2"] and audit[0]["reason"] == "AI triage: not relevant"
    assert json.loads((tmp / "state.json").read_text(encoding="utf-8"))["triage"]["id2"] == {"r": False}


def test_fail_open_when_the_ai_does_not_answer_or_there_is_no_key(env, monkeypatch):
    cfg, tmp = env
    install(monkeypatch, {})                                              # the model answers nothing useful
    history = [item(1, "anything")]
    assert monitor.apply_triage(history, {"id1"}, cfg) == history
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    monkeypatch.setattr(monitor.requests, "post", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no key, no call")))
    assert monitor.apply_triage(history, {"id1"}, cfg) == history
    assert monitor.triage_items(history, cfg) == {}


def test_cost_of_triage_is_logged(env, monkeypatch, capsys):
    cfg, _ = env
    install(monkeypatch, {"x": (True, "low")})
    monitor.triage_items([item(1, "x one")], cfg)
    out = capsys.readouterr().out
    assert "Triage: 1 item(s) sent to claude-haiku-5-5" in out and "cost $" in out
    assert monitor.BUDGET.run_usd == pytest.approx((2000 * 0.10 + 300 * 0.50) / 1e6)


def test_batches_of_25_and_cost_cap_leaves_items_visible(env, monkeypatch):
    cfg, _ = env
    f = install(monkeypatch, {"item": (True, "low")})
    monitor.triage_items([item(n, f"item {n}") for n in range(60)], cfg)
    assert len(f.calls) == 3                                              # 25 + 25 + 10
    cfg["settings"]["ai_cap_run_usd"] = 0.0000001                         # cap reached: no more calls, nothing hidden
    monitor._TRIAGE_MEM.clear()
    f2 = install(monkeypatch, {"item": (False, "low")})
    assert monitor.apply_triage([item(99, "item 99")], {"id99"}, cfg)[0]["id"] == "id99"
    assert f2.calls == []
