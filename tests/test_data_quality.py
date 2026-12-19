"""Q3: the weekly data-quality report (counts in data/status.json each Monday) and the Data quality panel on Help.
Fixtures only: no network. The browser tests need playwright and axe-playwright-python and `python monitor.py build-site`."""
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor  # noqa: E402

MONDAY, TUESDAY = dt.date(2026, 12, 7), dt.date(2026, 12, 8)
assert MONDAY.weekday() == 0 and TUESDAY.weekday() == 1


def item(n, title, publisher, days_ago=1, comp="Abbott", **x):
    d = (MONDAY - dt.timedelta(days=days_ago)).isoformat()
    return {"id": f"i{n}", "competitor": comp, "source": "News", "title": title, "url": f"https://example.org/{n}", "date": d,
            "first_seen": d + "T10:00:00+00:00", "publisher": publisher, **x}


def test_source_kind_groups_queries_under_their_source():
    assert monitor.source_kind('News: "Abbott" "TBI" test') == "News"
    assert monitor.source_kind("FDA 510(k) point-of-care scan") == "FDA 510(k) point-of-care scan"
    assert monitor.source_kind("") == "Other"


def test_collect_counters_count_a_rejected_headline_once_and_errors_per_kind():
    state = {}
    h1 = [{"entity": "A", "source": 'News: "a"', "ok": True, "count": 3}, {"entity": "A", "source": "FDA: x", "ok": False, "error": "boom"},
          {"entity": "A", "source": "Patents: y", "ok": True, "skipped": True, "count": 0}]
    monitor.dq_note_collect(state, ["s1", "s2"], h1, "2026-12-01")
    monitor.dq_note_collect(state, ["s2", "s3"], h1, "2026-12-01")          # the next run meets s2 again
    dq = state["dq"]
    assert dq["since"] == "2026-12-01" and len(dq["filtered_ids"]) == 3
    assert dq["errors"] == {"FDA": 2} and dq["checks"] == 4 and dq["collect_runs"] == 2   # skipped sources are not checks


def test_quality_report_counts_clusters_and_ignores_stale_and_old_items():
    items = [item(1, "Abbott launches i-STAT TBI whole blood test in Europe", "Outlet One"),
             item(2, "Abbott launches i-STAT TBI whole blood test in Europe", "Outlet Two"),
             item(3, "Quanterix reports third quarter results", "Outlet Three", comp="Quanterix"),
             item(4, "Old story", "Outlet Four", days_ago=30), item(5, "Stale story", "Outlet Five", stale=True)]
    state = {"dq": {"since": "2026-11-30", "filtered_ids": ["a", "b", "c", "d"], "checks": 40, "errors": {"News": 2, "FDA": 1}, "collect_runs": 12}}
    audit = [{"id": "x", "filtered_at": "2026-12-02T10:00:00+00:00"}, {"id": "y", "filtered_at": "2026-10-01T10:00:00+00:00"}]
    r = monitor.quality_report(state, items, audit, "2026-12-07")
    assert (r["filtered_by_rules"], r["items_checked"], r["stories_clustered"], r["reports_merged"]) == (4, 3, 1, 1)
    assert r["set_aside_by_ai"] == 1 and r["source_checks"] == 40 and r["collect_runs"] == 12
    assert r["errors_by_source"] == {"FDA": 1, "News": 2} and r["since"] == "2026-11-30" and r["week_ending"] == "2026-12-07"


@pytest.fixture
def data(tmp_path, monkeypatch):
    d = tmp_path / "data"
    d.mkdir()
    monkeypatch.setattr(monitor, "DATA", d)
    (d / "items.json").write_text(json.dumps([item(1, "Abbott launches a test in Europe", "Outlet One"), item(2, "Abbott launches a test in Europe", "Outlet Two")]), encoding="utf-8")
    (d / "state.json").write_text(json.dumps({"dq": {"since": "2026-11-30", "filtered_ids": ["a", "b"], "checks": 10, "errors": {"News": 1}, "collect_runs": 3}}), encoding="utf-8")
    (d / "status.json").write_text(json.dumps({"email_enabled": False}), encoding="utf-8")
    return d


def test_only_mondays_write_the_report_and_the_week_restarts(data):
    first = monitor.record_quality(today=TUESDAY)                             # S6: with no report yet, the first one is written at once
    assert first and json.loads((data / "status.json").read_text(encoding="utf-8"))["data_quality"]["week_ending"] == "2026-12-08"
    assert monitor.record_quality(today=TUESDAY) is None                      # with a report in place, only Mondays write one
    assert json.loads((data / "status.json").read_text(encoding="utf-8"))["data_quality"] == first
    r = monitor.record_quality(today=MONDAY)
    st = json.loads((data / "status.json").read_text(encoding="utf-8"))
    assert st["data_quality"] == r and st["email_enabled"] is False and r["filtered_by_rules"] == 0 and r["since"] == "2026-12-08"   # the week restarted after the first report
    assert json.loads((data / "state.json").read_text(encoding="utf-8"))["dq"] == {"since": "2026-12-07"}
    r2 = monitor.record_quality(today=MONDAY)                                 # a second Monday run starts from the empty week
    assert r2["filtered_by_rules"] == 0 and r2["since"] == "2026-12-07"


