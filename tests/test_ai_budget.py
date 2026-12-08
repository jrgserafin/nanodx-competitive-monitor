"""A4: model settings, per-run and per-month cost caps, usage stored as numbers, and no-key behaviour. API is mocked."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor  # noqa: E402


class FakeResp:
    def __init__(self, usage):
        self._u = usage

    def raise_for_status(self):
        pass

    def json(self):
        return {"content": [{"type": "text", "text": "ok"}], "usage": self._u}


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setattr(monitor, "DATA", tmp_path)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    monitor.BUDGET.reset()
    sent = []

    def post(url, **kw):
        sent.append(kw["json"])
        return FakeResp({"input_tokens": 1_000_000, "output_tokens": 100_000})   # $4 + $2 on Opus 5.5 = $6

    monkeypatch.setattr(monitor.requests, "post", post)
    yield sent
    monitor.BUDGET.reset()


def cfg(**over):
    c = monitor.load_config()
    c["settings"].update(over)
    return c


def test_defaults_and_yaml_models():
    c = monitor.load_config()
    s = c["settings"]
    assert s["ai_model"] == "claude-opus-5-5" and s["ai_triage_model"] == "claude-haiku-5-5"
    assert s["ai_cap_run_usd"] == 8 and s["ai_cap_month_usd"] == 150


def test_model_is_configurable_per_call(api):
    c = cfg()
    assert monitor.ask_claude("s", "p", c) == "ok"
    assert api[-1]["model"] == "claude-opus-5-5"
    assert monitor.ask_claude("s", "p", c, model=c["settings"]["ai_triage_model"], max_tokens=10) == "ok"
    assert api[-1]["model"] == "claude-haiku-5-5"
    assert monitor.ask_claude("s", "p", cfg(ai_model="claude-sonnet-5-5")) in ("ok", None)


def test_cost_is_computed_from_usage(api):
    monitor.ask_claude("s", "p", cfg())
    assert monitor.BUDGET.run_usd == pytest.approx(6.0)             # 1M in at $4 + 0.1M out at $20


def test_per_run_cap_stops_calls(api):
    c = cfg(ai_cap_run_usd=8)
    assert monitor.ask_claude("s", "p", c, max_tokens=1000) == "ok"          # $6 spent
    assert monitor.ask_claude("s", "p", c, max_tokens=200_000) is None       # worst case would add $4+ -> over $8
    assert len(api) == 1                                                      # the second call never reached the API
    assert "per-run cap" in monitor.BUDGET.capped


def test_monthly_cap_stops_calls_across_runs(api, tmp_path):
    month = monitor.now_utc().strftime("%Y-%m")
    (tmp_path / "state.json").write_text(json.dumps({"ai_usage": {"month": month, "month_usd": 149.5}}), encoding="utf-8")
    assert monitor.ask_claude("s", "p", cfg(), max_tokens=30000) is None     # worst case $0.60 would pass $150
    assert monitor.BUDGET.capped
    assert api == [] and "monthly cap" in monitor.BUDGET.capped


def test_new_month_resets_the_monthly_total(api, tmp_path):
    (tmp_path / "state.json").write_text(json.dumps({"ai_usage": {"month": "1999-01", "month_usd": 149.9}}), encoding="utf-8")
    assert monitor.ask_claude("s", "p", cfg(), max_tokens=1000) == "ok"


def test_usage_is_stored_as_numbers_in_state(api, tmp_path):
    monitor.ask_claude("s", "p", cfg())
    monitor.save_state({"digested": ["x"]})
    st = json.loads((tmp_path / "state.json").read_text(encoding="utf-8"))
    u = st["ai_usage"]
    assert st["digested"] == ["x"]
    assert u["month_usd"] == pytest.approx(6.0) and u["calls_this_run"] == 1
    assert u["by_model"]["claude-opus-5-5"]["input_tokens"] == 1_000_000
    assert all(isinstance(v, (int, float, str, dict)) for v in u.values())
    assert "test-key" not in json.dumps(st)                                  # numbers only, never a secret


def test_unknown_model_is_priced_at_the_dearest_rate(api):
    monitor.ask_claude("s", "p", cfg(ai_model="some-future-model"))
    assert monitor.BUDGET.run_usd == pytest.approx(6.0)


def test_no_key_everything_still_works(tmp_path, monkeypatch):
    monkeypatch.setattr(monitor, "DATA", tmp_path)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monitor.BUDGET.reset()

    def boom(*a, **k):
        raise AssertionError("no key: the API must not be called")

    monkeypatch.setattr(monitor.requests, "post", boom)
    assert monitor.ask_claude("s", "p", cfg()) is None
    monitor.save_state({"a": 1})
    assert "ai_usage" not in json.loads((tmp_path / "state.json").read_text(encoding="utf-8"))
    assert monitor.BUDGET.run_usd == 0
