"""A1: a digest is never emailed twice on the same ET day."""
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor  # noqa: E402

DAY = dt.date(2026, 12, 8)


def test_guard_function():
    assert monitor.digest_already_sent({"digest_emailed_day": "2026-12-08"}, "2026-12-08", {})
    assert not monitor.digest_already_sent({"digest_emailed_day": "2026-12-07"}, "2026-12-08", {})
    assert not monitor.digest_already_sent({}, "2026-12-08", {})
    assert not monitor.digest_already_sent({"digest_emailed_day": "2026-12-08"}, "2026-12-08", {"FORCE_DIGEST": "true"})


def _setup(tmp_path, monkeypatch):
    data = tmp_path / "data"
    data.mkdir()
    (data / "items.json").write_text(json.dumps([{
        "id": "a1", "competitor": "Quanterix", "source": "News", "title": "Quanterix launches a test",
        "url": "https://example.com/a", "date": DAY.isoformat(), "first_seen": "2026-12-08T10:00:00+00:00",
        "snippet": "", "signal": ["launch"]}]), encoding="utf-8")
    monkeypatch.setattr(monitor, "DATA", data)
    monkeypatch.setattr(monitor, "today_et", lambda: DAY)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("FORCE_DIGEST", raising=False)
    return data


def test_second_digest_same_day_sends_nothing(tmp_path, monkeypatch):
    data = _setup(tmp_path, monkeypatch)
    sent = []
    monkeypatch.setattr(monitor, "send_email", lambda *a, **k: sent.append(a[0]) or True)
    monitor.digest()
    state = json.loads((data / "state.json").read_text(encoding="utf-8"))
    assert state["digest_emailed_day"] == "2026-12-08" and len(sent) == 1
    monitor.digest()                      # a second trigger (cron backup after the dispatch)
    assert len(sent) == 1
    monkeypatch.setenv("FORCE_DIGEST", "true")   # a manual run may resend
    monitor.digest()
    assert len(sent) == 2


def test_no_claim_when_email_not_sent(tmp_path, monkeypatch):
    data = _setup(tmp_path, monkeypatch)
    monkeypatch.setattr(monitor, "send_email", lambda *a, **k: False)   # email off or failed
    monitor.digest()
    state = json.loads((data / "state.json").read_text(encoding="utf-8"))
    assert "digest_emailed_day" not in state
