"""Q2: the post-deploy smoke test. The rules (smoke_problems) and the health-issue hand-off are tested with saved observations and a fake
GitHub API; the browser part (observe_site) is run against the locally built site, with a broken variant for each failure it must catch.
The workflow test checks the job exists and runs after the deploy. Browser tests need playwright and `python monitor.py build-site`."""
import datetime as dt
import json
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor  # noqa: E402

UTC = dt.timezone.utc
WED = dt.datetime(2026, 12, 9, 15, 0, tzinfo=UTC)          # a Wednesday
SUN = dt.datetime(2026, 12, 6, 15, 0, tzinfo=UTC)
assert WED.weekday() == 2 and SUN.weekday() == 6


def good(now=WED, hours_old=5):
    return {"console_errors": [], "tabs": {t: True for t in monitor.SMOKE_TABS}, "today": {"status": "12 new items in the last two days · all 140 sources healthy.", "broken": False},
            "items_count": 400, "checked": (now - dt.timedelta(hours=hours_old)).isoformat()}


def test_a_healthy_site_has_no_problems():
    assert monitor.smoke_problems(good(), now=WED) == []


def test_console_errors_are_reported():
    o = good()
    o["console_errors"] = ["Failed to load resource: the server responded with a status of 500", "TypeError: x is undefined"]
    p = monitor.smoke_problems(o, now=WED)
    assert len(p) == 2 and "500" in p[0] and "TypeError" in p[1]


def test_a_tab_that_does_not_open_is_reported():
    o = good()
    o["tabs"]["reports"] = False
    assert monitor.smoke_problems(o, now=WED) == ["The reports tab did not open."]


@pytest.mark.parametrize("today,items,expect", [
    ({"status": "", "broken": False}, 400, "Today is empty"),
    ({"status": "Waiting for the first run.", "broken": False}, 400, "Today is empty"),
    ({"status": "Nothing new in the last two days.", "broken": False}, 0, "no items"),
    ({"status": "x", "broken": True}, 400, "could not be loaded"),
])
def test_an_empty_today_is_reported(today, items, expect):
    o = good()
    o["today"], o["items_count"] = today, items
    p = monitor.smoke_problems(o, now=WED)
    assert len(p) == 1 and expect in p[0]


def test_a_quiet_day_with_data_is_not_a_problem():
    o = good()
    o["today"] = {"status": "Nothing new in the last two days · all 140 sources healthy.", "broken": False}
    assert monitor.smoke_problems(o, now=WED) == []


def test_stale_data_uses_the_dashboards_own_limits():
    assert monitor.stale_limit_hours(WED) == 36 and monitor.stale_limit_hours(SUN) == 84
    assert monitor.smoke_problems(good(WED, 40), now=WED)[0].startswith("The data is stale: the last update was 40 hours ago (limit 36")
    assert monitor.smoke_problems(good(SUN, 40), now=SUN) == []                    # a weekend gap is normal
    assert "stale" in monitor.smoke_problems(good(SUN, 90), now=SUN)[0]
    o = good()
    o["checked"] = None
    assert "timestamp" in monitor.smoke_problems(o, now=WED)[0]


class FakeApi:
    def __init__(self, issues=()):
        self.calls, self.issues = [], list(issues)

    def __call__(self, method, path, json=None):
        self.calls.append((method, path, json))
        if method == "GET":
            return self.issues
        return {"number": 7}


def test_a_failure_opens_or_updates_the_health_issue_and_a_pass_touches_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(monitor, "DATA", tmp_path)
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    (tmp_path / "state.json").write_text(json.dumps({"fail_since": {"Abbott | FDA: x": "2026-12-01"}}), encoding="utf-8")
    bad = good()
    bad["today"] = {"status": "", "broken": False}
    lines = []
    api = FakeApi()
    code = monitor.smoke("https://nanodx.app", observe=lambda u: bad, api=api, now=WED, attempts=2, wait=0, sleep=lambda s: None, out=lines.append)
    assert code == 1 and any("SMOKE PROBLEM: Today is empty" in l for l in lines)
    posts = [c for c in api.calls if c[0] == "POST"]
    assert len(posts) == 1 and posts[0][1] == "/repos/o/r/issues"
    body = posts[0][2]["body"]
    assert "Live site check after deploy: Today is empty" in body and "Abbott | FDA: x: failing for" in body      # the monitor's own problems are kept
    api2 = FakeApi(issues=[{"number": 3}])                                                                          # an issue is already open: it is updated
    monitor.smoke("https://nanodx.app", observe=lambda u: bad, api=api2, now=WED, attempts=1, wait=0, out=lambda m: None)
    assert [c[0] for c in api2.calls] == ["GET", "PATCH"] and api2.calls[1][1] == "/repos/o/r/issues/3"
    api3 = FakeApi(issues=[{"number": 3}])
    assert monitor.smoke("https://nanodx.app", observe=lambda u: good(), api=api3, now=WED, attempts=1, out=lines.append) == 0
    assert api3.calls == []                                                                                        # a pass never closes the issue


