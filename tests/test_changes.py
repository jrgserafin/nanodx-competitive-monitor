"""B2: the profile shows what changed in the last 7 days (judged by when this site first saw each record): new trials, trial status changes,
new FDA records, new jobs and website changes. Fixture items with fixed first_seen times; needs playwright, run `python monitor.py build-site`."""
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("playwright")
import ui_audit as ua  # noqa: E402

pytestmark = pytest.mark.skipif(not (ua.SITE / "index.html").exists(), reason="run python monitor.py build-site first")


def ago(days):
    return (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)).isoformat(timespec="seconds")


def day(days):
    return (dt.date.today() - dt.timedelta(days=days)).isoformat()


def it(n, source, title, seen_days, **x):
    return {"id": f"c{n}", "competitor": "Abbott", "source": source, "title": title, "url": x.pop("url", f"https://example.org/c{n}"),
            "date": day(seen_days), "first_seen": ago(seen_days), "snippet": "", "signal": [], **x}


def items():
    ct = lambda n, nct, status, seen: it(n, "Clinical trial", f"Study {nct} ({status})", seen, url=f"https://clinicaltrials.gov/study/{nct}")
    return [ct(1, "NCT10000001", "Recruiting", 20), ct(2, "NCT10000001", "Completed", 2),          # status change this week
            ct(3, "NCT10000002", "Recruiting", 3),                                                   # first seen this week
            ct(4, "NCT10000003", "Recruiting", 30), ct(5, "NCT10000003", "Recruiting", 1),           # updated, same status: not a change
            it(6, "FDA", "FDA 510(k) K000001: new cartridge", 1, fda_kind="510(k)"), it(7, "FDA", "FDA 510(k) K000000: old", 12, fda_kind="510(k)"),
            it(8, "Hiring", "Hiring: Regulatory Affairs Manager", 2), it(9, "Website", "New page about the test", 10), it(10, "Website", "Another page", 4),
            it(11, "News", "A news story", 1)]


def feed(rows):
    def handler(route):
        if route.request.url.split("?")[0].endswith("/data/items.json"):
            route.fulfill(status=200, content_type="application/json", body=json.dumps(rows))
        else:
            route.fallback()
    return ("**/data/**", handler)


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


def test_the_diff_finds_each_kind_of_change(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site + "#company/abbott", ua.VIEWPORTS["desktop"], route=feed(items()))
        try:
            pg.wait_for_selector("#pfChanges")
            assert pg.locator("#pfChangeSum").inner_text() == "1 new trial · 1 trial status change · 1 new FDA record · 1 new job · 1 website change"
            card = pg.locator("#pfChanges").inner_text()
            assert "NCT10000002" in card and "NCT10000001: Recruiting to Completed" in card and "K000001" in card and "Regulatory Affairs Manager" in card and "Another page" in card
            assert "K000000" not in card and "New page about the test" not in card and "NCT10000003" not in card and "A news story" not in card
            assert pg.locator("#pfChanges a[href^='https://clinicaltrials.gov/study/']").count() == 2
        finally:
            b.close()


def test_a_quiet_week_says_so(site):
    from playwright.sync_api import sync_playwright
    quiet = [it(1, "News", "Only news", 1), it(2, "FDA", "FDA 510(k) K000009: old", 40, fda_kind="510(k)")]
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site + "#company/abbott", ua.VIEWPORTS["desktop"], route=feed(quiet))
        try:
            pg.wait_for_selector("#pfChanges")
            assert "No new trials, trial status changes, FDA records, jobs or website changes" in pg.locator("#pfChangeSum").inner_text()
        finally:
            b.close()


def test_the_pure_function_uses_the_given_window(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], reduced_motion=True)
        try:
            r = pg.evaluate("([rows, since]) => { const c = nxChanges(rows, since); return {t: c.newTrials.length, s: c.status.length, f: c.fda.length, j: c.jobs.length, w: c.web.length}; }", [items(), ago(15)])
            assert r == {"t": 1, "s": 1, "f": 2, "j": 1, "w": 2}                  # a 15-day window also takes the 12-day-old FDA record and the 10-day-old page
            r0 = pg.evaluate("([rows, since]) => { const c = nxChanges(rows, since); return c.newTrials.length + c.status.length + c.fda.length + c.jobs.length + c.web.length; }", [items(), ago(0)])
            assert r0 == 0
        finally:
            b.close()


@pytest.mark.parametrize("vp_name", ["desktop", "phone"])
def test_changes_card_is_axe_clean_and_fits(site, vp_name):
    from playwright.sync_api import sync_playwright
    from axe_playwright_python.sync_playwright import Axe
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site + "#company/abbott", ua.VIEWPORTS[vp_name], route=feed(items()))
        try:
            pg.wait_for_selector("#pfChanges")
            assert pg.evaluate("document.documentElement.scrollWidth") <= ua.VIEWPORTS[vp_name]["width"]
            ua.SHOTS.mkdir(parents=True, exist_ok=True)
            pg.locator("#pfChanges").screenshot(path=str(ua.SHOTS / f"B2-changes-{vp_name}.png"))
            res = Axe().run(pg, options={"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"]}})
            bad = [(v["id"], [n["target"] for n in v["nodes"]][:3]) for v in res.response.get("violations", [])]
            assert bad == [], bad
        finally:
            b.close()
