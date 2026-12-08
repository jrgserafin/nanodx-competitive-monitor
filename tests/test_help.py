"""R12: the Help page explains how to read the dashboard and defines the terms leadership will meet.
Every medical or regulatory term links to a source; terms the dashboard defines itself are marked as such.
Needs playwright and axe-playwright-python; run `python monitor.py build-site` first."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("playwright")
import ui_audit as ua  # noqa: E402

pytestmark = pytest.mark.skipif(not (ua.SITE / "index.html").exists(), reason="run python monitor.py build-site first")

MUST_DEFINE = ["GFAP", "UCH-L1", "510(k)", "De Novo", "PMA", "CLIA", "IVD", "Point-of-care", "Primary completion date", "NCT number", "TBI", "Momentum", "N sources", "Signal"]
SOURCE_HOSTS = ("https://pubmed.ncbi.nlm.nih.gov/", "https://www.fda.gov/", "https://clinicaltrials.gov/")


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


def open_help(pw, site, vp_name):
    b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS[vp_name])
    ua.show_tab(pg, "help")
    pg.wait_for_timeout(600)
    return b, pg, errs


def test_guide_and_glossary_have_the_terms_and_sources(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = open_help(pw, site, "desktop")
        try:
            guide = pg.locator("#readGuide").inner_text()
            for must in ("What am I looking at?", "Where do I start?", "Upcoming", "Rising", "sources", "threat", "How current"):
                assert must.lower() in guide.lower(), must
            assert " we " not in f" {guide.lower()} " and "n't" not in guide and "’t" not in guide        # house style: no we, no contractions
            rows = pg.evaluate("""() => [...document.querySelectorAll('#glossary tbody tr')].map(r => ({term: r.dataset.term, own: !!r.dataset.own,
                meaning: r.children[1].innerText.trim(), href: (r.querySelector('a') || {}).href || ''}))""")
            terms = [r["term"] for r in rows]
            for need in MUST_DEFINE:
                assert any(t.startswith(need) or need in t for t in terms), f"missing {need}"
            assert len(set(terms)) == len(terms)
            for r in rows:
                assert len(r["meaning"]) > 40, r
                if r["own"]:
                    assert r["href"] == ""
                else:
                    assert r["href"].startswith(SOURCE_HOSTS), r                          # an outside term always cites a real page
            assert sum(1 for r in rows if not r["own"]) >= 10
            assert [e for e in errs if "404" not in e] == [], errs
        finally:
            b.close()


@pytest.mark.parametrize("vp_name", ["desktop", "phone"])
def test_help_fits_the_screen_and_is_axe_clean(site, vp_name):
    from playwright.sync_api import sync_playwright
    from axe_playwright_python.sync_playwright import Axe
    with sync_playwright() as pw:
        b, pg, errs = open_help(pw, site, vp_name)
        try:
            w = ua.VIEWPORTS[vp_name]["width"]
            assert pg.evaluate("document.documentElement.scrollWidth") <= w, "page scrolls sideways"
            assert pg.evaluate("(() => { const t = document.querySelector('#glossary .tw'); const r = document.getElementById('glossary').getBoundingClientRect(); return t.getBoundingClientRect().right <= r.right + 1; })()")
            ua.SHOTS.mkdir(parents=True, exist_ok=True)
            pg.locator("#readGuide").scroll_into_view_if_needed()
            pg.screenshot(path=str(ua.SHOTS / f"R12-help-{vp_name}.png"), full_page=True)
            res = Axe().run(pg, options={"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"]}})
            bad = [(v["id"], [n["target"] for n in v["nodes"]][:3]) for v in res.response.get("violations", [])]
            assert bad == [], bad
        finally:
            b.close()