def test_a_failed_look_is_repeated_before_it_counts(monkeypatch):
    looks = []

    def observe(u):
        looks.append(1)
        return good() if len(looks) == 3 else dict(good(), items_count=0, today={"status": "x", "broken": True})
    waits = []
    assert monitor.smoke("https://nanodx.app", observe=observe, now=WED, attempts=3, wait=30, sleep=waits.append, out=lambda m: None) == 0
    assert len(looks) == 3 and waits == [30, 30]


def test_a_crashing_check_is_a_problem_not_a_traceback():
    def boom(u):
        raise RuntimeError("net::ERR_NAME_NOT_RESOLVED")
    lines = []
    assert monitor.smoke("https://nanodx.app", observe=boom, now=WED, attempts=1, out=lines.append) == 1
    assert any("could not be checked: net::ERR_NAME_NOT_RESOLVED" in l for l in lines)


def test_the_workflow_runs_the_smoke_test_after_the_deploy():
    wf = yaml.safe_load((Path(__file__).resolve().parent.parent / ".github" / "workflows" / "monitor.yml").read_text(encoding="utf-8"))
    job = wf["jobs"]["smoke"]
    assert job["needs"] == "deploy"
    steps = " ".join(str(s.get("run", "")) for s in job["steps"])
    assert "playwright install" in steps and "monitor.py smoke --url https://nanodx.app" in steps
    assert wf["permissions"]["issues"] == "write"


# ---- the browser part, against the locally built site
ua = None
try:
    pytest.importorskip("playwright")
    import ui_audit as ua  # noqa: E402
except Exception:  # pragma: no cover
    pass
needs_site = pytest.mark.skipif(ua is None or not (ua.SITE / "index.html").exists(), reason="run python monitor.py build-site first")


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


def fresh_now():
    h = json.loads((ua.SITE / "data" / "health.json").read_text(encoding="utf-8"))["checked"]
    return dt.datetime.fromisoformat(h.replace("Z", "+00:00")) + dt.timedelta(hours=1)


@needs_site
def test_the_real_dashboard_passes(site):
    obs = monitor.observe_site(site)
    assert obs["console_errors"] == [] and all(obs["tabs"].values()) and len(obs["tabs"]) == 7 and obs["items_count"] > 0
    assert monitor.smoke_problems(obs, now=fresh_now()) == []


@needs_site
def test_a_console_error_is_caught(site):
    obs = monitor.observe_site(site, setup=lambda pg: pg.add_init_script("setTimeout(function(){ console.error('smoke test planted error'); }, 500)"))
    assert any("planted error" in e for e in monitor.smoke_problems(obs, now=fresh_now()))


@needs_site
def test_an_empty_site_is_caught(site):
    def setup(pg):
        pg.route("**/data/items.json*", lambda r: r.fulfill(status=200, content_type="application/json", body="[]"))
    obs = monitor.observe_site(site, setup=setup)
    assert obs["items_count"] == 0
    assert any("Today is empty" in p or "no items" in p for p in monitor.smoke_problems(obs, now=fresh_now()))


@needs_site
def test_old_data_is_caught(site):
    def setup(pg):
        pg.route("**/data/health.json*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({"checked": "2026-01-01T00:00:00+00:00", "sources": []})))
    obs = monitor.observe_site(site, setup=setup)
    assert any("stale" in p for p in monitor.smoke_problems(obs, now=fresh_now()))
