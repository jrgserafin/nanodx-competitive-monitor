"""B5: hiring signals (#hiring): roles opened and closed per company by function (R&D, regulatory, commercial) with a 90-day weekly trend.
Data is data/hiring.json written by the collector; with no job boards configured the page says so."""
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("playwright")
import ui_audit as ua  # noqa: E402

pytestmark = pytest.mark.skipif(not (ua.SITE / "index.html").exists(), reason="run python monitor.py build-site first")


def day(n):
    return (dt.date.today() - dt.timedelta(days=n)).isoformat()


def job(title, fn, opened=None, closed=None):
    return {"title": title, "function": fn, "url": "https://boards.example/" + title.replace(" ", "-"), "opened": opened, "closed": closed}


def store():
    return {"Abbott": {"since": day(100), "daily": {day(100): 3, day(10): 4, day(0): 4},
                       "jobs": {"1": job("Assay Scientist", "R&D"), "2": job("Regulatory Lead", "Regulatory", day(3)), "3": job("Sales Rep", "Commercial", day(40), day(5)),
                                "4": job("Old Role", "R&D", day(200), day(120)), "5": job("Software Engineer", "R&D", day(20)), "6": job("Office Lead", "Other")}},
            "Quanterix": {"since": day(5), "daily": {day(0): 1}, "jobs": {"9": job("Field Sales Manager", "Commercial")}}}


def route(data):
    def handler(r):
        if r.request.url.split("?")[0].endswith("/data/hiring.json"):
            r.fulfill(status=200, content_type="application/json", body=json.dumps(data))
        else:
            r.fallback()
    return ("**/data/**", handler)


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


def test_summary_counts_by_function_inside_the_90_day_window(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], reduced_motion=True)
        try:
            out = pg.evaluate("([s, today]) => nxHiring(s, today).map(r => ({co: r.company, open: r.open, opened: r.opened.length, closed: r.closed.length, by: r.by, w: r.weeks.length}))", [store(), day(0)])
            ab = out[0]
            assert ab["co"] == "Abbott" and ab["open"] == 4 and ab["opened"] == 3 and ab["closed"] == 1 and ab["w"] == 13     # Old Role closed 120 days ago is outside the window; baseline roles are not "opened"
            assert ab["by"]["R&D"] == {"open": 2, "opened": 1, "closed": 0} and ab["by"]["Regulatory"] == {"open": 1, "opened": 1, "closed": 0}
            assert ab["by"]["Commercial"] == {"open": 0, "opened": 1, "closed": 1} and ab["by"]["Other"]["open"] == 1
            assert out[1]["open"] == 1 and out[1]["opened"] == 0
        finally:
            b.close()


def test_page_shows_a_row_per_company_with_trend_and_role_links(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site + "#hiring", ua.VIEWPORTS["desktop"], route=route(store()))
        try:
            pg.wait_for_selector("#hirTable tbody tr")
            assert pg.locator("#hirTable tbody tr").count() == 2
            row = pg.locator('#hirTable tr[data-co="Abbott"]')
            assert row.locator('td[data-fn="Regulatory"]').inner_text() == "1 / 1 / 0" and row.locator('td[data-fn="Commercial"]').inner_text() == "0 / 1 / 1"
            assert row.locator("svg.hir-svg").get_attribute("aria-label").startswith("Abbott: 3 roles opened and 1 closed")
            assert pg.locator("svg.hir-svg rect").count() >= 3
            det = pg.locator(".hir-det", has_text="Abbott")
            det.locator("summary").click()
            assert det.locator("a[href^='https://boards.example/']").count() == 4
        finally:
            b.close()


def test_empty_state_explains_how_to_start(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site + "#hiring", ua.VIEWPORTS["desktop"], route=route({}))
        try:
            pg.wait_for_selector("#hirEmpty")
            assert "No hiring history yet" in pg.locator("#hirEmpty").inner_text() and "competitors.yaml" in pg.locator("#hirEmpty").inner_text()
        finally:
            b.close()


def test_companies_page_links_to_hiring(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], reduced_motion=True)
        try:
            ua.show_tab(pg, "companies")
            pg.click("#hirOpen")
            pg.wait_for_timeout(600)
            assert pg.locator("#v-hiring").is_visible()
        finally:
            b.close()


@pytest.mark.parametrize("vp_name", ["desktop", "phone"])
def test_hiring_fits_and_is_axe_clean(site, vp_name):
    from playwright.sync_api import sync_playwright
    from axe_playwright_python.sync_playwright import Axe
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site + "#hiring", ua.VIEWPORTS[vp_name], route=route(store()))
        try:
            pg.wait_for_selector("#hirTable tbody tr")
            assert pg.evaluate("document.documentElement.scrollWidth") <= ua.VIEWPORTS[vp_name]["width"]
            ua.SHOTS.mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(ua.SHOTS / f"B5-hiring-{vp_name}.png"), full_page=True)
            res = Axe().run(pg, options={"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"]}})
            bad = [(v["id"], [n["target"] for n in v["nodes"]][:3]) for v in res.response.get("violations", [])]
            assert bad == [], bad
        finally:
            b.close()
