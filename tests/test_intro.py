"""P1: small intro audio, intro on the first visit only, returning visitors land on Today fast, footer replay link."""
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ui_audit as ua  # noqa: E402


def test_intro_audio_is_under_600_kb():
    size = (ua.ROOT / "assets" / "intro.mp3").stat().st_size
    assert size < 600_000, f"intro.mp3 is {size} bytes"


pytest.importorskip("playwright")
needs_site = pytest.mark.skipif(not ua.SITE.exists(), reason="run python monitor.py build-site first")


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


@needs_site
def test_first_visit_shows_the_intro_and_second_visit_lands_on_today_in_under_a_second(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(bypass_csp=True, viewport=ua.VIEWPORTS["desktop"])
        pg = ctx.new_page()
        errs = []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.goto(site)
        pg.locator("#ldGo").wait_for(state="visible", timeout=15000)                  # first visit: the gate with the full intro
        pg.locator("#ldGo").click()
        pg.locator("#ldSkip").click()
        pg.locator("#loader").wait_for(state="hidden", timeout=30000)
        pg.close()
        pg = ctx.new_page()                                                           # second visit: same browser profile, new tab
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        t0 = time.time()
        pg.goto(site)
        pg.wait_for_function("document.getElementById('loader').classList.contains('done')", timeout=5000)
        pg.locator("#v-today").wait_for(state="visible")
        elapsed = time.time() - t0
        assert elapsed < 1.0, f"second visit took {elapsed:.2f}s"
        assert not pg.locator("#ldGo").is_visible()
        assert pg.locator("#tdGreet").text_content().startswith("Good ")
        pg.screenshot(path=str(ua.SHOTS / "P1-second-visit-today.png"))
        # footer replay link brings the intro back
        pg.locator("#replayIntro").click()
        pg.locator("#ldGo").wait_for(state="visible", timeout=15000)
        assert errs == [], errs
        b.close()
