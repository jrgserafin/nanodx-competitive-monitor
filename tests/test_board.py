"""C1: board summary. One click opens 5 slides (top moves, landscape, trials, FDA, momentum) in presentation mode; "Save as PDF" prints the same 5 slides, one per landscape page."""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("playwright")
import ui_audit as ua  # noqa: E402

pytestmark = pytest.mark.skipif(not (ua.SITE / "index.html").exists(), reason="run python monitor.py build-site first")
TITLES = ["Top moves", "Landscape", "Clinical trials", "FDA", "Momentum"]


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


def test_one_click_opens_five_slides_in_presentation_mode(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], reduced_motion=True)
        try:
            assert pg.evaluate("nxBoard.panels()") == TITLES
            pg.click("#boardBtn")
            assert pg.locator("#present").is_visible() and pg.locator("#prPdf").is_visible()
            seen = []
            for k in range(5):
                seen.append(pg.locator("#prTitle").inner_text().lower())
                assert pg.locator("#prDots i").count() == 5 and pg.locator("#prDots i.on").count() == 1
                assert pg.locator("#prStage h2").first.inner_text().strip() != ""
                pg.keyboard.press("ArrowRight")
            assert seen == [x.lower() for x in TITLES] and pg.locator("#prTitle").inner_text().lower() == "top moves"       # wraps around after 5
            pg.keyboard.press("Escape")
            assert not pg.locator("#present").is_visible()
            pg.keyboard.press("b")                                                             # keyboard route
            assert pg.locator("#present").is_visible() and pg.locator("#prTitle").inner_text().lower() == "top moves"
            pg.keyboard.press("Escape")
            pg.click("#presentBtn")                                                            # the daily deck still works and has no PDF button
            assert pg.locator("#present").is_visible() and not pg.locator("#prPdf").is_visible()
        finally:
            b.close()


def test_slides_say_what_the_data_says(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], reduced_motion=True)
        try:
            pg.click("#boardBtn")
            for _ in range(2):
                pg.keyboard.press("ArrowRight")
            t = pg.locator("#prStage").inner_text()
            assert re.search(r"\d+ tracked clinical trials?", t)
            pg.keyboard.press("ArrowRight")
            assert re.search(r"\d+ FDA records? in the last 12 months", pg.locator("#prStage").inner_text())
            pg.keyboard.press("ArrowRight")
            assert "Momentum" in pg.locator("#prStage").inner_text() and re.search(r"\d+ items against \d+", pg.locator("#prStage").inner_text())
        finally:
            b.close()


def test_pdf_from_the_print_styles_has_five_landscape_pages(site, tmp_path):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], reduced_motion=True)
        try:
            pg.evaluate("nxBoard.build()")
            assert pg.locator("#boardDoc .bd-slide").count() == 5
            pdf = tmp_path / "board.pdf"
            pg.pdf(path=str(pdf), prefer_css_page_size=True, print_background=True)
            data = pdf.read_bytes()
            pages = re.findall(rb"/Type\s*/Page(?![s])", data)
            assert len(pages) == 5, len(pages)
            boxes = re.findall(rb"/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)\s*\]", data)
            assert boxes and all(float(w) > float(h) for w, h in boxes)                           # landscape
            ua.SHOTS.mkdir(parents=True, exist_ok=True)
            pg.emulate_media(media="print")
            for n in (1, 2):
                pg.locator(f'.bd-slide[data-slide="{n}"]').screenshot(path=str(ua.SHOTS / f"C1-board-slide{n}.png"))
            assert pg.locator("#main").is_hidden()                                                # the page itself is not in the PDF
        finally:
            b.close()


def test_print_button_builds_the_slides_and_cleans_up(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], reduced_motion=True)
        try:
            pg.evaluate("() => { window.print = function(){ window.__printed = document.querySelectorAll('#boardDoc .bd-slide').length; window.__cls = document.body.className; window.dispatchEvent(new Event('afterprint')); }; }")
            pg.click("#boardBtn")
            pg.click("#prPdf")
            pg.wait_for_function("window.__printed !== undefined")
            assert pg.evaluate("window.__printed") == 5 and "printing-board" in pg.evaluate("window.__cls")
            assert not pg.evaluate("document.body.classList.contains('printing-board')")           # afterprint restores the page
        finally:
            b.close()


@pytest.mark.parametrize("vp_name", ["desktop", "phone"])
def test_board_mode_is_axe_clean(site, vp_name):
    from playwright.sync_api import sync_playwright
    from axe_playwright_python.sync_playwright import Axe
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS[vp_name], reduced_motion=True)
        try:
            pg.click("#boardBtn")
            ua.SHOTS.mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(ua.SHOTS / f"C1-present-{vp_name}.png"))
            res = Axe().run(pg, options={"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"]}})
            bad = [(v["id"], [n["target"] for n in v["nodes"]][:3]) for v in res.response.get("violations", [])]
            assert bad == [], bad
        finally:
            b.close()
