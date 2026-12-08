"""D7: presentation mode. Needs playwright + a built site."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("playwright")
import ui_audit as ua  # noqa: E402

pytestmark = pytest.mark.skipif(not ua.SITE.exists(), reason="run python monitor.py build-site first")
HD = {"width": 1920, "height": 1080}


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


def test_p_opens_esc_closes_and_panels_screenshot_at_1080p(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b, pg, errs = ua.open_dashboard(p, site, HD)
        try:
            assert not pg.locator("#present").is_visible()
            pg.keyboard.press("p")
            pg.locator("#present").wait_for(state="visible")
            titles = []
            for k in range(5):
                pg.wait_for_timeout(500)
                titles.append(pg.locator("#prTitle").text_content())
                assert pg.locator("#prStage").inner_text().strip()
                pg.screenshot(path=str(ua.SHOTS / f"D7-panel{k + 1}-1920x1080.png"))
                pg.keyboard.press("ArrowRight")
            assert titles == ["Today", "Competitive landscape", "Landscape matrix", "Top moves · 30 days", "Next 30 days"]   # R8 added the matrix panel
            assert pg.locator("#prTitle").text_content() == "Today"                  # wrapped round
            pg.keyboard.press("Escape")
            pg.locator("#present").wait_for(state="hidden")
            assert pg.evaluate("!document.body.classList.contains('presenting')")
            assert errs == [], errs
        finally:
            b.close()


def test_button_opens_and_p_is_ignored_while_typing(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b, pg, errs = ua.open_dashboard(p, site, ua.VIEWPORTS["desktop"])
        try:
            pg.locator("#presentBtn").click()
            assert pg.locator("#present").is_visible()
            pg.locator("#prExit").click()
            assert not pg.locator("#present").is_visible()
            pg.keyboard.press("Control+k")                                         # quick search input takes focus
            pg.wait_for_timeout(300)
            pg.keyboard.type("p")
            assert not pg.locator("#present").is_visible()
            assert errs == [], errs
        finally:
            b.close()


def test_auto_advance(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b, pg, _ = ua.open_dashboard(p, site, ua.VIEWPORTS["desktop"])
        try:
            pg.clock.install()
            pg.keyboard.press("p")
            first = pg.locator("#prTitle").text_content()
            pg.clock.run_for(12500)
            assert pg.locator("#prTitle").text_content() != first
        finally:
            b.close()
