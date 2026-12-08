"""D5: the redrawn charts stay accurate. The page is fed known items; every value shown must equal what is computed here.
Needs playwright + a built site."""
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("playwright")
import ui_audit as ua  # noqa: E402

pytestmark = pytest.mark.skipif(not ua.SITE.exists(), reason="run python monitor.py build-site first")

TODAY = dt.date.today()


WORDS = ["opens a Boston lab", "hires a chief medical officer", "signs a distribution deal", "reports quarterly revenue", "publishes cohort results", "recalls a cartridge lot",
         "names a new board member", "expands into Japan", "wins a federal grant", "files a patent on assay design", "launches a reader upgrade", "updates its website pricing", "joins a research consortium"]


def mk(n, comp, source, days_ago):
    d = TODAY - dt.timedelta(days=days_ago)
    return {"id": f"c{n}", "competitor": comp, "source": source, "title": f"{comp} {WORDS[n % len(WORDS)]} {n}", "url": f"https://example.com/{n}", "date": d.isoformat(),
            "first_seen": dt.datetime.combine(d, dt.time(8)).isoformat() + "+00:00", "snippet": "", "signal": []}


ITEMS = ([mk(i, "Quanterix", "News", 0) for i in range(3)] + [mk(10, "Quanterix", "FDA", 5), mk(11, "Quanterix", "News", 40), mk(12, "Quanterix", "News", 41)]
         + [mk(20 + i, "Abbott", "Clinical trial", 2) for i in range(2)] + [mk(30, "Roche", "News", 12)])
IN_WINDOW = [i for i in ITEMS if (TODAY - dt.date.fromisoformat(i["date"])).days <= 29]


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


def feed(route):
    if route.request.url.split("?")[0].endswith("/data/items.json"):
        route.fulfill(status=200, content_type="application/json", body=json.dumps(ITEMS))
    else:
        route.continue_()


def test_chart_values_equal_the_computed_data(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b, pg, errs = ua.open_dashboard(p, site, ua.VIEWPORTS["desktop"], route=("**/data/**", feed))
        try:
            ua.show_tab(pg, "overview")
            # activity bars: one group per day, its total equals the items dated that day; the 30-day sum equals the window count
            bars = pg.evaluate("[...document.querySelectorAll('#chart .bar-g')].map(g => [g.dataset.day, +g.dataset.total]).filter(x => x[1] > 0)")
            want = {}
            for i in IN_WINDOW:
                want[i["date"]] = want.get(i["date"], 0) + 1
            assert dict(bars) == want
            assert sum(t for _, t in bars) == len(IN_WINDOW)
            # donut: centre number and its segments
            assert pg.evaluate("+document.querySelector('#donut svg').dataset.total") == len(IN_WINDOW)
            assert pg.locator("#donut svg text.big").text_content().strip() == str(len(IN_WINDOW))
            segs = pg.evaluate("[...document.querySelectorAll('#donut .seg')].map(s => +s.dataset.n)")
            assert sum(segs) == len(IN_WINDOW) and sorted(segs) == [1, 2, 4]            # News 4, Regulatory 1, Clinical 2... grouped as in the page
            # landscape bubbles: 30-day item count per company
            bub = pg.evaluate("Object.fromEntries([...document.querySelectorAll('#land .bub')].map(g => [g.dataset.co, +g.dataset.n]))")
            for comp in ("Quanterix", "Abbott", "Roche"):
                assert bub[comp] == sum(1 for i in IN_WINDOW if i["competitor"] == comp), comp
            # the art is present and accessible
            assert pg.locator("#land .flow").count() == 1 and pg.locator("#land .flow").get_attribute("aria-hidden") == "true"
            assert pg.evaluate("getComputedStyle(document.querySelector('#land .bub circle')).filter").startswith("drop-shadow")
            pg.locator("#land").scroll_into_view_if_needed()
            pg.wait_for_timeout(800)
            pg.screenshot(path=str(ua.SHOTS / "D5-overview-desktop.png"))
            assert errs == [], errs
        finally:
            b.close()


def test_charts_screenshot_on_phone(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b, pg, errs = ua.open_dashboard(p, site, ua.VIEWPORTS["phone"], route=("**/data/**", feed))
        try:
            ua.show_tab(pg, "overview")
            pg.locator("#land").scroll_into_view_if_needed()
            pg.wait_for_timeout(800)
            pg.screenshot(path=str(ua.SHOTS / "D5-overview-phone.png"))
            assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
            assert errs == [], errs
        finally:
            b.close()
