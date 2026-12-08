"""R5: momentum = items in the last 30 days against the 30 days before, shown on Companies and Overview.
Needs playwright; run `python monitor.py build-site` first."""
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("playwright")
import ui_audit as ua  # noqa: E402

pytestmark = pytest.mark.skipif(not (ua.SITE / "index.html").exists(), reason="run python monitor.py build-site first")

# (items in the last 30 days, items in the 30 days before) -> label
MATH = [((0, 0), "none"), ((10, 5), "rising"), ((6, 5), "steady"), ((3, 0), "rising"), ((2, 0), "steady"), ((1, 0), "steady"),
        ((5, 10), "falling"), ((1, 4), "falling"), ((0, 3), "falling"), ((0, 2), "steady"), ((4, 5), "steady"), ((12, 15), "steady"),
        ((9, 12), "falling"), ((14, 12), "steady"), ((15, 11), "rising"), ((5, 5), "steady")]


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


def fixture_items():
    today = dt.date.today()
    seen = dt.datetime.now(dt.timezone.utc).isoformat()
    out = []

    def add(comp, days_ago, n=1):
        for k in range(n):
            out.append({"id": f"{comp}-{days_ago}-{k}", "competitor": comp, "source": "News", "title": f"{comp} story {days_ago}-{k}",
                        "url": f"https://example.org/{comp}/{days_ago}/{k}", "date": (today - dt.timedelta(days=days_ago)).isoformat(),
                        "first_seen": seen, "snippet": "", "signal": []})
    add("Abbott", 3, 6); add("Abbott", 29, 4); add("Abbott", 45, 2)                  # 10 now, 2 before -> rising (day 29 still counts as now)
    add("Quanterix", 31, 4); add("Quanterix", 50, 4); add("Quanterix", 5, 2)           # 2 now, 8 before (day 31 counts as before) -> falling
    add("Roche", 10, 3); add("Roche", 40, 3)                                           # 3 and 3 -> steady
    out.append({"id": "ev", "competitor": "Abbott", "source": "Clinical trial", "title": "Primary completion due: x", "url": "https://clinicaltrials.gov/study/NCT00000001",
                "date": (today + dt.timedelta(days=5)).isoformat(), "first_seen": seen, "snippet": "", "signal": [], "event": True})   # a future event is not activity
    return out


def test_the_math(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"])
        try:
            got = pg.evaluate("pairs => pairs.map(p => window.nxMomentum(p[0], p[1]).k)", [list(m[0]) for m in MATH])
            assert got == [m[1] for m in MATH]
            assert errs == [], errs
        finally:
            b.close()


@pytest.mark.parametrize("vp_name", ["desktop", "phone"])
def test_labels_show_on_companies_and_overview_from_the_data(site, vp_name):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS[vp_name], route=feed(fixture_items()))
        try:
            ua.show_tab(pg, "companies")
            label = lambda co: pg.locator(f'.co-card[data-co="{co}"] [data-mom]').get_attribute("data-mom")
            assert (label("Abbott"), label("Quanterix"), label("Roche")) == ("rising", "falling", "steady")
            assert "10 items in the last 30 days, 2 in the 30 days before" in pg.locator('.co-card[data-co="Abbott"] [data-mom]').get_attribute("title")
            ua.show_tab(pg, "overview")
            rank = pg.locator("#rank button")
            labels = {rank.nth(i).get_attribute("data-co"): rank.nth(i).locator("[data-mom]").get_attribute("data-mom") for i in range(rank.count())}
            assert labels["Abbott"] == "rising" and labels["Roche"] == "steady"
            ua.SHOTS.mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(ua.SHOTS / f"R5-overview-{vp_name}.png"))
            assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
            assert [e for e in errs if "404" not in e] == [], errs
        finally:
            b.close()


def test_momentum_labels_pass_contrast(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], route=feed(fixture_items()))
        try:
            for tab in ("companies", "overview"):
                ua.show_tab(pg, tab)
                assert ua.contrast_failures(pg) == [], tab
        finally:
            b.close()
