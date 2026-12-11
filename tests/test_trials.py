"""B3: trial tracker page (#trials). Rows come from data/trials.json (registry facts, nothing invented) and, until a run has written it,
from the trial items already collected. Sort, filter, and highlight what changed since the last visit (localStorage)."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("playwright")
import ui_audit as ua  # noqa: E402

pytestmark = pytest.mark.skipif(not (ua.SITE / "index.html").exists(), reason="run python monitor.py build-site first")


def rec(nct, **x):
    base = {"nct": nct, "title": f"Study {nct}", "url": f"https://clinicaltrials.gov/study/{nct}", "status": "Recruiting", "phases": ["Phase 2"],
            "enrollment": 100, "enrollment_type": "Estimated", "start": "2025-01", "primary_completion": "2027-06-30", "completion": "2028-01",
            "sponsor": "Acme Bio", "updated": "2026-12-01"}
    base.update(x)
    return base


def store(second_status="Recruiting"):
    return {"Abbott": {"checked": "2026-12-10T00:00:00+00:00", "trials": [rec("NCT00000001", enrollment=300, updated="2026-12-05"), rec("NCT00000002", status="Completed", phases=None, enrollment=None, sponsor=None, completion=None)]},
            "Quanterix": {"checked": "2026-12-10T00:00:00+00:00", "trials": [rec("NCT00000003", phases=["Phase 3"], enrollment=50, status=second_status, updated="2026-12-09")]}}


def route_for(data):
    def handler(route):
        if route.request.url.split("?")[0].endswith("/data/trials.json"):
            route.fulfill(status=200, content_type="application/json", body=json.dumps(data))
        else:
            route.fallback()
    return ("**/data/**", handler)


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


def open_trials(pw, site, data, vp="desktop"):
    b, pg, errs = ua.open_dashboard(pw, site + "#trials", ua.VIEWPORTS[vp], route=route_for(data))
    pg.wait_for_selector("#trkBody tr")
    return b, pg, errs


def col(pg, ix):
    return pg.eval_on_selector_all("#trkBody tr", "(rows, i) => rows.map(r => (r.children[i].innerText || '').trim())", ix)


def test_rows_show_registry_facts_and_not_stated_for_gaps(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = open_trials(pw, site, store())
        try:
            heads = pg.locator("#trkHead th").all_text_contents()
            assert heads[:4] == ["Company", "Trial", "Phase", "Status"] and "Sponsor" in heads and "Enrollment" in heads
            rows = pg.locator("#trkBody tr")
            assert rows.count() >= 3
            txt = pg.locator("#trkBody").inner_text()
            assert "NCT00000001" in txt and "Phase 3" in txt and "Acme Bio" in txt and "2027-06-30" in txt
            r2 = pg.locator("#trkBody tr", has_text="NCT00000002").inner_text()
            assert r2.count("Not stated") >= 3                       # phase, enrollment, sponsor, completion left out by the registry
            assert pg.locator("#trkBody a[href^='https://clinicaltrials.gov/study/NCT00000001']").count() == 1
        finally:
            b.close()


def test_sort_and_filter(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = open_trials(pw, site, store())
        try:
            pg.click("#trkHead button[data-k=enrollment]")        # first click on enrollment: largest first
            enr = [x for x in col(pg, 4) if x != "Not stated"]
            assert enr[0].startswith("300")
            assert pg.locator("#trkHead th[aria-sort=descending]").count() == 1
            pg.click("#trkHead button[data-k=enrollment]")
            assert pg.locator("#trkHead th[aria-sort=ascending]").count() == 1
            pg.select_option("#trkCo", "Quanterix")
            assert col(pg, 0) == ["Quanterix"] or all(c == "Quanterix" for c in col(pg, 0))
            pg.select_option("#trkPh", "Phase 3")
            assert pg.locator("#trkBody tr").count() == 1
            pg.select_option("#trkSt", "Completed")
            assert "No trials match" in pg.locator("#trkBody").inner_text()
            pg.click("#trkReset")
            assert pg.locator("#trkBody tr").count() >= 3
        finally:
            b.close()


def test_changes_since_last_visit_are_highlighted(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = open_trials(pw, site, store())
        try:
            assert "first visit" in pg.locator("#trkSince").inner_text() and pg.locator("tr.trk-chg").count() == 0
            pg.evaluate("nxTrialsSave()")                      # what leaving the page does
            pg.close()
            pg2 = pg.context.new_page()
            pg2.route(*route_for(store(second_status="Terminated")))
            pg2.goto(site + "#trials")
            pg2.wait_for_selector("#trkBody tr")
            assert "Changes since your last visit" in pg2.locator("#trkSince").inner_text()
            changed = pg2.locator("tr.trk-chg")
            assert changed.count() == 1 and changed.first.get_attribute("data-chg") == "status" and "NCT00000003" in changed.first.inner_text()
            assert "Status changed" in changed.first.inner_text()
            assert "1 changed since your last visit" in pg2.locator("#trkCount").inner_text()
            pg2.close()                                          # leaving saves the latest state, as a real visit would
            pg3 = pg.context.new_page()
            pg3.route(*route_for(store(second_status="Terminated")))
            pg3.goto(site + "#today")
            pg3.evaluate("() => { const s = JSON.parse(localStorage.getItem('ndx-trials-seen')); delete s.snap['Abbott|NCT00000001']; localStorage.setItem('ndx-trials-seen', JSON.stringify(s)); }")
            pg4 = pg.context.new_page()
            pg4.route(*route_for(store(second_status="Terminated")))
            pg4.goto(site + "#trials"); pg4.wait_for_selector("#trkBody tr")
            assert {r.get_attribute("data-chg") for r in pg4.locator("tr.trk-chg").all()} == {"new"}
        finally:
            b.close()


def test_falls_back_to_collected_items_when_no_registry_file(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site + "#trials", ua.VIEWPORTS["desktop"], route=route_for({}))
        try:
            pg.wait_for_selector("#trkBody tr")
            assert pg.locator("#trkBody tr").count() >= 1 and "NCT" in pg.locator("#trkBody").inner_text()
            assert "Not stated" in pg.locator("#trkBody").inner_text()       # phase, enrollment, sponsor are only in the registry file
        finally:
            b.close()


def test_companies_page_links_to_the_tracker(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], reduced_motion=True)
        try:
            ua.show_tab(pg, "companies")
            pg.click("#trkOpen")
            pg.wait_for_selector("#trkBody tr")
            assert pg.locator("#v-trials").is_visible()
        finally:
            b.close()


@pytest.mark.parametrize("vp_name", ["desktop", "phone"])
def test_tracker_fits_and_is_axe_clean(site, vp_name):
    from playwright.sync_api import sync_playwright
    from axe_playwright_python.sync_playwright import Axe
    with sync_playwright() as pw:
        b, pg, errs = open_trials(pw, site, store(), vp_name)
        try:
            assert pg.evaluate("document.documentElement.scrollWidth") <= ua.VIEWPORTS[vp_name]["width"]
            ua.SHOTS.mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(ua.SHOTS / f"B3-trials-{vp_name}.png"), full_page=True)
            res = Axe().run(pg, options={"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"]}})
            bad = [(v["id"], [n["target"] for n in v["nodes"]][:3]) for v in res.response.get("violations", [])]
            assert bad == [], bad
        finally:
            b.close()
