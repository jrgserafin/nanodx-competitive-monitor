"""S6: fixes for the known limits that need no secrets, and a check that every limit has an outcome written down.
The first-report fix is tested in tests/test_data_quality.py. Browser tests need playwright; run `python monitor.py build-site` first."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parent.parent


def test_every_known_limit_has_an_outcome_in_decisions():
    text = (ROOT / "DECISIONS.md").read_text(encoding="utf-8")
    sec = text.split("## S6 known limits and issues", 1)[1]
    rows = [r for r in sec.splitlines() if r.startswith("| ") and not r.startswith("| Limit") and not r.startswith("|---")]
    assert len(rows) >= 10
    for r in rows:
        outcome = r.split("|")[2]
        assert any(w in outcome for w in ("**Fixed", "**Blocked", "**By design", "**Left as is", "**Partly fixed", "**Mitigated", "**Cannot be verified", "by design")), r
    for limit in ("blank when a profile is printed", "Data quality panel empty", "scroll sideways with no hint", "Real mail clients"):
        assert any(limit in r for r in rows), limit


pytest.importorskip("playwright")
import ui_audit as ua  # noqa: E402

pytestmark = pytest.mark.skipif(not (ua.SITE / "index.html").exists(), reason="run python monitor.py build-site first")


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


def test_a_wide_table_on_a_phone_hints_that_it_scrolls(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["phone"], reduced_motion=True)
        try:
            ua.show_tab(pg, "companies")
            pg.wait_for_timeout(900)
            grid = pg.locator("#mxGrid")
            assert pg.evaluate("e => e.scrollWidth > e.clientWidth", grid.element_handle())          # it really is wider than the screen
            assert grid.get_attribute("data-more") == "right"
            assert pg.evaluate("getComputedStyle(document.getElementById('mxGrid')).getPropertyValue('--tr').trim()") == "28px"
            pg.evaluate("e => { e.scrollLeft = e.scrollWidth; }", grid.element_handle())
            pg.wait_for_timeout(300)
            assert grid.get_attribute("data-more") == "left"
            pg.evaluate("e => { e.scrollLeft = 40; }", grid.element_handle())
            pg.wait_for_timeout(300)
            assert grid.get_attribute("data-more") == "left right"
        finally:
            b.close()


def test_a_table_that_fits_has_no_hint(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], reduced_motion=True)
        try:
            ua.show_tab(pg, "help")
            pg.wait_for_timeout(900)
            fits = pg.evaluate("[...document.querySelectorAll('#v-help .tw')].filter(e => e.offsetParent && e.scrollWidth <= e.clientWidth + 1).map(e => e.getAttribute('data-more'))")
            assert fits and all(v is None for v in fits)
        finally:
            b.close()
