"""Q4: the company emblem prints. Cause of the old blank emblem: every emblem of a company used the same SVG ids, so the profile's
emblem pointed at the gradient of an identical emblem sitting in a hidden page, which draws nothing. Ids are now unique per emblem.
Needs playwright and Pillow; run `python monitor.py build-site` first. Writes tests/screenshots/Q4-emblem-print.png."""
import io
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("playwright")
Image = pytest.importorskip("PIL.Image")
import ui_audit as ua  # noqa: E402

pytestmark = pytest.mark.skipif(not (ua.SITE / "index.html").exists(), reason="run python monitor.py build-site first")


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


def ink_share(png):
    im = Image.open(io.BytesIO(png)).convert("RGB")
    px = im.getdata()
    return sum(1 for r, g, b in px if min(r, g, b) < 235) / (im.size[0] * im.size[1])


def test_printed_profile_shows_its_emblem_and_ids_are_unique(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site + "#company/abbott", ua.VIEWPORTS["desktop"])
        try:
            assert pg.locator("#dTitle").inner_text() == "Abbott"
            ids = pg.evaluate("[...document.querySelectorAll('[id]')].map(e => e.id)")
            dup = sorted({i for i in ids if ids.count(i) > 1})
            assert dup == [], dup                                       # no two elements share an id (a gradient reference would pick the wrong one)
            pg.emulate_media(media="print")
            pg.wait_for_timeout(500)
            box = pg.locator("#drawer .av").first
            assert box.locator("svg.emb").count() == 1
            size = box.locator("svg.emb").bounding_box()
            assert size["width"] >= 40 and size["height"] >= 40
            png = box.screenshot()
            ua.SHOTS.mkdir(parents=True, exist_ok=True)
            (ua.SHOTS / "Q4-emblem-print.png").write_bytes(png)
            assert ink_share(png) > 0.04, "the emblem prints blank"
            assert [e for e in errs if "404" not in e] == [], errs
        finally:
            b.close()
