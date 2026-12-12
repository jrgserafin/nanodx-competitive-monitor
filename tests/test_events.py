"""B7: event calendar. Real dated items only: conferences listed in competitors.yaml (each with a link), trial and Federal Register dates.
Shown on #events and in Today > Next 30 days."""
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
    return (dt.date.today() + dt.timedelta(days=n)).isoformat()


def ev(n, source, title, offset, co="Abbott", **x):
    return {"id": f"e{n}", "competitor": co, "source": source, "title": title, "url": f"https://example.org/e{n}", "date": day(offset), "snippet": "", "event": True,
            "first_seen": "2026-12-01T00:00:00+00:00", "signal": [], **x}


ITEMS = [ev(1, "Event", "Neurotrauma Symposium (Denver, CO)", 12, "Industry events", end_date=day(14)),
         ev(2, "Clinical trial", "Primary completion due: Study A", 3, "Quanterix", date_label="Dec 2026"),
         ev(3, "Federal Register", "Comments due: Proposed rule", 45),
         ev(4, "Event", "Far future summit", 400, "Industry events"),
         ev(5, "Event", "Yesterday's meeting", -1, "Industry events"),
         {"id": "n1", "competitor": "Abbott", "source": "News", "title": "A news story", "url": "https://example.org/n", "date": day(-1), "snippet": "", "signal": []},
         {"id": "nolink", "competitor": "Abbott", "source": "Event", "title": "No link event", "url": "", "date": day(9), "snippet": "", "event": True, "signal": []}]


def route(items):
    def handler(r):
        if r.request.url.split("?")[0].endswith("/data/items.json"):
            r.fulfill(status=200, content_type="application/json", body=json.dumps(items))
        else:
            r.fallback()
    return ("**/data/**", handler)


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


def test_calendar_lists_only_future_dated_items_with_links(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site + "#events", ua.VIEWPORTS["desktop"], route=route(ITEMS))
        try:
            pg.wait_for_selector("#evBody .ev-list li")
            txt = pg.locator("#evBody").inner_text()
            assert "Neurotrauma Symposium" in txt and "Study A" in txt and "Proposed rule" in txt and "Far future summit" in txt
            assert "Yesterday" not in txt and "A news story" not in txt and "No link event" not in txt          # past, undated-future, and linkless rows are left out
            assert pg.locator("#evBody li a[href^='https://example.org/']").count() == 4
            first = pg.locator("#evBody .ev-list li").first.inner_text()
            assert "Study A" in first                                                                           # soonest first
            assert "to " + day(14) in pg.locator("#evBody li", has_text="Neurotrauma").inner_text()               # multi-day shows its end
            assert "Dec 2026" in pg.locator("#evBody li", has_text="Study A").inner_text()                       # registry month label kept
            assert pg.locator("#evBody .ev-month").count() >= 2 and "4 of 4 upcoming dates" in pg.locator("#evCount").inner_text()
        finally:
            b.close()


def test_filters(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site + "#events", ua.VIEWPORTS["desktop"], route=route(ITEMS))
        try:
            pg.wait_for_selector("#evBody li")
            pg.select_option("#evType", "Conference or event")
            assert pg.locator("#evBody li").count() == 2
            pg.select_option("#evCo", "Industry events")
            pg.click("#evReset")
            pg.select_option("#evCo", "Quanterix")
            assert pg.locator("#evBody li").count() == 1
            pg.select_option("#evType", "Federal Register date")
            assert "No events match" in pg.locator("#evEmpty").inner_text()
        finally:
            b.close()


def test_today_next_30_days_shows_the_conference_and_empty_state_is_honest(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], route=route(ITEMS), reduced_motion=True)
        try:
            pg.wait_for_selector("#tdEventsBody li")
            t = pg.locator("#tdEventsBody").inner_text()
            assert "Neurotrauma Symposium" in t and "Study A" in t and "Far future" not in t and "Proposed rule" not in t        # 12 and 3 days out are inside 30; 45 and 400 are not
        finally:
            b.close()
        b, pg, errs = ua.open_dashboard(pw, site + "#events", ua.VIEWPORTS["desktop"], route=route([]))
        try:
            pg.wait_for_selector("#evEmpty")
            assert "No upcoming events" in pg.locator("#evEmpty").inner_text() and "events" in pg.locator("#evEmpty").inner_text() and "competitors.yaml" in pg.locator("#evEmpty").inner_text()
        finally:
            b.close()


def test_companies_page_links_to_calendar(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], reduced_motion=True)
        try:
            ua.show_tab(pg, "companies")
            pg.click("#evOpen")
            pg.wait_for_timeout(600)
            assert pg.locator("#v-events").is_visible()
        finally:
            b.close()


@pytest.mark.parametrize("vp_name", ["desktop", "phone"])
def test_calendar_fits_and_is_axe_clean(site, vp_name):
    from playwright.sync_api import sync_playwright
    from axe_playwright_python.sync_playwright import Axe
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site + "#events", ua.VIEWPORTS[vp_name], route=route(ITEMS))
        try:
            pg.wait_for_selector("#evBody li")
            assert pg.evaluate("document.documentElement.scrollWidth") <= ua.VIEWPORTS[vp_name]["width"]
            ua.SHOTS.mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(ua.SHOTS / f"B7-events-{vp_name}.png"), full_page=True)
            res = Axe().run(pg, options={"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"]}})
            bad = [(v["id"], [n["target"] for n in v["nodes"]][:3]) for v in res.response.get("violations", [])]
            assert bad == [], bad
        finally:
            b.close()
