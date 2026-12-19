"""S5: per-source 30-day reliability: success rate, last good fetch and a flag for sources failing 3 or more days in a row.
Fixture tests of the math, then the Help table in a browser (faked reliability.json) at 1440 and 390 px, axe clean."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor  # noqa: E402


def h(entity, source, ok=True, **x):
    return {"entity": entity, "source": source, "ok": ok, "count": 1, **x}


def test_a_run_adds_checks_and_remembers_the_last_good_fetch():
    st = {}
    monitor.update_reliability(st, [h("A", "News: x"), h("A", "FDA: y", ok=False, error="boom"), h("A", "Patents: z", skipped=True)], "2026-12-01T10:00:00+00:00")
    monitor.update_reliability(st, [h("A", "News: x"), h("A", "FDA: y", ok=False)], "2026-12-01T16:00:00+00:00")
    monitor.update_reliability(st, [h("A", "News: x", ok=False), h("A", "FDA: y")], "2026-12-02T10:00:00+00:00")
    r = st["reliability"]
    assert "A | Patents: z" not in r                                          # skipped sources are not counted
    assert r["A | News: x"]["days"] == {"2026-12-01": [2, 2], "2026-12-02": [0, 1]} and r["A | News: x"]["last_good"] == "2026-12-01T16:00:00+00:00"
    assert r["A | FDA: y"]["days"] == {"2026-12-01": [0, 2], "2026-12-02": [1, 1]} and r["A | FDA: y"]["last_good"] == "2026-12-02T10:00:00+00:00"


def test_days_older_than_thirty_are_dropped():
    st = {"reliability": {"A | News: x": {"days": {"2026-10-01": [5, 5], "2026-11-12": [1, 1]}, "last_good": None}}}
    monitor.update_reliability(st, [h("A", "News: x")], "2026-12-11T10:00:00+00:00")
    assert sorted(st["reliability"]["A | News: x"]["days"]) == ["2026-11-12", "2026-12-11"]   # the window is 30 days counting today: 11-12 is the oldest kept, 10-01 is gone
    st2 = {"reliability": {"B | News: y": {"days": {"2026-09-01": [1, 1]}, "last_good": None}}}
    monitor.update_reliability(st2, [], "2026-12-11T10:00:00+00:00")
    assert st2["reliability"] == {}                                                  # a source with no days left is forgotten


def test_report_rates_flags_and_orders_the_worst_first():
    st = {"reliability": {"A | News: x": {"days": {"2026-12-09": [9, 10], "2026-12-10": [10, 10]}, "last_good": "2026-12-10T10:00:00+00:00"},
                          "B | FDA: y": {"days": {"2026-12-08": [0, 4], "2026-12-09": [0, 4], "2026-12-10": [0, 4]}, "last_good": "2026-12-07T09:00:00+00:00"},
                          "C | Trials: z": {"days": {"2026-12-10": [1, 2]}, "last_good": "2026-12-10T10:00:00+00:00"}},
          "fail_since": {"B | FDA: y": "2026-12-08", "C | Trials: z": "2026-12-10"}}
    rep = monitor.reliability_report(st, "2026-12-10")
    rows = rep["sources"]
    assert [r["entity"] for r in rows] == ["B", "C", "A"]                             # flagged first, then lowest rate
    b, c, a = rows
    assert (b["rate"], b["failing_days"], b["flagged"], b["kind"]) == (0, 3, True, "FDA") and b["last_good"] == "2026-12-07T09:00:00+00:00"
    assert (c["rate"], c["failing_days"], c["flagged"]) == (50, 1, False)             # failing since today: one day, not yet flagged
    assert (a["rate"], a["checks"], a["ok"], a["flagged"]) == (95, 20, 19, False)
    assert rep["counting_since"] == "2026-12-08" and rep["window_days"] == 30


def test_collect_writes_reliability_json(tmp_path, monkeypatch):
    monkeypatch.setattr(monitor, "DATA", tmp_path)

    def ok_job(name, arg, s, e):
        return []

    def bad_job(name, arg, s, e):
        raise RuntimeError("down")
    monkeypatch.setattr(monitor, "jobs_for", lambda e: [('News: "x"', ok_job, None), ("FDA: x", bad_job, None)])
    monkeypatch.setattr(monitor.time, "sleep", lambda s: None)
    (tmp_path / "state.json").write_text("{}", encoding="utf-8")
    monitor.collect(only="Abbott")
    monitor.collect(only="Abbott")
    out = json.loads((tmp_path / "reliability.json").read_text(encoding="utf-8"))
    by = {r["source"]: r for r in out["sources"]}
    assert by['News: "x"']["rate"] == 100 and by["FDA: x"]["rate"] == 0 and by["FDA: x"]["checks"] == 2 and by["FDA: x"]["last_good"] is None


# ---- Help table
ua = None
try:
    pytest.importorskip("playwright")
    import ui_audit as ua  # noqa: E402
except Exception:  # pragma: no cover
    pass
needs_site = pytest.mark.skipif(ua is None or not (ua.SITE / "index.html").exists(), reason="run python monitor.py build-site first")

ROWS = ([{"entity": "Beta", "source": "FDA: y", "kind": "FDA", "checks": 12, "ok": 0, "rate": 0, "last_good": "2026-12-07T09:00:00+00:00", "failing_days": 4, "flagged": True},
         {"entity": "Cora", "source": "Trials: z", "kind": "Trials", "checks": 2, "ok": 1, "rate": 50, "last_good": "2026-12-10T10:00:00+00:00", "failing_days": 1, "flagged": False}]
        + [{"entity": f"Co{i}", "source": "News: q", "kind": "News", "checks": 10, "ok": 10, "rate": 100, "last_good": "2026-12-10T10:00:00+00:00", "failing_days": 0, "flagged": False} for i in range(9)])


def rel_route(rows):
    def handler(route):
        if route.request.url.split("?")[0].endswith("/data/reliability.json"):
            route.fulfill(status=200, content_type="application/json", body=json.dumps({"generated": "x", "window_days": 30, "counting_since": "2026-12-01", "sources": rows}))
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
def test_help_table_shows_rates_last_good_and_the_flag(site, vp_name):
    from playwright.sync_api import sync_playwright
    from axe_playwright_python.sync_playwright import Axe
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS[vp_name], route=rel_route(ROWS))
        try:
            ua.show_tab(pg, "help")
            pg.wait_for_timeout(500)
            text = pg.locator("#relCard").inner_text()
            for must in ("counting since 2026-12-01", "1 source has failed 3 or more days in a row", "Beta", "FDA: y", "0%", "Failing 4 days", "Dec 7", "50%", "Show all 11 sources"):
                assert must in text, (must, text)
            assert pg.locator("#relCard tbody tr.rel-bad").count() == 1
            assert pg.evaluate("document.documentElement.scrollWidth") <= ua.VIEWPORTS[vp_name]["width"]
            ua.SHOTS.mkdir(parents=True, exist_ok=True)
            pg.locator("#relCard").screenshot(path=str(ua.SHOTS / f"S5-reliability-{vp_name}.png"))
            res = Axe().run(pg, options={"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"]}})
            bad = [(v["id"], [n["target"] for n in v["nodes"]][:3]) for v in res.response.get("violations", [])]
            assert bad == [], bad
        finally:
            b.close()


@needs_site
def test_help_says_so_when_there_is_no_history(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], route=rel_route([]))
        try:
            ua.show_tab(pg, "help")
            assert "No history yet" in pg.locator("#relCard").inner_text()
        finally:
            b.close()
