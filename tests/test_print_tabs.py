"""C6: every tab prints cleanly. For each routed view, in print media: only that view shows, no header/tabs/controls, light page with dark text,
no sideways overflow, little dark ink, and Chromium makes a real PDF from it. Needs playwright and Pillow; run `python monitor.py build-site` first."""
import io
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("playwright")
Image = pytest.importorskip("PIL.Image")
import ui_audit as ua  # noqa: E402

pytestmark = pytest.mark.skipif(not (ua.SITE / "index.html").exists(), reason="run python monitor.py build-site first")

ROUTES = ["today", "overview", "companies", "emerging", "activity", "reports", "help", "compare/abbott/quanterix", "trials", "fda", "hiring", "pubs", "events"]


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


@pytest.fixture(scope="module")
def pw():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        yield p


@pytest.mark.parametrize("route", ROUTES)
def test_tab_prints_cleanly(site, pw, route):
    b, pg, errs = ua.open_dashboard(pw, site + "#" + route, {"width": 1000, "height": 900})
    try:
        pg.wait_for_timeout(1500)
        pg.emulate_media(media="print")
        pg.wait_for_timeout(400)
        info = pg.evaluate("""() => {
          const vis = e => { const r = e.getBoundingClientRect(); const c = getComputedStyle(e); return r.width > 0 && r.height > 0 && c.display !== 'none' && c.visibility !== 'hidden'; };
          const views = [...document.querySelectorAll('section.view')].filter(vis);
          const v = views[0];
          const chrome = ['header.top', 'nav.tabs', 'footer', '.ticker', '#loader'].filter(s => [...document.querySelectorAll(s)].some(vis));
          const controls = v ? [...v.querySelectorAll('button:not(.co-card):not(.srt), select, input, textarea')].filter(vis).map(e => e.tagName + '.' + e.className) : [];
          const lum = c => { const m = c.match(/[\\d.]+/g).map(Number); return (0.2126 * m[0] + 0.7152 * m[1] + 0.0722 * m[2]) / 255; };
          const texts = v ? [...v.querySelectorAll('h1,h2,h3,p,td,th,li')].filter(e => vis(e) && e.textContent.trim()) : [];
          const light = texts.filter(e => lum(getComputedStyle(e).color) > 0.45).map(e => e.tagName + ':' + e.textContent.trim().slice(0, 30));
          return {n: views.length, id: v && v.id, h: v ? v.getBoundingClientRect().height : 0, chrome, controls, light, texts: texts.length,
                  bg: getComputedStyle(document.body).backgroundColor, sw: document.documentElement.scrollWidth, vw: window.innerWidth};
        }""")
        assert info["n"] == 1, info                                         # only the open tab prints
        assert info["chrome"] == [] and info["controls"] == [], info       # no header, tabs, footer, buttons or form controls
        assert info["bg"] == "rgb(255, 255, 255)" and info["light"] == [] and info["texts"] > 0, info
        assert info["h"] > 100 and info["sw"] <= info["vw"], info
        png = pg.screenshot(full_page=True)
        im = Image.open(io.BytesIO(png)).convert("L")
        dark = sum(1 for p in im.getdata() if p < 60) / (im.size[0] * im.size[1])
        assert dark < 0.12, f"{route}: {dark:.0%} dark ink"                 # a dark-theme page would be near 100%
        ua.SHOTS.mkdir(parents=True, exist_ok=True)
        (ua.SHOTS / f"C6-{route.split('/')[0]}.png").write_bytes(png)
        pdf = pg.pdf(prefer_css_page_size=True, print_background=True)
        pages = len(re.findall(rb"/Type\s*/Page(?![s])", pdf))
        assert pdf[:4] == b"%PDF" and 1 <= pages <= 40, pages
        assert [e for e in errs if "404" not in e] == [], errs
    finally:
        b.close()
