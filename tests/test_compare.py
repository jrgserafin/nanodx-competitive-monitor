"""B1: head to head. Pick any two companies and see activity, momentum, latest moves, trials, FDA records and hiring side by side.
The page is a deep link (#compare/<company>/<company>). Needs playwright and axe-playwright-python; run `python monitor.py build-site` first."""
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


def names():
    comps = json.loads((ua.SITE / "data" / "competitors.json").read_text(encoding="utf-8"))
    return [c["name"] for c in comps if c.get("kind") != "topic"]


def open_at(pw, site, frag, vp="desktop"):
    b, pg, errs = ua.open_dashboard(pw, site + frag, ua.VIEWPORTS[vp], reduced_motion=True)
    pg.wait_for_timeout(600)
    return b, pg, errs


def test_deep_link_shows_both_companies_side_by_side(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = open_at(pw, site, "#compare/abbott/quanterix")
        try:
            assert pg.locator("#v-compare").is_visible() and pg.locator("#cmpGrid").is_visible()
            heads = pg.locator(".cmp-top .cmp-head h3").all_text_contents()
            assert heads == ["Abbott", "Quanterix"]
            assert pg.locator("#cmpA").input_value() == "abbott" and pg.locator("#cmpB").input_value() == "quanterix"
            for row in ("momentum", "spark", "moves", "trials", "fda", "hiring", "sources"):
                cells = pg.locator(f'.cmp-row[data-row="{row}"] .cmp-cell')
                assert cells.count() == 2
                a, c = (cells.nth(0).bounding_box(), cells.nth(1).bounding_box())
                assert a["x"] < c["x"] and abs(a["y"] - c["y"]) < 2                       # side by side on a laptop
            assert pg.locator('[data-row="momentum"] .mom').count() == 2
            assert pg.locator('[data-row="moves"] a').count() >= 2
            assert "/#compare/abbott/quanterix" in pg.locator("#cmpLink").inner_text() or "#compare/abbott/quanterix" in pg.locator("#cmpLink").inner_text()
            assert [e for e in errs if "404" not in e] == [], errs
        finally:
            b.close()


def test_changing_a_company_updates_the_address_and_swap_works(site):
    from playwright.sync_api import sync_playwright
    others = [n for n in names() if n not in ("Abbott", "Quanterix")]
    with sync_playwright() as pw:
        b, pg, errs = open_at(pw, site, "#compare/abbott/quanterix")
        try:
            third = others[0]
            slug = pg.evaluate("n => n.toLowerCase().replace(/&/g, 'and').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '')", third)
            pg.select_option("#cmpB", slug)
            pg.wait_for_timeout(500)
            assert pg.evaluate("location.hash") == f"#compare/abbott/{slug}"
            assert pg.locator(".cmp-top .cmp-head h3").all_text_contents() == ["Abbott", third]
            pg.click("#cmpSwap")
            pg.wait_for_timeout(500)
            assert pg.evaluate("location.hash") == f"#compare/{slug}/abbott"
            assert pg.locator(".cmp-top .cmp-head h3").all_text_contents() == [third, "Abbott"]
        finally:
            b.close()


def test_unknown_and_same_company_are_explained(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = open_at(pw, site, "#compare/abbott/no-such-company")
        try:
            assert "No tracked company matches" in pg.locator("#cmpMissing").inner_text() and "no-such-company" in pg.locator("#cmpMissing").inner_text()
            pg.evaluate("location.hash = '#compare/abbott/abbott'")
            pg.wait_for_timeout(500)
            assert "two different companies" in pg.locator("#cmpMissing").inner_text()
        finally:
            b.close()


def test_the_companies_page_links_to_a_default_comparison(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], reduced_motion=True)
        try:
            ua.show_tab(pg, "companies")
            pg.click("#cmpOpen")
            pg.wait_for_timeout(600)
            assert pg.locator("#cmpGrid").is_visible() and pg.locator(".cmp-top .cmp-head h3").count() == 2
        finally:
            b.close()


@pytest.mark.parametrize("vp_name", ["desktop", "phone"])
def test_compare_fits_and_is_axe_clean(site, vp_name):
    from playwright.sync_api import sync_playwright
    from axe_playwright_python.sync_playwright import Axe
    with sync_playwright() as pw:
        b, pg, errs = open_at(pw, site, "#compare/abbott/quanterix", vp_name)
        try:
            assert pg.evaluate("document.documentElement.scrollWidth") <= ua.VIEWPORTS[vp_name]["width"]
            if vp_name == "phone":
                cells = pg.locator('.cmp-row[data-row="moves"] .cmp-cell')
                assert cells.nth(1).bounding_box()["y"] > cells.nth(0).bounding_box()["y"]           # stacked on a phone
                assert pg.locator('.cmp-row[data-row="moves"] .cmp-who').first.is_visible()          # each block names its company
            ua.SHOTS.mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(ua.SHOTS / f"B1-compare-{vp_name}.png"), full_page=True)
            res = Axe().run(pg, options={"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"]}})
            bad = [(v["id"], [n["target"] for n in v["nodes"]][:3]) for v in res.response.get("violations", [])]
            assert bad == [], bad
        finally:
            b.close()
