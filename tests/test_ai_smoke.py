"""R6: `python monitor.py ai-smoke` and the cached weekly battlecards. The API is mocked; no key or network is used."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor  # noqa: E402

CONTEXT = "SECRET-CONTEXT-TEXT-12345 about the company"


def mk(n, comp="Quanterix", sig=None):
    return {"id": f"id{n}", "competitor": comp, "source": "News", "title": f"Headline number {n} about {comp}", "url": f"https://example.org/{n}",
            "date": "2026-12-01", "first_seen": "2026-12-02T00:00:00+00:00", "snippet": "", "signal": sig or []}


class FakeAPI:
    """Stands in for requests.post. Triage prompts get a JSON array; battlecard prompts get a card; anything else a short brief."""

    def __init__(self):
        self.calls = []

    def __call__(self, url, **kw):
        body = kw["json"]
        self.calls.append(body)
        prompt = body["messages"][0]["content"]
        if "one JSON object per item" in prompt:
            n = len([ln for ln in prompt.splitlines() if ln[:1].isdigit() and ". [" in ln])
            text = json.dumps([{"n": k, "relevant": True, "threat": "medium", "why": "SECRET-WHY"} for k in range(1, n + 1)])
        elif "Build a battlecard" in prompt:
            text = json.dumps({"summary": "A summary.", "threat_level": "high", "threat_reason": "SECRET-REASON", "recent_moves": ["m [1]"],
                               "strengths": ["s"], "weaknesses": ["w"], "talk_track": ["t"]})
        else:
            text = "SECRET-BRIEF text of the brief. It has two sentences."

        class R:
            def raise_for_status(self): pass

            def json(self_inner):
                return {"content": [{"type": "text", "text": text}], "usage": {"input_tokens": 1000, "output_tokens": 200}}
        return R()


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(monitor, "DATA", tmp_path)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.delenv("COMPANY_CONTEXT", raising=False)
    monitor.BUDGET.reset()
    monitor._TRIAGE_MEM.clear()
    api = FakeAPI()
    monkeypatch.setattr(monitor.requests, "post", api)
    (tmp_path / "items.json").write_text(json.dumps([mk(1), mk(2), mk(3), mk(4)]), encoding="utf-8")
    yield api, tmp_path
    monitor.BUDGET.reset()
    monitor._TRIAGE_MEM.clear()


def run(**kw):
    lines = []
    code = monitor.ai_smoke(out=lines.append, **kw)
    return code, "\n".join(lines)


def test_no_key_calls_nothing_and_says_so(world, monkeypatch):
    api, tmp = world
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    code, text = run()
    assert code == 0 and "ANTHROPIC_API_KEY is not set" in text and "nothing was called" in text
    assert api.calls == [] and sorted(p.name for p in tmp.iterdir()) == ["items.json"]


def test_with_a_key_it_triages_three_items_writes_one_brief_and_prints_the_cost(world):
    api, tmp = world
    monkeypatch_cfg = monitor.load_config()
    code, text = run()
    assert code == 0
    assert len(api.calls) == 2                                           # one triage call for 3 items, one brief call
    assert "triage: 3 of 3 item(s) answered" in text and "brief: written" in text
    assert "ai-smoke cost: $" in text and "2 call(s)" in text
    assert api.calls[0]["model"] == monkeypatch_cfg["settings"]["ai_triage_model"] and api.calls[1]["model"] == monkeypatch_cfg["settings"]["ai_model"]
    assert "id4" not in json.dumps(api.calls[0])                         # only the 3 newest items are sent
    assert sorted(p.name for p in tmp.iterdir()) == ["items.json"]       # nothing written to data/ by the command itself


def test_publish_strategy_off_withholds_threats_and_brief_text(world):
    api, _ = world
    code, text = run()
    assert "SECRET-WHY" not in text and "SECRET-BRIEF" not in text and "threat=" not in text and "withheld" in text


def test_show_prints_them_on_a_local_run_and_is_refused_in_actions(world, monkeypatch):
    code, text = run(show=True)
    assert "SECRET-WHY" in text and "SECRET-BRIEF" in text and "threat=medium" in text
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    api, _ = world
    before = len(api.calls)
    code, text = run(show=True)
    assert code == 2 and "refused" in text and len(api.calls) == before


def test_company_context_goes_into_every_prompt_but_never_into_output_or_files(world, monkeypatch):
    api, tmp = world
    monkeypatch.setenv("COMPANY_CONTEXT", CONTEXT)
    code, text = run()
    assert all(CONTEXT in c["system"] for c in api.calls) and len(api.calls) == 2
    assert CONTEXT not in text and "set" in text
    for f in tmp.rglob("*"):
        if f.is_file():
            assert CONTEXT not in f.read_text(encoding="utf-8")
    monkeypatch.delenv("COMPANY_CONTEXT")
    api.calls.clear()
    monitor._TRIAGE_MEM.clear()
    run()
    assert all(CONTEXT not in c["system"] and "NanoDx" in c["system"] for c in api.calls)


def test_a_cost_cap_stops_the_calls(world, monkeypatch):
    api, _ = world
    real = monitor.load_config
    monkeypatch.setattr(monitor, "load_config", lambda: {**real(), "settings": {**real()["settings"], "ai_cap_run_usd": 0.0001}})
    code, text = run()
    assert api.calls == [] and "cost cap stopped a call" in text and code == 1


# ------------------------------------------------------------ battlecards: direct competitors only, cached
def cfg_with(publish):
    c = monitor.load_config()
    c["settings"] = {**c["settings"], "publish_strategy": publish}
    return c


def test_battlecards_are_built_for_direct_competitors_only(world):
    api, _ = world
    cfg = cfg_with(True)
    direct = monitor.direct_names(cfg)
    assert direct and len(direct) < len(cfg["competitors"])
    history = [mk(n, c) for n, c in enumerate(direct + [c["name"] for c in cfg["competitors"] if c["name"] not in direct][:3])]
    cards, private = monitor.build_battlecards(cfg, history, {}, monitor.today_et(), {})
    assert set(cards) == set(direct) and private == {}
    assert len(api.calls) == len(direct)


def test_same_inputs_make_no_new_call_when_strategy_may_be_published(world):
    api, _ = world
    cfg = cfg_with(True)
    name = monitor.direct_names(cfg)[0]
    history = [mk(1, name)]
    cards, _ = monitor.build_battlecards(cfg, history, {}, monitor.today_et(), {})
    first = len(api.calls)
    cards, _ = monitor.build_battlecards(cfg, history, {}, monitor.today_et(), cards)
    assert len(api.calls) == first                                       # cached
    cards, _ = monitor.build_battlecards(cfg, history + [mk(2, name)], {}, monitor.today_et(), cards)
    assert len(api.calls) == first + 1                                   # a new item changes the inputs: one rebuilt card


def test_with_publish_strategy_off_strategy_stays_out_of_the_public_card(world):
    api, _ = world
    cfg = cfg_with(False)
    name = monitor.direct_names(cfg)[0]
    cards, private = monitor.build_battlecards(cfg, [mk(1, name)], {}, monitor.today_et(), {})
    assert set(monitor.STRATEGY_KEYS).isdisjoint(cards[name]) and cards[name]["strategy_emailed"]
    assert private[name]["threat_level"] == "high"
    assert "SECRET-REASON" not in json.dumps(cards)                      # the public file never carries it
    n = len(api.calls)
    monitor.build_battlecards(cfg, [mk(1, name)], {}, monitor.today_et(), cards)
    assert len(api.calls) == 2 * n                                   # the private part cannot be cached in a public repo, so it is asked for again


def test_no_key_builds_nothing(world, monkeypatch):
    api, _ = world
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    cards, private = monitor.build_battlecards(cfg_with(True), [mk(1)], {}, monitor.today_et(), {"x": {}})
    assert cards == {"x": {}} and private == {} and api.calls == []
