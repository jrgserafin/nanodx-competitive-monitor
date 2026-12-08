"""R3: the company profile (#company/<slug>). Needs playwright; run `python monitor.py build-site` first."""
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


def items_feed(items):
    """Replace only data/items.json; every other file comes from the real built site."""
    def handler(route):
        if route.request.url.split("?")[0].endswith("/data/items.json"):
            route.fulfill(status=200, content_type="application/json", body=json.dumps(items))
        else:
            route.fallback()
    return ("**/data/**", handler)


def fixture_items():
    today = dt.date.today()
    seen = dt.datetime.combine(today, dt.time(8)).isoformat() + "+00:00"
    mk = lambda n, src, title, url, d, **x: {"id": f"p{n}", "competitor": "Abbott", "source": src, "title": title, "url": url,
                                             "date": d.isoformat(), "first_seen": seen, "snippet": "", "signal": [], **x}
    return [mk(1, "News", "Recent Abbott headline", "https://example.com/recent", today - dt.timedelta(days=3)),
            mk(2, "News", "Older Abbott headline inside 90 days", "https://example.com/mid", today - dt.timedelta(days=80)),
            mk(3, "News", "Abbott headline outside 90 days", "https://example.com/old", today - dt.timedelta(days=120)),
            mk(4, "Clinical trial", "Example trial of a test (Recruiting)", "https://clinicaltrials.gov/study/NCT00000009", today - dt.timedelta(days=10)),
            mk(5, "Clinical trial", "Primary completion due: Example trial of a test", "https://clinicaltrials.gov/study/NCT00000009",
               today + dt.timedelta(days=200), event=True, date_label="Aug 2027"),
            mk(6, "Website", "Abbott newsroom: new page", "https://example.com/site", today - dt.timedelta(days=5)),
            mk(7, "Publication", "A paper about GFAP", "https://example.com/paper", today - dt.timedelta(days=20))]


def open_profile(pw, url, vp, hash_):
    return ua.open_dashboard(pw, url + hash_, vp, route=items_feed(fixture_items()))


@pytest.mark.parametrize("vp_name", ["desktop", "phone"])
def test_deep_link_opens_the_profile_with_every_section(site, vp_name):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = open_profile(pw, site, ua.VIEWPORTS[vp_name], "#company/abbott")
        try:
            assert pg.locator("#drawer.on").count() == 1
            assert pg.locator("#dTitle").inner_text() == "Abbott"
            assert pg.locator("#drawer .av svg").count() >= 1                       # emblem
            tl = pg.locator("#pfTimeline").text_content()
            assert "Recent Abbott headline" in tl and "inside 90 days" in tl
            assert "outside 90 days" not in tl                                      # only the last 90 days
            assert "Primary completion" not in tl                                   # future events are not timeline entries
            row = pg.locator("#pfTrials tbody tr").first.text_content()
            assert "Recruiting" in row and "NCT00000009" in row and "Aug 2027" in row   # status, id and registry date
            heads = pg.locator("#drawer h4").all_text_contents()
            for need in ("Timeline", "Clinical trials", "FDA regulatory record", "Publications", "Website changes", "Jobs", "Sources watched"):
                assert any(h.startswith(need) for h in heads), (need, heads)
            assert "A paper about GFAP" in pg.locator("#drawer").text_content()
            assert "Abbott newsroom" in pg.locator("#drawer").text_content()
            assert pg.locator("#pfSources .pill").count() > 0
            assert pg.evaluate("location.hash") == "#company/abbott"
            assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
            ua.SHOTS.mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(ua.SHOTS / f"R3-profile-{vp_name}.png"))
            assert [e for e in errs if "404" not in e] == [], errs
        finally:
            b.close()


def test_clicking_a_company_sets_the_deep_link_and_reload_opens_the_same_profile(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"])
        try:
            ua.show_tab(pg, "companies")
            pg.locator('.co-card[data-co="Abbott"]').click()
            pg.wait_for_timeout(600)
            assert pg.evaluate("location.hash") == "#company/abbott" and pg.locator("#dTitle").inner_text() == "Abbott"
            pg.reload()
            pg.wait_for_timeout(500)
            pg.locator("#loader").wait_for(state="hidden", timeout=30000) if pg.locator("#ldGo").count() == 0 else None
            if pg.locator("#ldGo").is_visible():
                pg.locator("#ldGo").click()
                pg.locator("#ldSkip").click()
                pg.locator("#loader").wait_for(state="hidden", timeout=30000)
            pg.wait_for_timeout(2500)
            assert pg.locator("#drawer.on").count() == 1 and pg.locator("#dTitle").inner_text() == "Abbott"
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(500)
            assert pg.evaluate("location.hash") == "#companies"
        finally:
            b.close()


def test_unknown_slug_says_so(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site + "#company/no-such-company", ua.VIEWPORTS["phone"])
        try:
            assert "No tracked company matches" in pg.locator("#pfMissing").inner_text()
            assert pg.locator("#dTitle").inner_text() == "Company not found"
        finally:
            b.close()


@pytest.mark.parametrize("vp_name", ["desktop", "phone"])
def test_profile_is_axe_clean(site, vp_name):
    from playwright.sync_api import sync_playwright
    from axe_playwright_python.sync_playwright import Axe
    with sync_playwright() as pw:
        b, pg, errs = open_profile(pw, site, ua.VIEWPORTS[vp_name], "#company/abbott")
        try:
            res = Axe().run(pg, options={"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"]}})
            bad = [(v["id"], [n["target"] for n in v["nodes"]][:3]) for v in res.response.get("violations", [])]
            assert bad == [], bad
        finally:
            b.close()
