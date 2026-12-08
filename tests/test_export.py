"""R9: the Activity CSV equals the current filter, and a company profile prints as a clean page.
Needs playwright; run `python monitor.py build-site` first. Writes tests/screenshots/R9-profile-print.png and a PDF."""
import csv
import datetime as dt
import io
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


def items():
    today = dt.date.today()
    seen = dt.datetime.now(dt.timezone.utc).isoformat()
    mk = lambda n, comp, title, days, src="News", **x: {"id": f"x{n}", "competitor": comp, "source": src, "title": title, "url": f"https://example.org/x{n}",
                                                          "date": (today - dt.timedelta(days=days)).isoformat(), "first_seen": seen, "snippet": "Snippet, with a \"quote\"",
                                                          "signal": ["launch"] if n % 2 else [], **x}
    return [mk(1, "Abbott", "Abbott launches a test", 2, publisher="Outlet One", sources=2,
               also=[{"publisher": "Outlet Two", "url": "https://example.org/two", "title": "t"}]),
            mk(2, "Abbott", "=HYPERLINK(\"https://example.org\",\"click\")", 3),
            mk(3, "Abbott", "Abbott FDA clearance", 4, src="FDA"),
            mk(4, "Quanterix", "Quanterix news", 5),
            mk(5, "Abbott", "Old Abbott item", 60)]


def read_csv(download):
    path = download.path()
    text = Path(path).read_text(encoding="utf-8-sig")
    return list(csv.DictReader(io.StringIO(text))), download.suggested_filename


def test_csv_equals_the_current_filter(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], route=feed(items()))
        try:
            ua.show_tab(pg, "activity")
            pg.select_option("#fCo", "Abbott")                                              # last 30 days is the default range
            shown = pg.locator("#feed .item a.t").all_text_contents()
            assert len(shown) == 3                                                          # the 60-day-old Abbott item and Quanterix are out
            with pg.expect_download() as d:
                pg.click("#csvBtn")
            rows, name = read_csv(d.value)
            assert sorted(r["title"].lstrip("'") for r in rows) == sorted(t.strip() for t in shown)      # the same rows the feed shows
            assert len(rows) == 3 and {r["competitor"] for r in rows} == {"Abbott"}
            assert name.startswith("nanodx-activity-abbott-") and name.endswith(".csv")
            launch = next(r for r in rows if r["title"] == "Abbott launches a test")
            assert launch["sources"] == "2" and "Outlet Two https://example.org/two" in launch["also_reported_by"] and launch["snippet"] == 'Snippet, with a "quote"'
            formula = next(r for r in rows if "HYPERLINK" in r["title"])
            assert formula["title"].startswith("'=")                                        # never starts with =, so a spreadsheet will not run it
            pg.select_option("#fSrc", "FDA")
            with pg.expect_download() as d2:
                pg.click("#csvBtn")
            rows2, name2 = read_csv(d2.value)
            assert [r["title"] for r in rows2] == ["Abbott FDA clearance"] and "-fda-" in name2
            pg.select_option("#fSrc", "")
            pg.select_option("#fRange", "0")                                                # all time now includes the old item
            with pg.expect_download() as d3:
                pg.click("#csvBtn")
            assert len(read_csv(d3.value)[0]) == 4
            assert [e for e in errs if "404" not in e] == [], errs
        finally:
            b.close()


def test_profile_prints_as_a_clean_light_page(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site + "#company/abbott", ua.VIEWPORTS["desktop"], route=feed(items()))
        try:
            assert pg.locator("#dTitle").inner_text() == "Abbott"
            pg.emulate_media(media="print")
            pg.wait_for_timeout(500)
            colors = pg.evaluate("""() => ({body: getComputedStyle(document.body).backgroundColor, drawer: getComputedStyle(document.getElementById('drawer')).backgroundColor,
                text: getComputedStyle(document.querySelector('#drawer h4')).color, pos: getComputedStyle(document.getElementById('drawer')).position,
                buttons: [...document.querySelectorAll('#drawer button')].filter(e => e.offsetParent !== null).length,
                header: getComputedStyle(document.querySelector('header.top')).display,
                views: [...document.querySelectorAll('section.view')].filter(e => e.offsetParent !== null).length})""")
            assert colors["body"] == "rgb(255, 255, 255)" and colors["drawer"] == "rgb(255, 255, 255)"
            assert colors["text"] == "rgb(17, 17, 17)" and colors["pos"] == "static"
            assert colors["buttons"] == 0 and colors["header"] == "none" and colors["views"] == 0
            ua.SHOTS.mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(ua.SHOTS / "R9-profile-print.png"), full_page=True)
            pdf = ua.SHOTS / "R9-profile.pdf"
            pg.pdf(path=str(pdf), format="Letter")
            assert pdf.stat().st_size > 5000
            after = pg.evaluate("""() => [...document.querySelectorAll('#drawer a[href^="https://example.org"]')].map(a => getComputedStyle(a, '::after').content)""")
            assert after and all("(https://example.org/" in c for c in after)                  # a printed link is followed by its address
        finally:
            b.close()
