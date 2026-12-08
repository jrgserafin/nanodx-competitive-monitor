"""T4 follow-up: the header, the intro loader and Today show the same source count, from one shared computation."""
import re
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


def nums(text):
    return [int(x) for x in re.findall(r"\d+", text)]


@pytest.mark.parametrize("vp", ["desktop", "phone"])
def test_header_intro_and_today_agree_on_the_source_count(site, vp):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_context(viewport=ua.VIEWPORTS[vp]).new_page()
        pg.goto(site)
        pg.locator("#ldGo").click()
        pg.locator("#loader.done").wait_for(state="attached", timeout=30000)
        pg.wait_for_timeout(2500)
        intro = int(pg.locator("#lsA").inner_text())
        header = nums(pg.locator("#statusTxt").inner_text())[0]
        today_txt = pg.locator("#tdStatus").inner_text()
        today = nums(re.search(r"(?:all )?(\d+) sources? ", today_txt).group(0))[0]
        pg.locator('[data-tab="overview"]').first.click()
        pg.wait_for_timeout(2000)
        overview = int(pg.locator("#hcSources").inner_text())
        b.close()
    assert "healthy" in today_txt, today_txt     # the fixture data has no failing sources, so all three read "all N healthy"
    assert intro == header == today == overview, f"intro {intro}, header {header}, today {today}, overview {overview}"
