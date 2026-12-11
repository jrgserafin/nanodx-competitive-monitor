"""B8: alert rules in competitors.yaml (company, keyword, source, severity) drive instant alerts; the high-threat definition is the one in DESIGN.md."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor  # noqa: E402

SETTINGS = {"alert_keywords": monitor.DEFAULT_ALERT_KEYWORDS}


def it(co, source, title, **x):
    return {"id": title, "competitor": co, "source": source, "title": title, "snippet": "", **x}


def test_definition_is_read_from_design_md():
    d = monitor.high_threat_definition()
    assert [t for t, _ in d][0].startswith("FDA clearance") and len(d) == 4
    assert [t for t, _ in d][1] == "Funding or acquisitions" and "CPT 0570U" in d[3][1]
    text = (monitor.ROOT / "DESIGN.md").read_text(encoding="utf-8")
    assert all(t in text for t, _ in d)


def test_rules_load_and_bad_ones_are_reported():
    cfg = {"alert_rules": [{"name": "A", "keyword": "CPT code", "severity": "High"}, {"keyword": ["x", "y"], "company": "Abbott", "severity": "low"},
                           {"name": "no severity", "keyword": "z"}, {"name": "nothing to match", "severity": "high"}, {"name": "bad sev", "keyword": "z", "severity": "urgent"}, "text"]}
    rules, bad = monitor.load_alert_rules(cfg)
    assert [r["name"] for r in rules] == ["A", "rule 2"] and rules[0]["severity"] == "high" and rules[1]["keywords"] == ["x", "y"] and rules[1]["company"] == "Abbott"
    assert len(bad) == 4 and any("no severity" in b for b in bad) and any("nothing to match" in b for b in bad) and any("rule 6" in b for b in bad)
    assert monitor.load_alert_rules({}) == ([], [])


def test_a_high_rule_alerts_where_the_default_would_not():
    rules, _ = monitor.load_alert_rules({"alert_rules": [{"name": "CPT", "keyword": ["CPT code"], "severity": "high"}]})
    plain = it("Abbott", "News", "Quiet remarks about conference schedule")
    cpt = it("Abbott", "News", "Payer discusses new CPT code for biomarker panel")
    assert monitor.alert_verdict(plain, SETTINGS, rules) == (False, "")
    ok, why = monitor.alert_verdict(cpt, SETTINGS, rules)
    assert ok and why == "rule: CPT"


def test_a_low_rule_keeps_an_item_in_the_digest():
    rules, _ = monitor.load_alert_rules({"alert_rules": [{"name": "Mute Abbott launches", "company": "Abbott", "keyword": "launch", "severity": "low"}]})
    abbott = it("Abbott", "News", "Abbott launches new sponsorship")
    other = it("Quanterix", "News", "Quanterix launches new sponsorship")
    assert monitor.alert_verdict(abbott, SETTINGS, ()) [0] is True                                  # default definition alerts on "launch"
    ok, why = monitor.alert_verdict(abbott, SETTINGS, rules)
    assert not ok and "Mute Abbott launches" in why and "(low)" in why
    assert monitor.alert_verdict(other, SETTINGS, rules)[0] is True                                  # the rule is for Abbott only


def test_source_filter_and_precedence_and_stale():
    rules, _ = monitor.load_alert_rules({"alert_rules": [{"name": "pubs", "keyword": "GFAP", "source": "Publication", "severity": "high"},
                                                         {"name": "mute", "keyword": "GFAP", "severity": "low"}]})
    pub = it("Quanterix", "Publication", "GFAP in mild TBI")
    news = it("Quanterix", "News", "GFAP in mild TBI")
    assert monitor.alert_verdict(pub, SETTINGS, rules)[0] is True            # high beats low when both match
    assert monitor.alert_verdict(news, SETTINGS, rules)[0] is False           # source rule does not match, the low one does
    assert monitor.alert_verdict(dict(pub, stale=True), SETTINGS, rules) == (False, "old item")


def test_is_alert_without_rules_is_unchanged():
    assert monitor.is_alert(it("Abbott", "FDA", "FDA 510(k) K1: x"), dict(SETTINGS)) is True
    assert monitor.is_alert(it("Abbott", "News", "Abbott hires a new chair"), dict(SETTINGS)) is False
    assert monitor.is_alert(it("Abbott", "News", "Abbott acquires a diagnostics firm"), dict(SETTINGS, _alert_rules=[])) is True


def test_instant_alert_uses_rules_and_says_why(tmp_path, monkeypatch):
    cfg_text = (monitor.ROOT / "competitors.yaml").read_text(encoding="utf-8")
    cfg_text += '\nalert_rules:\n  - {name: "Any CPT code news", keyword: "CPT code", severity: high}\n'
    cfgfile = tmp_path / "competitors.yaml"
    cfgfile.write_text(cfg_text, encoding="utf-8")
    data = tmp_path / "data"
    data.mkdir()
    (data / "items.json").write_text(json.dumps([it("Abbott", "News", "Payer adds CPT code coverage note", url="https://example.org/a", date="2026-12-10", first_seen="2026-12-10T00:00:00+00:00", signal=[])]), encoding="utf-8")
    (data / "state.json").write_text(json.dumps({"alerts_initialized": "x", "alerted": []}), encoding="utf-8")
    monkeypatch.setattr(monitor, "CONFIG", cfgfile)
    monkeypatch.setattr(monitor, "DATA", data)
    monkeypatch.delenv("SEND_EMAIL", raising=False)
    sent = {}
    monkeypatch.setattr(monitor, "send_email", lambda subject, page, text, *a, **k: sent.update(subject=subject, text=text) or True)
    monkeypatch.setattr(monitor, "ai_enabled", lambda: False)
    monkeypatch.setattr(monitor, "ask_claude", lambda *a, **k: "")
    monitor.alerts()
    assert sent and "ALERT" in sent["subject"] and "Why: rule: Any CPT code news" in sent["text"]
