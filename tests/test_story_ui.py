"""R4: a merged story shows 'N sources' and every outlet's link in the Activity feed. Needs playwright; run build-site first."""
import datetime as dt
import json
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


def feed(items):
    def handler(route):
        if route.request.url.split("?")[0].endswith("/data/items.json"):
            route.fulfill(status=200, content_type="application/json", body=json.dumps(items))
        else:
            route.fallback()
    return ("**/data/**", handler)


def test_activity_shows_n_sources_with_every_link(site):
    from playwright.sync_api import sync_playwright
    d = dt.date.today().isoformat()
    seen = dt.datetime.now(dt.timezone.utc).isoformat()
    base = {"competitor": "Abbott", "source": "News", "date": d, "first_seen": seen, "snippet": "", "signal": []}
    items = [dict(base, id="s1", title="Example story told by two outlets", publisher="Outlet One", url="https://example.org/one",
                  sources=2, also=[{"publisher": "Outlet Two", "url": "https://example.org/two", "title": "Example story told by two outlets, again"}]),
             dict(base, id="s2", title="A story from one outlet only", publisher="Outlet Three", url="https://example.org/three")]
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], route=feed(items))
        try:
            ua.show_tab(pg, "activity")
            chips = pg.locator("#v-activity summary.also")
            assert chips.count() == 1 and chips.first.inner_text().strip() == "2 sources"
            chips.first.click()
            links = pg.locator("#v-activity .also-d a").evaluate_all("els => els.map(a => [a.textContent, a.href])")
            assert links == [["Outlet One", "https://example.org/one"], ["Outlet Two", "https://example.org/two"]]
            ua.SHOTS.mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(ua.SHOTS / "R4-activity-sources-desktop.png"))
            assert pg.locator("#v-activity .item").count() == 2                   # the merged story is one row, not two
            assert [e for e in errs if "404" not in e] == [], errs
        finally:
            b.close()
