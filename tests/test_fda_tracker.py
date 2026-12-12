"""B4: FDA tracker (#fda): 510(k), De Novo and PMA records by company and product code, a timeline, and a source link on every row."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("playwright")
import ui_audit as ua  # noqa: E402

pytestmark = pytest.mark.skipif(not (ua.SITE / "index.html").exists(), reason="run python monitor.py build-site first")

PMN = "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpmn/pmn.cfm?ID="


def rec(co, kind, num, date, title, code=None, decision="Substantially Equivalent", url=None):
    r = {"id": f"id-{num}", "competitor": co, "source": "FDA", "title": f"FDA {kind} {num}: {title}", "url": url or PMN + num, "date": date,
         "snippet": f"Applicant: {co}. Decision: {decision}.", "fda_kind": kind, "fda_number": num}
    if code:
        r["product_code"] = code
    return r


REG = {"Abbott": {"checked": "2026-12-01T00:00:00+00:00", "records": [rec("Abbott", "510(k)", "K111111", "2024-03-27", "i-STAT TBI Cartridge", "QAB"), rec("Abbott", "510(k)", "K222222", "2023-09-29", "TBI")]},
       "Quanterix": {"checked": "2026-12-01T00:00:00+00:00", "records": [rec("Quanterix", "510(k)", "DEN200012", "2025-05-01", "Novel marker test", "QZZ"), rec("Quanterix", "PMA", "P200001", "2022-01-15", "Valve", "NIQ", "Approved")]}}


def route():
    def handler(r):
        u = r.request.url.split("?")[0]
        if u.endswith("/data/regulatory.json"):
            r.fulfill(status=200, content_type="application/json", body=json.dumps(REG))
        elif u.endswith("/data/items.json"):
            r.fulfill(status=200, content_type="application/json", body="[]")
        else:
            r.fallback()
    return ("**/data/**", handler)


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


def open_fda(pw, site, vp="desktop"):
    b, pg, errs = ua.open_dashboard(pw, site + "#fda", ua.VIEWPORTS[vp], route=route())
    pg.wait_for_selector("#fdaBody tr")
    return b, pg, errs


def test_table_has_every_record_with_a_source_link(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = open_fda(pw, site)
        try:
            assert pg.locator("#fdaBody tr").count() == 4
            assert pg.locator("#fdaBody a[href^='https://www.accessdata.fda.gov/']").count() == 4
            first = pg.locator("#fdaBody tr").first.inner_text()
            assert "2025-05-01" in first and "Quanterix" in first and "De Novo" in first and "DEN200012" in first and "QZZ" in first      # newest first; DEN classed as De Novo
            assert "denovo.cfm?id=DEN200012" in pg.locator("#fdaBody tr").first.locator("a").get_attribute("href")
            k222 = pg.locator("#fdaBody tr", has_text="K222222").inner_text()
            assert "Not stated" in k222                                                  # no product code on that record
            assert pg.locator("#fdaBody tr", has_text="P200001").inner_text().count("PMA") == 1 and "Approved" in pg.locator("#fdaBody").inner_text()
        finally:
            b.close()


def test_filters_by_company_type_and_product_code(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = open_fda(pw, site)
        try:
            pg.select_option("#fdaCo", "Abbott")
            assert pg.locator("#fdaBody tr").count() == 2 and "2 of 4 records" in pg.locator("#fdaCount").inner_text()
            pg.click("#fdaReset")
            pg.select_option("#fdaKind", "PMA")
            assert pg.locator("#fdaBody tr").count() == 1
            pg.click("#fdaReset")
            pg.select_option("#fdaCode", "QAB")
            assert pg.locator("#fdaBody tr").count() == 1 and "K111111" in pg.locator("#fdaBody").inner_text()
            pg.select_option("#fdaCo", "Quanterix")
            assert "No FDA records match" in pg.locator("#fdaBody").inner_text() and "No dated FDA records" in pg.locator("#fdaTime").inner_text()
        finally:
            b.close()


def test_timeline_has_a_dot_per_dated_record_in_one_lane_per_type(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = open_fda(pw, site)
        try:
            assert pg.locator("#fdaTime svg circle").count() == 4
            assert pg.locator("#fdaTime svg").get_attribute("role") == "img" and "4 FDA records between 2022-01-15 and 2025-05-01" in pg.locator("#fdaTime svg").get_attribute("aria-label")
            texts = pg.locator("#fdaTime svg text").all_text_contents()
            assert {"510(k)", "De Novo", "PMA"} <= set(texts) and "2023" in texts
            xs = [float(c.get_attribute("cx")) for c in pg.locator("#fdaTime svg circle").all()]
            assert min(xs) < max(xs)
        finally:
            b.close()


def test_real_site_data_renders_and_companies_links_to_it(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], reduced_motion=True)
        try:
            ua.show_tab(pg, "companies")
            pg.click("#fdaOpen")
            pg.wait_for_selector("#fdaBody tr")
            assert pg.locator("#fdaBody a").count() >= 1 and pg.locator("#fdaTime svg circle").count() >= 1
        finally:
            b.close()


@pytest.mark.parametrize("vp_name", ["desktop", "phone"])
def test_fda_tracker_fits_and_is_axe_clean(site, vp_name):
    from playwright.sync_api import sync_playwright
    from axe_playwright_python.sync_playwright import Axe
    with sync_playwright() as pw:
        b, pg, errs = open_fda(pw, site, vp_name)
        try:
            assert pg.evaluate("document.documentElement.scrollWidth") <= ua.VIEWPORTS[vp_name]["width"]
            ua.SHOTS.mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(ua.SHOTS / f"B4-fda-{vp_name}.png"), full_page=True)
            res = Axe().run(pg, options={"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"]}})
            bad = [(v["id"], [n["target"] for n in v["nodes"]][:3]) for v in res.response.get("violations", [])]
            assert bad == [], bad
        finally:
            b.close()