def test_the_report_survives_the_next_status_write(data):
    monitor.record_quality(today=MONDAY)
    st = monitor.write_status("collect")                                      # every run rewrites status.json at its start
    assert st["data_quality"]["week_ending"] == "2026-12-07"
    assert json.loads((data / "status.json").read_text(encoding="utf-8"))["data_quality"]["week_ending"] == "2026-12-07"


def test_collect_counts_what_the_rules_filter_and_which_sources_fail(data, monkeypatch):
    spam = {"id": "spam1", "competitor": "Abbott", "source": "News", "title": "Global point of care market size report 2030", "url": "https://example.org/spam",
            "date": monitor.today_et().isoformat(), "snippet": ""}
    good = {"id": "good1", "competitor": "Abbott", "source": "News", "title": "Abbott announces a new test", "url": "https://example.org/good",
            "date": monitor.today_et().isoformat(), "snippet": ""}

    def ok_job(name, arg, s, e):
        return [spam, good]

    def bad_job(name, arg, s, e):
        raise RuntimeError("source down")
    monkeypatch.setattr(monitor, "jobs_for", lambda e: [('News: "x"', ok_job, None), ("FDA: x", bad_job, None)])
    monkeypatch.setattr(monitor.time, "sleep", lambda s: None)
    (data / "state.json").write_text("{}", encoding="utf-8")
    monitor.collect(only="Abbott")
    monitor.collect(only="Abbott")                                           # the spam headline comes back in the second run
    dq = json.loads((data / "state.json").read_text(encoding="utf-8"))["dq"]
    assert dq["filtered_ids"] == ["spam1"] and dq["errors"] == {"FDA": 2} and dq["collect_runs"] == 2 and dq["checks"] == 4


# ---- the Help panel
ua = None
try:
    pytest.importorskip("playwright")
    import ui_audit as ua  # noqa: E402
except Exception:  # pragma: no cover
    pass
needs_site = pytest.mark.skipif(ua is None or not (ua.SITE / "index.html").exists(), reason="run python monitor.py build-site first")

REPORT = {"week_ending": "2026-12-07", "since": "2026-11-30", "collect_runs": 12, "filtered_by_rules": 47, "set_aside_by_ai": 0, "items_checked": 130,
          "stories_clustered": 9, "reports_merged": 14, "source_checks": 1680, "errors_by_source": {"FDA": 3, "News": 11}, "generated": "2026-12-07T12:00:00+00:00"}


def status_route(report):
    def handler(route):
        if route.request.url.split("?")[0].endswith("/data/status.json"):
            body = {"email_enabled": False, "ai_enabled": False, "patents_enabled": False, "sec_contact_set": False, "last_run_utc": "2026-12-07T11:00:00Z", "last_run_mode": "digest"}
            if report:
                body["data_quality"] = report
            route.fulfill(status=200, content_type="application/json", body=json.dumps(body))
        else:
            route.fallback()
    return ("**/data/**", handler)


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


@needs_site
@pytest.mark.parametrize("vp_name", ["desktop", "phone"])
def test_panel_shows_the_numbers_fits_and_is_axe_clean(site, vp_name):
    from playwright.sync_api import sync_playwright
    from axe_playwright_python.sync_playwright import Axe
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS[vp_name], route=status_route(REPORT))
        try:
            ua.show_tab(pg, "help")
            pg.wait_for_timeout(500)
            text = pg.locator("#dqCard").inner_text()
            for must in ("47", "headlines removed", "9", "14 repeat reports", "source errors in 1,680", "Errors this week", "FDA", "News", "2026-11-30"):
                assert must in text, (must, text)
            assert pg.evaluate("document.documentElement.scrollWidth") <= ua.VIEWPORTS[vp_name]["width"]
            ua.SHOTS.mkdir(parents=True, exist_ok=True)
            pg.locator("#dqCard").screenshot(path=str(ua.SHOTS / f"Q3-data-quality-{vp_name}.png"))
            res = Axe().run(pg, options={"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"]}})
            bad = [(v["id"], [n["target"] for n in v["nodes"]][:3]) for v in res.response.get("violations", [])]
            assert bad == [], bad
        finally:
            b.close()


@needs_site
def test_panel_says_so_before_the_first_report(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], route=status_route(None))
        try:
            ua.show_tab(pg, "help")
            assert "first report appears after the next Monday run" in pg.locator("#dqCard").inner_text()
        finally:
            b.close()
