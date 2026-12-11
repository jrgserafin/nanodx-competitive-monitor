"""B9: "My watchlist" on Today and saved views on Activity, stored only in this browser (localStorage in try/catch, with an in-memory fallback)."""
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


def ready(pg):
    pg.wait_for_selector("#tdWatch")
    pg.wait_for_function("document.querySelectorAll('#wlPick option').length > 3")


def test_add_and_remove_from_today_persists_across_reload(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], reduced_motion=True)
        try:
            ready(pg)
            assert "No companies yet" in pg.locator("#tdWatchNote").inner_text()
            pg.select_option("#wlPick", "Quanterix")
            pg.click("#wlAdd")
            assert pg.locator('#tdWatchBody .wl-co[data-co="Quanterix"]').count() == 1
            assert pg.locator('#tdWatchBody .wl-co[data-co="Quanterix"] .mom').count() == 1
            assert pg.locator('#wlPick option[value="Quanterix"]').count() == 0            # already watched, so not offered again
            assert pg.locator('#tdWatchBody .wl-co[data-co="Quanterix"] li a').count() >= 1
            pg.evaluate("localStorage.getItem('ndx-watchlist')") == '["Quanterix"]'
            pg.reload(); ready(pg)
            assert pg.locator('#tdWatchBody .wl-co[data-co="Quanterix"]').count() == 1
            pg.click('#tdWatchBody .wl-rm[data-co="Quanterix"]')
            assert pg.locator("#tdWatchBody .wl-co").count() == 0 and "No companies yet" in pg.locator("#tdWatchNote").inner_text()
        finally:
            b.close()


def test_profile_watch_button_toggles_and_syncs(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site + "#company/abbott", ua.VIEWPORTS["desktop"])
        try:
            pg.wait_for_selector("#dWatch")
            assert pg.locator("#dWatch").get_attribute("aria-pressed") == "false" and pg.locator("#dWatch").inner_text() == "Watch"
            pg.click("#dWatch")
            assert pg.locator("#dWatch").get_attribute("aria-pressed") == "true" and pg.locator("#dWatch").inner_text() == "Watching"
            assert pg.evaluate("nxWatch.list()") == ["Abbott"]
            pg.click("#dWatch")
            assert pg.evaluate("nxWatch.list()") == []
        finally:
            b.close()


def test_a_removed_company_in_storage_is_ignored(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], reduced_motion=True)
        try:
            pg.evaluate("localStorage.setItem('ndx-watchlist', JSON.stringify(['No Such Co', 'Abbott']))")
            pg.reload(); ready(pg)
            assert pg.locator("#tdWatchBody .wl-co").count() == 1 and pg.locator('#tdWatchBody .wl-co[data-co="Abbott"]').count() == 1
            pg.evaluate("localStorage.setItem('ndx-watchlist', '{broken')")
            pg.reload(); ready(pg)                                                       # corrupt value: no crash, empty list
            assert pg.locator("#tdWatchBody .wl-co").count() == 0
        finally:
            b.close()


def test_saved_views_save_apply_and_delete(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], reduced_motion=True)
        try:
            ua.show_tab(pg, "activity")
            pg.wait_for_selector("#feed")
            pg.fill("#q", "gfap")
            pg.select_option("#fRange", "90")
            pg.check("#fSig")
            pg.click("#svSave")
            assert "Type a name first" in pg.locator("#svMsg").inner_text()
            pg.fill("#svName", "GFAP key moves")
            pg.click("#svSave")
            assert 'Saved "GFAP key moves"' in pg.locator("#svMsg").inner_text() and pg.locator("#svList option").count() == 2
            stored = json.loads(pg.evaluate("localStorage.getItem('ndx-views')"))
            assert stored[0]["name"] == "GFAP key moves" and stored[0]["q"] == "gfap" and stored[0]["range"] == "90" and stored[0]["sig"] is True
            pg.fill("#q", ""); pg.select_option("#fRange", "7"); pg.uncheck("#fSig")
            pg.select_option("#svList", label="GFAP key moves")
            assert pg.input_value("#q") == "gfap" and pg.input_value("#fRange") == "90" and pg.is_checked("#fSig")
            assert "Applied" in pg.locator("#svMsg").inner_text() and pg.locator("#svDel").is_enabled()
            pg.reload(); ua.show_tab(pg, "activity")
            assert pg.locator("#svList option").count() == 2                              # survives a reload
            pg.select_option("#svList", label="GFAP key moves")
            pg.click("#svDel")
            assert pg.locator("#svList option").count() == 1 and "Deleted" in pg.locator("#svMsg").inner_text() and pg.locator("#svDel").is_disabled()
        finally:
            b.close()


def test_works_when_the_browser_blocks_storage(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], reduced_motion=True,
                                        init_script="Object.defineProperty(window, 'localStorage', {get(){ throw new Error('blocked'); }});")
        try:
            ready(pg)
            pg.select_option("#wlPick", "Abbott"); pg.click("#wlAdd")
            assert pg.locator('#tdWatchBody .wl-co[data-co="Abbott"]').count() == 1       # kept in memory for this tab
            ua.show_tab(pg, "activity")
            pg.fill("#svName", "x"); pg.click("#svSave")
            assert "this tab only" in pg.locator("#svMsg").inner_text()
        finally:
            b.close()


@pytest.mark.parametrize("vp_name", ["desktop", "phone"])
def test_watchlist_card_fits_and_is_axe_clean(site, vp_name):
    from playwright.sync_api import sync_playwright
    from axe_playwright_python.sync_playwright import Axe
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS[vp_name], reduced_motion=True)
        try:
            ready(pg)
            pg.select_option("#wlPick", "Abbott"); pg.click("#wlAdd")
            assert pg.evaluate("document.documentElement.scrollWidth") <= ua.VIEWPORTS[vp_name]["width"]
            ua.SHOTS.mkdir(parents=True, exist_ok=True)
            pg.locator("#tdWatch").screenshot(path=str(ua.SHOTS / f"B9-watchlist-{vp_name}.png"))
            ua.show_tab(pg, "activity")
            pg.wait_for_selector("#svSave")
            for tab in ("today", "activity"):
                ua.show_tab(pg, tab)
                res = Axe().run(pg, options={"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"]}})
                bad = [(v["id"], [n["target"] for n in v["nodes"]][:3]) for v in res.response.get("violations", [])]
                assert bad == [], (tab, bad)
        finally:
            b.close()
