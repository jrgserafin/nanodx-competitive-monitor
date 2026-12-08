"""T1: data/status.json holds booleans and run info only, never a secret value."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor  # noqa: E402

BOOL_KEYS = {"email_enabled", "ai_enabled", "patents_enabled", "sec_contact_set"}
ALL_KEYS = BOOL_KEYS | {"last_run_utc", "last_run_mode"}

# values that look like real secrets; none may ever appear in the output
SECRET_ENV = {
    "SEND_EMAIL": "true",
    "GMAIL_USER": "someone@example.com",
    "GMAIL_APP_PASSWORD": "abcd efgh ijkl mnop",
    "DIGEST_RECIPIENTS": "a@example.com,b@example.com",
    "ALERT_RECIPIENTS": "c@example.com",
    "ANTHROPIC_API_KEY": "sk-ant-api03-SECRETVALUE1234567890",
    "PATENTSVIEW_API_KEY": "pv-SECRETVALUE1234567890",
    "SEC_CONTACT": "contact@example.com",
    "COMPANY_CONTEXT": "INTERNAL STRATEGY TEXT DO NOT PUBLISH",
}


def test_keys_and_types():
    s = monitor.build_status("collect", env={})
    assert set(s) == ALL_KEYS
    assert all(isinstance(s[k], bool) for k in BOOL_KEYS)
    assert s["last_run_mode"] == "collect"
    assert s["last_run_utc"].endswith("Z") and len(s["last_run_utc"]) == 20


def test_everything_off_without_secrets():
    s = monitor.build_status("alerts", env={})
    assert not any(s[k] for k in BOOL_KEYS)


def test_no_secret_values_in_output():
    s = monitor.build_status("digest", env=dict(SECRET_ENV))
    text = json.dumps(s)
    for key, value in SECRET_ENV.items():
        if key != "SEND_EMAIL":  # a plain on/off switch, not a secret
            assert value not in text, key
    for fragment in ("sk-ant", "SECRETVALUE", "example.com", "INTERNAL STRATEGY", "abcd"):
        assert fragment not in text


def test_email_needs_switch_credentials_and_recipients():
    base = dict(SECRET_ENV)
    assert monitor.build_status("x", env=base)["email_enabled"] is True
    for missing in ("SEND_EMAIL", "GMAIL_USER", "GMAIL_APP_PASSWORD"):
        env = {k: v for k, v in base.items() if k != missing}
        assert monitor.build_status("x", env=env)["email_enabled"] is False, missing
    no_rcpt = {k: v for k, v in base.items() if k not in ("DIGEST_RECIPIENTS", "ALERT_RECIPIENTS")}
    assert monitor.build_status("x", env=no_rcpt)["email_enabled"] is False
    off = dict(base, SEND_EMAIL="false")
    assert monitor.build_status("x", env=off)["email_enabled"] is False


def test_other_flags_follow_their_secret():
    s = monitor.build_status("x", env=dict(SECRET_ENV))
    assert s["ai_enabled"] is True
    assert s["sec_contact_set"] is True


def test_patents_stay_off_while_the_source_is_unavailable(monkeypatch):
    env = dict(SECRET_ENV)
    monkeypatch.setattr(monitor, "PATENTS_AVAILABLE", False)
    assert monitor.build_status("x", env=env)["patents_enabled"] is False
    monkeypatch.setattr(monitor, "PATENTS_AVAILABLE", True)
    assert monitor.build_status("x", env=env)["patents_enabled"] is True
    assert monitor.build_status("x", env={})["patents_enabled"] is False


def test_write_status_writes_valid_json(tmp_path, monkeypatch):
    for k, v in SECRET_ENV.items():
        monkeypatch.setenv(k, v)
    written = monitor.write_status("weekly", tmp_path)
    on_disk = json.loads((tmp_path / "status.json").read_text(encoding="utf-8"))
    assert on_disk == written
    assert set(on_disk) == ALL_KEYS
    raw = (tmp_path / "status.json").read_text(encoding="utf-8")
    assert "SECRETVALUE" not in raw and "example.com" not in raw
