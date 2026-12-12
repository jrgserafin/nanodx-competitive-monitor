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
        pg = b.new_context(bypass_csp=True, viewport=ua.VIEWPORTS[vp]).new_page()
        pg.goto(site)
        pg.locator("#ldGo").click()
        pg.locator("#loader.done").wait_for(state="attached", timeout=30000)
        pg.wait_for_timeout(2500)
        intro = int(pg.locator("#lsA").inner_text())
        header = int(pg.locator("#srcCount").text_content())
        today_txt = pg.locator("#tdStatus").inner_text()
        today = nums(re.search(r"(?:all )?(\d+) sources? ", today_txt).group(0))[0]
        pg.locator('[data-tab="overview"]').first.click()
        pg.wait_for_timeout(2000)
        overview = int(pg.locator("#hcSources").inner_text())
        b.close()
    assert "healthy" in today_txt, today_txt     # the fixture data has no failing sources, so all three read "all N healthy"
    assert intro == header == today == overview, f"intro {intro}, header {header}, today {today}, overview {overview}"


def aged_health(days):
    """A route that serves the real health.json with its timestamp moved `days` into the past."""
    import datetime as dt
    import json

    def handler(route):
        if route.request.url.split("?")[0].endswith("/data/health.json"):
            h = json.loads((ua.SITE / "data" / "health.json").read_text(encoding="utf-8"))
            h["checked"] = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)).isoformat()
            route.fulfill(status=200, content_type="application/json", body=json.dumps(h))
        else:
            route.fallback()
    return ("**/data/**", handler)


def test_source_count_does_not_depend_on_the_age_of_the_data(site):
    """S2: with 3-day-old data the header sentence starts with the age ("Data is 3 days old"), so its first number is 3, not the
    source count. The count is read from its own element and still equals the intro, Today and Overview."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b, pg, errs = ua.open_dashboard(p, site, ua.VIEWPORTS["desktop"], route=aged_health(3))
        try:
            sentence = pg.locator("#statusTxt").inner_text()
            assert "days old" in sentence, sentence
            count = int(pg.locator("#srcCount").text_content())
            assert nums(sentence)[0] == 3 and count != 3        # the old way of reading the number would have returned 3
            assert count == int(pg.locator("#lsA").inner_text())
            today = nums(re.search(r"(?:all )?(\d+) sources? ", pg.locator("#tdStatus").inner_text()).group(0))[0]
            pg.locator('[data-tab="overview"]').first.click()
            pg.wait_for_timeout(1500)
            assert count == today == int(pg.locator("#hcSources").inner_text())
        finally:
            b.close()
