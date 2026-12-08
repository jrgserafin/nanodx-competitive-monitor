"""P5-P8: polish pass on Today and the tab bar. Needs playwright + a built site."""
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
WORDS = ["opens a Boston lab", "hires a chief medical officer", "signs a distribution deal", "reports quarterly revenue"]


def mk(n, comp, sig):
    d = TODAY
    return {"id": f"p{n}", "competitor": comp, "source": "News", "title": f"{comp} {WORDS[n % 4]} {n}", "url": f"https://example.com/{n}", "date": d.isoformat(),
            "first_seen": dt.datetime.combine(d, dt.time(8)).isoformat() + "+00:00", "snippet": "", "signal": sig}


ITEMS = [mk(0, "Quanterix", ["FDA", "approval", "510(k)"]), mk(1, "Abbott", ["launch", "partnership"]), mk(2, "Roche", ["GFAP"]), mk(3, "Oculogica", ["concussion"])]
CARDS = {"Quanterix": {"threat_level": "high"}, "Abbott": {"threat_level": "medium"}, "Roche": {"threat_level": "low"}}


def feed(cards=None, status=None):
    def handler(route):
        url = route.request.url.split("?")[0]
        if url.endswith("/data/items.json"):
            route.fulfill(status=200, content_type="application/json", body=json.dumps(ITEMS))
        elif url.endswith("/data/battlecards.json") and cards is not None:
            route.fulfill(status=200, content_type="application/json", body=json.dumps(cards))
        elif url.endswith("/data/status.json") and status is not None:
            route.fulfill(status=200, content_type="application/json", body=json.dumps(status))
        else:
            route.continue_()
    return ("**/data/**", handler)


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


def test_p5_unrated_is_plain_text(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b, pg, errs = ua.open_dashboard(p, site, ua.VIEWPORTS["desktop"], route=feed({"Quanterix": {"threat_level": "high"}}))
        try:
            un = pg.locator(".td-unrated")
            assert un.count() == 2 and un.first.inner_text() == "Threat not rated"
            st = pg.evaluate("el => { const s = getComputedStyle(el); return [s.backgroundColor, s.borderTopWidth, s.paddingLeft]; }", un.first.element_handle())
            assert st == ["rgba(0, 0, 0, 0)", "0px", "0px"], st                 # no pill: no fill, border or padding
            assert pg.locator(".td-meta .chip").count() == 0
            pg.screenshot(path=str(ua.SHOTS / "P5-today-unrated.png"))
            assert errs == [], errs
        finally:
            b.close()


def test_p5_rated_levels_are_distinct_glass_chips(site):
    from playwright.sync_api import sync_playwright
    cards = {"Quanterix": {"threat_level": "high"}, "Roche": {"threat_level": "low"}, "Abbott": {"threat_level": "medium"}}
    with sync_playwright() as p:
        b, pg, errs = ua.open_dashboard(p, site, ua.VIEWPORTS["desktop"], route=feed(cards))
        try:
            style = {}
            for lvl in ("high", "medium", "low"):
                loc = pg.locator(f".td-meta .threat.{lvl}")
                assert loc.count() == 1, lvl
                style[lvl] = pg.evaluate("el => { const s = getComputedStyle(el); return [s.backgroundColor, s.borderTopColor, s.color, s.backdropFilter]; }", loc.element_handle())
                assert style[lvl][0] != "rgba(0, 0, 0, 0)" and "blur" in style[lvl][3]          # a glass chip
            assert len({tuple(v[:3]) for v in style.values()}) == 3                             # three distinct looks
            assert pg.locator(".td-unrated").count() == 0
            pg.screenshot(path=str(ua.SHOTS / "P5-today-threat-chips.png"))
            assert errs == [], errs
        finally:
            b.close()


def tab_state(pg):
    return pg.evaluate("""() => { const n = document.querySelector('nav.tabs'), b = document.querySelector('nav.tabs button[aria-selected="true"]');
      const nr = n.getBoundingClientRect(), br = b.getBoundingClientRect(), cs = getComputedStyle(n);
      return {scrollable: n.scrollWidth > n.clientWidth + 1, left: n.scrollLeft, inView: br.left >= nr.left - 1 && br.right <= nr.right + 1,
              fl: cs.getPropertyValue('--fl').trim(), fr: cs.getPropertyValue('--fr').trim(), mask: cs.maskImage || cs.webkitMaskImage}; }""")


def test_p6_tab_bar_scrolls_with_fade_and_keeps_active_tab_in_view_at_390px(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b, pg, errs = ua.open_dashboard(p, site, ua.VIEWPORTS["phone"])
        try:
            st = tab_state(pg)
            assert st["scrollable"] and "gradient" in st["mask"]
            assert st["fr"] == "28px" and st["fl"] == "0px"                       # more tabs to the right on first paint
            pg.screenshot(path=str(ua.SHOTS / "P6-tabs-390-start.png"), clip={"x": 0, "y": 0, "width": 390, "height": 120})
            for tab in ("emerging", "reports", "help"):
                pg.locator(f'[data-tab="{tab}"]').first.click()
                pg.wait_for_timeout(900)
                s2 = tab_state(pg)
                assert s2["inView"], f"{tab} not fully visible: {s2}"
            s3 = tab_state(pg)
            assert s3["fl"] == "28px" and s3["fr"] == "0px", s3                  # at the far end: fade on the left only
            pg.screenshot(path=str(ua.SHOTS / "P6-tabs-390-end.png"), clip={"x": 0, "y": 0, "width": 390, "height": 120})
            pg.locator('[data-tab="today"]').first.click()
            pg.wait_for_timeout(900)
            assert tab_state(pg)["inView"] and tab_state(pg)["left"] < 5
            # keyboard: arrow keys move through tabs and keep the new one in view
            pg.locator('nav.tabs button[data-tab="companies"]').focus()
            pg.keyboard.press("ArrowRight"); pg.wait_for_timeout(900)
            assert tab_state(pg)["inView"]
            assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
            assert errs == [], errs
        finally:
            b.close()
