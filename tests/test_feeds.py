"""C5: public feed (RSS and JSON) of high-signal items, and an optional Slack webhook that only runs when SLACK_WEBHOOK_URL exists."""
import datetime as dt
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor  # noqa: E402

TODAY = dt.date(2026, 12, 11)
NOW = dt.datetime(2026, 12, 11, 15, 0, tzinfo=dt.timezone.utc)


def it(n, title, days_ago, signal=("FDA", "510(k)"), **x):
    d = (TODAY - dt.timedelta(days=days_ago)).isoformat()
    return {"id": f"f{n}", "competitor": "Abbott", "source": "News", "title": title, "url": f"https://example.org/f{n}", "date": d, "first_seen": d + "T08:00:00+00:00",
            "snippet": "", "signal": list(signal), **x}


ITEMS = [it(1, "Abbott gets <FDA> clearance & more", 1, snippet="Applicant: Abbott. Decision: SE."), it(2, "Older flagged item", 20), it(3, "Not flagged", 1, signal=()),
         it(4, "Stale flagged", 1, stale=True), dict(it(5, "Future event", 1), event=True), dict(it(6, "No link", 1), url=""), it(7, "Too old", 90)]


def test_feed_contains_only_current_flagged_items_newest_first():
    rows = monitor.feed_items(ITEMS, TODAY)
    assert [r["id"] for r in rows] == ["f1", "f2"]
    many = [it(100 + n, f"Item {n}", n % 30) for n in range(80)]
    assert len(monitor.feed_items(many, TODAY)) == monitor.FEED_MAX


def test_rss_is_well_formed_and_escapes_markup():
    rows = monitor.feed_items(ITEMS, TODAY)
    root = ET.fromstring(monitor.build_rss(rows, NOW))
    ch = root.find("channel")
    assert root.tag == "rss" and root.get("version") == "2.0" and ch.find("title").text and ch.find("link").text == "https://nanodx.app/"
    items = ch.findall("item")
    assert len(items) == 2 and items[0].find("title").text == "Abbott: Abbott gets <FDA> clearance & more"
    assert items[0].find("link").text == "https://example.org/f1" and items[0].find("guid").get("isPermaLink") == "false" and items[0].find("pubDate").text.endswith("+0000")
    assert "Flagged for FDA, 510(k)" in items[0].find("description").text and "Applicant: Abbott" in items[0].find("description").text
    assert "threat" not in monitor.build_rss(rows, NOW).lower()


def test_json_feed_follows_the_spec_fields():
    feed = json.loads(monitor.build_json_feed(monitor.feed_items(ITEMS, TODAY)))
    assert feed["version"] == "https://jsonfeed.org/version/1.1" and feed["feed_url"] == "https://nanodx.app/feed.json" and len(feed["items"]) == 2
    first = feed["items"][0]
    assert first["id"] == "f1" and first["url"] == "https://example.org/f1" and first["date_published"] == "2026-12-10T12:00:00Z" and "FDA" in first["tags"] and "Abbott" in first["tags"]


def test_build_site_writes_both_feeds_and_the_page_advertises_them():
    monitor.build_site()
    site = Path(__file__).resolve().parent.parent / "_site"
    ET.fromstring((site / "feed.xml").read_text(encoding="utf-8"))
    assert json.loads((site / "feed.json").read_text(encoding="utf-8"))["version"].endswith("1.1")
    page = (site / "index.html").read_text(encoding="utf-8")
    assert 'href="feed.xml"' in page and 'href="feed.json"' in page


class Resp:
    def __init__(self, code=200):
        self.status_code = code


def test_slack_does_nothing_without_the_secret():
    called = []
    assert monitor.send_slack(ITEMS[:1], env={}, post=lambda *a, **k: called.append(1)) is False and called == []
    assert monitor.send_slack([], env={"SLACK_WEBHOOK_URL": "https://hooks.slack.com/services/T0/B0/x"}, post=lambda *a, **k: called.append(1)) is False and called == []


def test_slack_posts_one_message_with_public_data_only(capsys):
    sent = []
    url = "https://hooks.slack.com/services/T000/B000/SECRETPART"
    rows = [dict(it(n, f"Headline {n}", 1), competitor="Abbott") for n in range(12)]
    ok = monitor.send_slack(rows, env={"SLACK_WEBHOOK_URL": url}, post=lambda u, **k: sent.append((u, k)) or Resp(200))
    assert ok is True and len(sent) == 1 and sent[0][0] == url
    text = sent[0][1]["json"]["text"]
    assert text.startswith("*12 competitive alerts*") and "<https://example.org/f0|Headline 0>" in text and "and 2 more on the dashboard" in text and text.count("•") == 10
    out = capsys.readouterr()
    assert "SECRETPART" not in out.out + out.err                                     # the address is never printed


def test_slack_refuses_other_addresses_and_survives_errors(capsys):
    called = []
    assert monitor.send_slack(ITEMS[:1], env={"SLACK_WEBHOOK_URL": "https://example.org/hook"}, post=lambda *a, **k: called.append(1)) is False and called == []
    assert "not a Slack incoming webhook" in capsys.readouterr().err

    def boom(*a, **k):
        raise RuntimeError("network down https://hooks.slack.com/services/T000/B000/SECRETPART")
    assert monitor.send_slack(ITEMS[:1], env={"SLACK_WEBHOOK_URL": "https://hooks.slack.com/services/T000/B000/SECRETPART"}, post=boom) is False
    err = capsys.readouterr().err
    assert "RuntimeError" in err and "SECRETPART" not in err
    assert monitor.send_slack(ITEMS[:1], env={"SLACK_WEBHOOK_URL": "https://hooks.slack.com/services/T000/B000/x"}, post=lambda *a, **k: Resp(500)) is False


def test_alerts_posts_to_slack_only_when_the_secret_exists(tmp_path, monkeypatch):
    cfg_text = (monitor.ROOT / "competitors.yaml").read_text(encoding="utf-8")
    cfgfile = tmp_path / "competitors.yaml"
    cfgfile.write_text(cfg_text, encoding="utf-8")
    data = tmp_path / "data"
    data.mkdir()
    alert_item = dict(it(1, "Abbott receives FDA clearance for a new test", 0), source="FDA", signal=["FDA"])
    for secret in (None, "https://hooks.slack.com/services/T0/B0/zzz"):
        (data / "items.json").write_text(json.dumps([alert_item]), encoding="utf-8")
        (data / "state.json").write_text(json.dumps({"alerts_initialized": "x", "alerted": []}), encoding="utf-8")
        monkeypatch.setattr(monitor, "CONFIG", cfgfile)
        monkeypatch.setattr(monitor, "DATA", data)
        monkeypatch.setattr(monitor, "send_email", lambda *a, **k: False)
        monkeypatch.setattr(monitor, "ai_enabled", lambda: False)
        monkeypatch.setattr(monitor, "ask_claude", lambda *a, **k: "")
        posts = []
        monkeypatch.setattr(monitor.session, "post", lambda u, **k: posts.append((u, k)) or Resp(200))
        if secret:
            monkeypatch.setenv("SLACK_WEBHOOK_URL", secret)
        else:
            monkeypatch.delenv("SLACK_WEBHOOK_URL", raising=False)
        monitor.alerts()
        assert len(posts) == (1 if secret else 0)
