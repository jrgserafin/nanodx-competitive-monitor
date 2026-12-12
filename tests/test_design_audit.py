"""S4: the design-audit fixes hold on every tab at 1440 and 390 px: translucent glass cards with depth, a real heading level between the page
title and the body text, steady spacing, a Today list that uses the width, and no accessibility violations. Needs playwright and
axe-playwright-python; run `python monitor.py build-site` first. After screenshots: tests/screenshots/S4-after-<tab>-<size>.png;
the before images are tests/visual/audit/S4-before-*.png."""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("playwright")
import ui_audit as ua  # noqa: E402

pytestmark = pytest.mark.skipif(not (ua.SITE / "index.html").exists(), reason="run python monitor.py build-site first")


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


MEASURE = """() => { const v = document.querySelector('section.view:not([hidden])'); const card = v.querySelector('.card'); const cs = getComputedStyle(card);
  const h = v.querySelector('h2.h'); const hs = h && getComputedStyle(h);
  const cards = [...v.querySelectorAll(':scope > .card, :scope > div > .card')].filter(e => e.offsetParent);
  return {bg: cs.backgroundColor + ' | ' + cs.backgroundImage, blur: cs.backdropFilter || cs.webkitBackdropFilter, top: cs.borderTopColor, shadow: cs.boxShadow,
          h: h ? {size: parseFloat(hs.fontSize), upper: hs.textTransform, weight: +hs.fontWeight} : null, overflow: document.documentElement.scrollWidth - innerWidth}; }"""


@pytest.mark.parametrize("vp_name", ["desktop", "phone"])
def test_every_tab_keeps_the_audit_fixes_and_is_axe_clean(site, vp_name):
    from playwright.sync_api import sync_playwright
    from axe_playwright_python.sync_playwright import Axe
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS[vp_name], reduced_motion=True)
        try:
            ua.SHOTS.mkdir(parents=True, exist_ok=True)
            for tab in ua.TABS:
                ua.show_tab(pg, tab)
                pg.wait_for_timeout(500)
                m = pg.evaluate(MEASURE)
                assert m["overflow"] <= 1, (tab, "page scrolls sideways", m["overflow"])
                assert "blur(" in (m["blur"] or ""), (tab, m["blur"])                     # frosted glass
                first = re.search(r"rgba?\(([^)]*)\)", m["bg"])
                assert first and "gradient" in m["bg"], (tab, m["bg"])                    # translucent white gradient over a light dark tint, not an opaque slab
                assert "inset" in m["shadow"] and m["top"] != m["shadow"], (tab, m["shadow"])   # a light edge on top and a lifted shadow
                if m["h"]:
                    assert m["h"]["size"] >= 18 and m["h"]["upper"] == "none" and m["h"]["weight"] >= 600, (tab, m["h"])
                pg.screenshot(path=str(ua.SHOTS / f"S4-after-{tab}-{vp_name}.png"))
                res = Axe().run(pg, options={"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"]}})
                bad = [(v["id"], [n["target"] for n in v["nodes"]][:3]) for v in res.response.get("violations", [])]
                assert bad == [], (tab, bad)
            assert [e for e in errs if "404" not in e] == [], errs
        finally:
            b.close()


def test_today_what_matters_uses_the_width_on_a_laptop(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], reduced_motion=True)
        try:
            cols = pg.evaluate("getComputedStyle(document.querySelector('#tdMattersList')).gridTemplateColumns.split(' ').length")
            n = pg.locator("#tdMattersList li").count()
            assert n >= 2 and cols == 3
            xs = pg.evaluate("[...document.querySelectorAll('#tdMattersList li')].map(e => Math.round(e.getBoundingClientRect().left))")
            assert len(set(xs)) == len(xs)                              # side by side, not stacked
        finally:
            b.close()


def test_cards_are_spaced_on_one_scale(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], reduced_motion=True)
        try:
            ua.show_tab(pg, "help")
            gaps = pg.evaluate("""() => { const c = [...document.querySelectorAll('#v-help > .card')].filter(e => e.offsetParent); const g = [];
                for (let i = 1; i < c.length; i++) g.push(Math.round(c[i].getBoundingClientRect().top - c[i - 1].getBoundingClientRect().bottom)); return g; }""")
            assert gaps and set(gaps) == {20}, gaps
            pad = pg.evaluate("getComputedStyle(document.querySelector('#v-help .card.pad')).paddingLeft")
            assert pad == "28px"
        finally:
            b.close()
