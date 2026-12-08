"""D2: the Today check-in tab. Needs playwright; run `python monitor.py build-site` first."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("playwright")
import ui_audit as ua  # noqa: E402

pytestmark = pytest.mark.skipif(not ua.SITE.exists(), reason="run python monitor.py build-site first")


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


def feed(items):
    def handler(route):
        if route.request.url.split("?")[0].endswith("/data/items.json"):
            route.fulfill(status=200, content_type="application/json", body=json.dumps(items))
        else:
            route.fulfill(status=404, body="")
    return ("**/data/**", handler)


def real_errors(errs):
    return [e for e in errs if "404" not in e]      # the test deliberately 404s every file but items.json


def test_today_is_the_first_tab_and_landing_view(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"])
        try:
            first = pg.locator('nav.tabs button[data-tab]').first
            assert first.get_attribute("data-tab") == "today" and first.get_attribute("aria-selected") == "true"
            assert pg.locator("#v-today").is_visible() and not pg.locator("#v-overview").is_visible()
            assert pg.locator("#tdGreet").inner_text().startswith("Good ")
            assert pg.locator("#tdMatters li").count() <= 3
            assert errs == [], errs
        finally:
            b.close()


def test_quiet_night_with_empty_data(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["phone"], route=feed([]))
        try:
            assert pg.locator("#tdQuiet").is_visible()
            assert "Quiet night" in pg.locator("#tdQuiet").inner_text()
            assert not pg.locator("#tdMatters").is_visible() and not pg.locator("#tdNew").is_visible()
            assert real_errors(errs) == [], errs
        finally:
            b.close()


def test_sections_fill_from_data_and_group_by_competitor(site):
    from playwright.sync_api import sync_playwright
    import datetime as dt
    today = dt.date.today()
    mk = lambda n, comp, sig, d: {"id": f"i{n}", "competitor": comp, "source": "News", "title": f"Item {n} about {comp}", "url": f"https://example.com/{n}",
                                  "date": d.isoformat(), "first_seen": dt.datetime.combine(d, dt.time(8)).isoformat() + "+00:00", "snippet": "", "signal": sig}
    items = [mk(1, "Quanterix", ["FDA", "approval"], today), mk(2, "Quanterix", [], today), mk(3, "Abbott", ["launch"], today),
             mk(4, "Roche", ["GFAP"], today), mk(5, "Roche", ["FDA"], today + dt.timedelta(days=10))]
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], route=feed(items))
        try:
            assert not pg.locator("#tdQuiet").is_visible()
            assert pg.locator("#tdMatters li").count() == 3                      # top 3 only
            assert "Why it matters" in pg.locator("#tdMatters li").first.inner_text()
            assert "Threat not rated" in pg.locator("#tdMatters").inner_text()    # no battlecard data in this fixture
            heads = pg.locator("#tdNewBody h3").all_inner_texts()
            assert any(h.startswith("Quanterix") for h in heads) and len(heads) >= 2
            assert "Roche" in pg.locator("#tdEventsBody").inner_text()           # the item dated in 10 days
            assert real_errors(errs) == [], errs
        finally:
            b.close()


def test_today_fits_a_390px_screen(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, _ = ua.open_dashboard(pw, site, ua.VIEWPORTS["phone"])
        try:
            assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
        finally:
            b.close()
