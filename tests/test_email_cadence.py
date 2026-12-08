"""A6: instant alerts are high-threat only and at most one email per item; the weekly review rides in the Monday digest."""
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor  # noqa: E402


def mk(n, title, source="FDA", comp="Quanterix", **kw):
    return {"id": f"id{n}", "competitor": comp, "source": source, "title": title, "url": f"https://x/{n}", "date": "2026-12-08",
            "first_seen": "2026-12-08T10:00:00+00:00", "snippet": "", "signal": [], **kw}


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(monitor, "DATA", tmp_path)
    monkeypatch.setattr(monitor, "today_et", lambda: dt.date(2026, 12, 8))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    monkeypatch.delenv("FORCE_DIGEST", raising=False)
    monitor.BUDGET.reset()
    monitor._TRIAGE_MEM.clear()
    sent = []
    monkeypatch.setattr(monitor, "send_email", lambda subject, page, text, env="DIGEST_RECIPIENTS": sent.append((subject, page, text, env)) or True)
    monkeypatch.setattr(monitor, "ask_claude", lambda *a, **k: None)      # the brief text is not under test
    monkeypatch.setattr(monitor, "regulatory_record", lambda cfg: {})     # weekly() would otherwise call openFDA
    (tmp_path / "state.json").write_text(json.dumps({"alerts_initialized": "x", "alerted": []}), encoding="utf-8")
    yield tmp_path, sent
    monitor.BUDGET.reset()
    monitor._TRIAGE_MEM.clear()


def put_items(tmp, items):
    (tmp / "items.json").write_text(json.dumps(items), encoding="utf-8")


def fake_triage(levels):
    def f(items, cfg, state=None):
        return {i["id"]: {"relevant": levels[i["id"]] != "irrelevant", "threat": "low" if levels[i["id"]] == "irrelevant" else levels[i["id"]], "why": "w"}
                for i in items if i["id"] in levels}
    return f


def test_only_high_threat_items_are_emailed_and_the_rest_are_marked_handled(world, monkeypatch):
    tmp, sent = world
    put_items(tmp, [mk(1, "FDA 510(k) K1: A"), mk(2, "FDA 510(k) K2: B"), mk(3, "FDA 510(k) K3: C"), mk(4, "FDA 510(k) K4: D")])
    monkeypatch.setattr(monitor, "triage_items", fake_triage({"id1": "high", "id2": "medium", "id3": "low", "id4": "irrelevant"}))
    monitor.alerts()
    assert len(sent) == 1 and sent[0][3] == "ALERT_RECIPIENTS"
    assert "K1" in sent[0][0] and all(k not in sent[0][1] for k in ("K2:", "K3:", "K4:"))
    state = json.loads((tmp / "state.json").read_text(encoding="utf-8"))
    assert {"id1", "id2", "id3", "id4"} <= set(state["alerted"])           # medium/low never get emailed later either


def test_at_most_one_email_per_item(world, monkeypatch):
    tmp, sent = world
    put_items(tmp, [mk(1, "FDA 510(k) K1: A")])
    monkeypatch.setattr(monitor, "triage_items", fake_triage({"id1": "high"}))
    monitor.alerts()
    monitor.alerts()                                                        # a second sweep sees the same item
    assert len(sent) == 1
    put_items(tmp, [mk(1, "FDA 510(k) K1: A"), mk(2, "FDA 510(k) K2: B")])
    monkeypatch.setattr(monitor, "triage_items", fake_triage({"id1": "high", "id2": "high"}))
    monitor.alerts()                                                        # only the new item goes out
    assert len(sent) == 2 and "K2" in sent[1][0] and "K1:" not in sent[1][1]


def test_merged_duplicate_ids_count_as_alerted(world, monkeypatch):
    tmp, sent = world
    put_items(tmp, [mk(1, "FDA 510(k) K1: A", ids=["dupA", "dupB"])])
    monkeypatch.setattr(monitor, "triage_items", fake_triage({"id1": "high"}))
    monitor.alerts()
    assert {"dupA", "dupB"} <= set(json.loads((tmp / "state.json").read_text(encoding="utf-8"))["alerted"])


def test_unanswered_item_stays_an_alert_and_no_key_uses_the_rules(world, monkeypatch):
    tmp, sent = world
    put_items(tmp, [mk(1, "FDA 510(k) K1: A")])
    monkeypatch.setattr(monitor, "triage_items", fake_triage({}))          # the AI answered nothing
    monitor.alerts()
    assert len(sent) == 1
    put_items(tmp, [mk(1, "FDA 510(k) K1: A"), mk(2, "FDA 510(k) K2: B")])
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    monkeypatch.setattr(monitor, "triage_items", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no key")))
    monitor.alerts()                                                        # old keyword rules apply without a key
    assert len(sent) == 2


def test_monday_digest_carries_the_weekly_review_in_one_email(world, monkeypatch):
    tmp, sent = world
    put_items(tmp, [mk(1, "Quanterix launches a test", source="News", signal=["launch"])])
    calls = []

    def fake_weekly(embed=False):
        calls.append(embed)
        return ("<h2>Weekly competitive review · 2026-W50</h2><p>WEEKLY-MARKER</p>", "WEEKLY-TEXT")

    monkeypatch.setattr(monitor, "weekly", fake_weekly)
    monitor.digest(with_weekly=True)
    assert calls == [True] and len(sent) == 1                               # one email, not two
    subject, page, text, env = sent[0]
    assert "weekly review" in subject and "WEEKLY-MARKER" in page and "WEEKLY-TEXT" in text


def test_weekdays_without_weekly_send_a_plain_digest(world, monkeypatch):
    tmp, sent = world
    put_items(tmp, [mk(1, "Quanterix launches a test", source="News")])
    monkeypatch.setattr(monitor, "weekly", lambda **k: (_ for _ in ()).throw(AssertionError("not Monday")))
    monitor.digest()
    assert len(sent) == 1 and "weekly review" not in sent[0][0]


def test_weekly_embed_does_not_send_its_own_email(world, monkeypatch):
    tmp, sent = world
    put_items(tmp, [mk(1, "Quanterix launches a test", source="News", signal=["launch"])])
    html, text = monitor.weekly(embed=True)
    assert sent == [] and "Weekly competitive review" in html
    monitor.weekly()                                                        # the standalone (manual) run still sends
    assert len(sent) == 1
