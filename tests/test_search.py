"""R7: Ctrl-K search over items and companies, with type, company and date filters, keyboard use and highlighted matches.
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
    mk = lambda n, comp, title, days: {"id": f"q{n}", "competitor": comp, "source": "News", "title": title, "url": f"https://example.org/q{n}",
                                       "date": (today - dt.timedelta(days=days)).isoformat(), "first_seen": seen, "snippet": "", "signal": []}
    return [mk(1, "Abbott", "Zebracell assay launched in Europe", 5), mk(2, "Quanterix", "Zebracell partnership with a hospital", 40),
            mk(3, "Abbott", "Quiet maintenance notice", 2)]


def open_search(pw, url, vp):
    b, pg, errs = ua.open_dashboard(pw, url, ua.VIEWPORTS[vp], route=feed(fixture_items()))
    pg.keyboard.press("Control+k")
    pg.locator("#qs.on").wait_for(timeout=5000)
    return b, pg, errs


def rows(pg):
    return pg.locator("#qsRes .qs-r").evaluate_all("els => els.map(e => [e.dataset.kind, e.querySelector('.qs-t').textContent])")


def test_ctrl_k_opens_and_matches_are_highlighted(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = open_search(pw, site, "desktop")
        try:
            assert pg.evaluate("document.activeElement.id") == "qsIn"
            pg.keyboard.type("zebracell")
            heads = [r for r in rows(pg) if r[0] == "item"]
            assert len(heads) == 2
            marks = pg.locator("#qsRes mark").all_text_contents()
            assert len(marks) >= 2 and all(m.lower() == "zebracell" for m in marks)
            assert pg.locator("#qsCount").text_content() == f"{len(rows(pg))} results" or "result" in pg.locator("#qsCount").text_content()
            assert [e for e in errs if "404" not in e] == [], errs
        finally:
            b.close()


def test_filters_narrow_by_type_company_and_date(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = open_search(pw, site, "desktop")
        try:
            pg.keyboard.type("zebracell")
            pg.select_option("#qsCo", "Quanterix")
            assert [r[0] for r in rows(pg)] == ["item"] and "partnership" in rows(pg)[0][1]
            pg.select_option("#qsCo", "")
            pg.select_option("#qsDate", "30")                                           # the 40-day-old headline drops out
            assert [r[1] for r in rows(pg)] == ["Zebracell assay launched in Europe"]
            pg.select_option("#qsDate", "")
            pg.fill("#qsIn", "abbott")
            kinds = {r[0] for r in rows(pg)}
            assert "co" in kinds and "item" in kinds
            pg.click('#qsF [data-qt="co"]')
            assert {r[0] for r in rows(pg)} <= {"co", "em"} and pg.locator('#qsF [data-qt="co"]').get_attribute("aria-pressed") == "true"
            pg.click('#qsF [data-qt="item"]')
            assert {r[0] for r in rows(pg)} == {"item"} and len(rows(pg)) == 2          # both Abbott headlines
            pg.fill("#qsIn", "")
            pg.select_option("#qsDate", "7")
            assert len(rows(pg)) == 2                                                   # filter-only browsing: the two items from the last 7 days
            pg.fill("#qsIn", "nothing matches this")
            assert "No matches" in pg.locator("#qsRes").text_content()
        finally:
            b.close()


def test_keyboard_navigation_enter_and_escape(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = open_search(pw, site, "desktop")
        try:
            pg.keyboard.type("abbott")
            first = pg.locator('#qsRes .qs-r[aria-selected="true"]').get_attribute("id")
            pg.keyboard.press("ArrowDown")
            second = pg.locator('#qsRes .qs-r[aria-selected="true"]').get_attribute("id")
            assert first == "qsr0" and second == "qsr1"
            assert pg.locator("#qsIn").get_attribute("aria-activedescendant") == "qsr1"
            pg.keyboard.press("ArrowUp")
            co_row = pg.locator('#qsRes .qs-r[data-kind="co"]').first
            co_index = co_row.get_attribute("data-n")
            for _ in range(int(co_index)):
                pg.keyboard.press("ArrowDown")
            pg.keyboard.press("Enter")
            pg.wait_for_timeout(700)
            assert pg.locator("#drawer.on").count() == 1 and pg.locator("#dTitle").inner_text() == "Abbott"
            assert pg.evaluate("location.hash") == "#company/abbott"
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(400)
            pg.keyboard.press("Control+k")
            pg.wait_for_timeout(400)
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(400)
            assert pg.locator("#qs").is_hidden()
        finally:
            b.close()


@pytest.mark.parametrize("vp_name", ["desktop", "phone"])
def test_search_dialog_is_axe_clean_and_fits(site, vp_name):
    from playwright.sync_api import sync_playwright
    from axe_playwright_python.sync_playwright import Axe
    with sync_playwright() as pw:
        b, pg, errs = open_search(pw, site, vp_name)
        try:
            pg.wait_for_function("nxArchive().done")                       # opening search loads older items (R11); let it settle before checking
            pg.keyboard.type("zebracell")
            pg.wait_for_timeout(900)                                       # the dialog fades in; axe must measure the settled colours
            res = Axe().run(pg, options={"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"]}})
            bad = [(v["id"], [n["target"] for n in v["nodes"]][:3]) for v in res.response.get("violations", [])]
            assert bad == [], bad
            assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
            ua.SHOTS.mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(ua.SHOTS / f"R7-search-{vp_name}.png"))
        finally:
            b.close()
