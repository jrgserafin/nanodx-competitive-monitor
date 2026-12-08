"""D1: dark liquid-glass design system. Needs playwright; run `python monitor.py build-site` first."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("playwright")
import ui_audit as ua  # noqa: E402

pytestmark = pytest.mark.skipif(not ua.SITE.exists(), reason="run python monitor.py build-site first")

COMPONENTS = {"panel": ".card", "tile": ".kpi", "chip": ".chip", "button": ".btn", "drawer": "aside.drawer"}

JS_BLUR = """sel => { const e = document.querySelector(sel); if (!e) return null;
  const cs = getComputedStyle(e); return {bf: cs.backdropFilter || cs.webkitBackdropFilter, bg: cs.backgroundColor + '|' + cs.backgroundImage}; }"""


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


def test_glass_components_are_blurred_on_every_tab_and_phone_has_no_errors(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        for vp in ua.VIEWPORTS.values():
            b, pg, errs = ua.open_dashboard(pw, site, vp)
            try:
                for tab in ua.TABS:
                    ua.show_tab(pg, tab)
                    found = 0
                    for name, sel in COMPONENTS.items():
                        r = pg.evaluate(JS_BLUR, sel)
                        if r and name != "drawer":
                            found += 1
                            assert r["bf"] and r["bf"] != "none", f"{tab} {name} has no backdrop blur"
                    assert found >= 1, f"{tab}: no glass component rendered"
                assert errs == [], errs
            finally:
                b.close()


def test_solid_fallback_without_backdrop_filter(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], block_backdrop=True)
        try:
            assert pg.evaluate("document.documentElement.classList.contains('no-bdf')")
            r = pg.evaluate(JS_BLUR, ".card")
            assert r["bf"] in ("none", "", None)
            assert "rgb(13, 17, 23)" in r["bg"]
        finally:
            b.close()


def test_reduced_motion_keeps_background_waves_still(site):
    from playwright.sync_api import sync_playwright
    snap = "() => { const c = document.getElementById('bgw'); return c.toDataURL().length + ':' + c.toDataURL().slice(-200); }"
    with sync_playwright() as pw:
        b, pg, _ = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], reduced_motion=True)
        try:
            a = pg.evaluate(snap)
            pg.wait_for_timeout(1200)
            assert a == pg.evaluate(snap)
        finally:
            b.close()
        b, pg, _ = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"])
        try:
            a = pg.evaluate(snap)
            pg.wait_for_timeout(1200)
            assert a != pg.evaluate(snap)
        finally:
            b.close()
