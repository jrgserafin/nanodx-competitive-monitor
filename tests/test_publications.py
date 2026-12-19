"""B6: publications tracker (#pubs). Counts come only from collected titles, journal names and dates; new papers since the last visit are marked."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("playwright")
import ui_audit as ua  # noqa: E402

pytestmark = pytest.mark.skipif(not (ua.SITE / "index.html").exists(), reason="run python monitor.py build-site first")


def pub(n, co, title, journal, date):
    return {"id": f"p{n}", "competitor": co, "source": "Publication", "title": title, "url": f"https://pubmed.ncbi.nlm.nih.gov/{1000 + n}/", "date": date,
            "snippet": f"{journal}. Smith J, Lee K, Park S et al.", "first_seen": date + "T00:00:00+00:00", "signal": []}


ITEMS = [pub(1, "Abbott", "GFAP and UCH-L1 for CT triage in mild TBI", "J Neurotrauma", "2026-12-08"),
         pub(2, "Abbott", "S100B in concussion: a review", "Brain Inj", "2026-11-20"),
         pub(3, "Quanterix", "Plasma glial fibrillary acidic protein in Alzheimer disease", "Alzheimers Dement", "2026-12-01"),
         pub(4, "BrainScope", "Machine learning EEG for concussion", "J Neurotrauma", "2026-10-02"),
         {"id": "n1", "competitor": "Abbott", "source": "News", "title": "GFAP news story", "url": "https://example.org/n", "date": "2026-12-09", "snippet": "", "signal": []}]


def route(items):
    def handler(r):
        if r.request.url.split("?")[0].endswith("/data/items.json"):
            r.fulfill(status=200, content_type="application/json", body=json.dumps(items))
        else:
            r.fallback()
    return ("**/data/**", handler)


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


def test_biomarker_detection_uses_only_title_and_metadata(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], reduced_motion=True)
        try:
            f = lambda title, snip="": pg.evaluate("([t, s]) => nxBiomarkers({title: t, snippet: s})", [title, snip])
            assert f("GFAP and UCH-L1 for triage") == ["GFAP", "UCH-L1"] and f("UCHL1 levels") == ["UCH-L1"] and f("Serum S-100B and S100B") == ["S100B"]
            assert f("Glial fibrillary acidic protein in TBI") == ["GFAP"] and f("Tau in dementia") == [] and f("A paper about GFAPS") == []
            assert f("Biomarkers", "Journal of S100B Studies. Smith J") == ["S100B"]
        finally:
            b.close()


def test_evidence_table_counts_and_lists_sources(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site + "#pubs", ua.VIEWPORTS["desktop"], route=route(ITEMS))
        try:
            pg.wait_for_selector("#pubEvBody tr")
            g = pg.locator('#pubEvBody tr[data-bm="GFAP"]')
            assert g.locator("td").nth(0).inner_text() == "2" and "Abbott, Quanterix" in g.locator("td").nth(1).inner_text() and g.locator("td").nth(2).inner_text() == "2026-12-08"
            assert g.locator("a[href^='https://pubmed.ncbi.nlm.nih.gov/']").count() == 2
            assert pg.locator('#pubEvBody tr[data-bm="UCH-L1"] td').first.inner_text() == "1"
            assert pg.locator('#pubEvBody tr[data-bm="S100B"] td').first.inner_text() == "1"
            assert "4 publication records" in pg.locator("#pubEvNote").inner_text() and "not counted" in pg.locator("#pubEvNote").inner_text()      # the News item is not a paper
        finally:
            b.close()


def test_filters_by_company_and_biomarker(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site + "#pubs", ua.VIEWPORTS["desktop"], route=route(ITEMS))
        try:
            pg.wait_for_selector("#pubBody tr")
            assert pg.locator("#pubBody tr").count() == 4
            pg.select_option("#pubCo", "Abbott")
            assert pg.locator("#pubBody tr").count() == 2
            pg.select_option("#pubBm", "S100B")
            assert pg.locator("#pubBody tr").count() == 1 and "S100B in concussion" in pg.locator("#pubBody").inner_text()
            pg.select_option("#pubCo", "Quanterix")
            assert "No papers match" in pg.locator("#pubBody").inner_text()
            pg.click("#pubReset")
            assert pg.locator("#pubBody tr").count() == 4
        finally:
            b.close()


def test_new_since_last_visit(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site + "#pubs", ua.VIEWPORTS["desktop"], route=route(ITEMS))
        try:
            pg.wait_for_selector("#pubBody tr")
            assert "first visit" in pg.locator("#pubSince").inner_text() and pg.locator("tr[data-new]").count() == 0
            pg.evaluate("nxPubsSave()")
            pg.close()
            more = ITEMS + [pub(9, "Quanterix", "New GFAP assay paper", "Clin Chem", "2026-12-10")]
            pg2 = pg.context.new_page()
            pg2.route(*route(more))
            pg2.goto(site + "#pubs"); pg2.wait_for_selector("#pubBody tr")
            assert pg2.locator("tr[data-new]").count() == 1 and "New GFAP assay paper" in pg2.locator("tr[data-new]").inner_text() and "New" in pg2.locator("tr[data-new] .trk-tag").inner_text()
            assert "1 new since your last visit" in pg2.locator("#pubCount").inner_text()
            pg2.check("#pubNew")
            assert pg2.locator("#pubBody tr").count() == 1
        finally:
            b.close()


def test_empty_data_and_link_from_companies(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site + "#pubs", ua.VIEWPORTS["desktop"], route=route([]))
        try:
            pg.wait_for_selector("#pubBody tr")
            assert "No publications collected yet" in pg.locator("#pubBody").inner_text() and "None named in the collected titles" in pg.locator("#pubEvBody").inner_text()
        finally:
            b.close()
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], reduced_motion=True)
        try:
            ua.show_tab(pg, "companies")
            pg.click("#pubOpen")
            pg.wait_for_selector("#pubBody tr")
            assert pg.locator("#v-pubs").is_visible()
        finally:
            b.close()


@pytest.mark.parametrize("vp_name", ["desktop", "phone"])
def test_publications_fit_and_are_axe_clean(site, vp_name):
    from playwright.sync_api import sync_playwright
    from axe_playwright_python.sync_playwright import Axe
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site + "#pubs", ua.VIEWPORTS[vp_name], route=route(ITEMS))
        try:
            pg.wait_for_selector("#pubBody tr")
            assert pg.evaluate("document.documentElement.scrollWidth") <= ua.VIEWPORTS[vp_name]["width"]
            ua.SHOTS.mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(ua.SHOTS / f"B6-pubs-{vp_name}.png"), full_page=True)
            res = Axe().run(pg, options={"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"]}})
            bad = [(v["id"], [n["target"] for n in v["nodes"]][:3]) for v in res.response.get("violations", [])]
            assert bad == [], bad
        finally:
            b.close()
