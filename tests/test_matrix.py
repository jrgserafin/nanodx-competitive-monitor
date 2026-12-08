"""R8: the landscape matrix (technology x care setting, stage on each company), built only from competitors.yaml text.
Needs playwright; run `python monitor.py build-site` first."""
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("playwright")
import ui_audit as ua  # noqa: E402

pytestmark = pytest.mark.skipif(not (ua.SITE / "index.html").exists(), reason="run python monitor.py build-site first")
CFG = yaml.safe_load((ua.ROOT / "competitors.yaml").read_text(encoding="utf-8"))
COMPANIES = CFG["competitors"]

# hand-checked against the category and stage text in competitors.yaml (tech, setting, stage)
EXPECTED = {
    "Abbott": ("Biomarker assay", "Point of care", "Mature"),
    "bioMérieux": ("Biomarker assay", "Lab", "Mature"),
    "BrainScope": ("Neuro device", "Not stated", "Growing"),
    "InfraScan": ("Neuro device", "Not stated", "Growing"),
    "BrainBox Solutions": ("Biomarker assay", "Not stated", "Pre-commercial"),
    "GLIA Diagnostics": ("Biomarker assay", "Not stated", "Pre-commercial"),
    "Quanterix": ("Biomarker assay", "Not stated", "Public company"),
    "Genalyte": ("Biomarker assay", "Point of care", "Growing"),
    "Oculogica": ("Neuro device", "Not stated", "Growing"),
    "Sense Neuro Diagnostics": ("Neuro device", "Not stated", "Pre-commercial"),
    "Roche": ("Biomarker assay", "Not stated", "Mature"),
    "QuidelOrtho": ("General diagnostics", "Point of care and lab", "Mature"),
    "Wondfo": ("General diagnostics", "Point of care", "Public company"),
}


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


def classify_in_page(pg):
    return pg.evaluate("""cs => cs.map(c => { const k = window.nxLandClass({category: c.category, profile: c.profile || {}}); return [c.name, k.tech, k.setting, k.stage]; })""",
                       [{"name": c["name"], "category": c["category"], "profile": c.get("profile") or {}} for c in COMPANIES])


def test_every_company_is_classified_from_its_yaml_text(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"])
        try:
            got = {n: (t, s, st) for n, t, s, st in classify_in_page(pg)}
            assert set(got) == {c["name"] for c in COMPANIES}
            for name, want in EXPECTED.items():
                assert got[name] == want, (name, got[name], want)
            # nothing is invented: a value other than "Not stated" must be backed by words in the text
            for c in COMPANIES:
                t, s, st = got[c["name"]]
                cat, stage = c["category"].lower(), ((c.get("profile") or {}).get("stage") or "").lower()
                if s == "Point of care":
                    assert "poc" in cat or "point-of-care" in cat
                if s == "Lab":
                    assert "lab" in cat
                if st == "Mature":
                    assert "mature" in stage or "enterprise" in stage
                if st == "Public company":
                    assert "public" in stage
            assert errs == [], errs
        finally:
            b.close()


def test_grid_shows_every_competitor_once_in_the_right_cell_and_filters_work(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"])
        try:
            ua.show_tab(pg, "companies")
            chips = pg.locator("#mxGrid .mx-chip")
            names = chips.evaluate_all("els => els.map(e => e.dataset.co)")
            assert sorted(names) == sorted(c["name"] for c in COMPANIES)       # each tracked competitor once, topics excluded
            cell = pg.evaluate("""() => { const b = document.querySelector('#mxGrid [data-co="Abbott"]'); const td = b.closest('td'); const col = td.cellIndex;
                return [b.closest('tr').querySelector('th').textContent, document.querySelectorAll('#mxGrid thead th')[col].textContent]; }""")
            assert cell == ["Biomarker assay", "Point of care"]
            assert pg.locator("#mxCount").text_content() == f"{len(COMPANIES)} of {len(COMPANIES)} companies shown"
            pg.select_option("#mxTier", "direct")
            direct = [c["name"] for c in COMPANIES if c["category"].lower().startswith("direct")]
            assert sorted(pg.locator("#mxGrid .mx-chip").evaluate_all("els => els.map(e => e.dataset.co)")) == sorted(direct)
            pg.select_option("#mxStage", "Mature")
            small = set(pg.locator("#mxGrid .mx-chip small").all_text_contents())
            assert small == {"Mature"} and pg.locator("#mxGrid .mx-chip").count() >= 1
            pg.select_option("#mxTech", "Neuro device")
            assert "No company matches" in pg.locator("#mxGrid").text_content()  # no direct, mature neuro device
            pg.click("#mxReset")
            assert pg.locator("#mxGrid .mx-chip").count() == len(COMPANIES)
            pg.locator('#mxGrid [data-co="Abbott"]').click()
            pg.wait_for_timeout(600)
            assert pg.locator("#dTitle").inner_text() == "Abbott" and pg.evaluate("location.hash") == "#company/abbott"
            assert errs == [], errs
        finally:
            b.close()


def test_presentation_mode_has_a_matrix_panel(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"])
        try:
            pg.click("#presentBtn")
            pg.wait_for_timeout(500)
            for _ in range(8):
                if pg.locator("#prTitle").text_content() == "Landscape matrix":
                    break
                pg.keyboard.press("ArrowRight")
                pg.wait_for_timeout(200)
            assert pg.locator("#prTitle").text_content() == "Landscape matrix"
            assert pg.locator("#prStage .mx-chip").count() == len(COMPANIES) and pg.locator("#prStage button").count() == 0
            pg.screenshot(path=str(ua.SHOTS / "R8-presentation-desktop.png"))
        finally:
            b.close()


@pytest.mark.parametrize("vp_name", ["desktop", "phone"])
def test_matrix_is_axe_clean_and_fits(site, vp_name):
    from playwright.sync_api import sync_playwright
    from axe_playwright_python.sync_playwright import Axe
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS[vp_name])
        try:
            ua.show_tab(pg, "companies")
            res = Axe().run(pg, options={"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"]}})
            bad = [(v["id"], [n["target"] for n in v["nodes"]][:3]) for v in res.response.get("violations", [])]
            assert bad == [], bad
            assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")   # the table scrolls inside its own region
            ua.SHOTS.mkdir(parents=True, exist_ok=True)
            pg.locator("#matrix").screenshot(path=str(ua.SHOTS / f"R8-matrix-{vp_name}.png"))
        finally:
            b.close()
