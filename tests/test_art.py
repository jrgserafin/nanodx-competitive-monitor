"""D3 / D4 / D6: original SVG art, generative emblems and illustrated states. Needs playwright + a built site for the browser tests.
Regenerate the source files with:  python tests/test_art.py --write"""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
ART = ROOT / "assets" / "art"
HTML = (ROOT / "dashboard.html").read_text(encoding="utf-8")
SYMBOLS = dict(re.findall(r'<symbol id="(a-[a-z]+)" viewBox="([^"]+)">(.*?)</symbol>', HTML, re.S) and
               [(m[0], (m[1], m[2])) for m in re.findall(r'<symbol id="(a-[a-z]+)" viewBox="([^"]+)">(.*?)</symbol>', HTML, re.S)])
GRAD = ('<defs><linearGradient id="nxg" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="64" y2="64"><stop offset="0" stop-color="#8b9be8"/>'
        '<stop offset=".52" stop-color="#5fc4c8"/><stop offset="1" stop-color="#a5f2cc"/></linearGradient></defs>')


def standalone(vb, body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" width="256" height="256">{GRAD}{body}</svg>\n'


def write_sources():
    ART.mkdir(parents=True, exist_ok=True)
    for name, (vb, body) in SYMBOLS.items():
        (ART / f"{name[2:]}.svg").write_text(standalone(vb, body), encoding="utf-8", newline="\n")


NEEDED = {"neuron", "brain", "droplet", "ribbon", "finger", "quiet", "loading", "error"}


def test_art_lives_in_the_repo_as_svg_source_and_matches_the_page():
    assert {n[2:] for n in SYMBOLS} >= NEEDED                               # neurons, brain, droplet, biomarker ribbon, fingerstick + 3 states
    for name, (vb, body) in SYMBOLS.items():
        f = ART / f"{name[2:]}.svg"
        assert f.exists(), f"missing source file {f.name} (run python tests/test_art.py --write)"
        assert f.read_text(encoding="utf-8").replace("\r\n", "\n") == standalone(vb, body)


def test_art_is_used_in_header_section_break_and_intro():
    assert HTML.count('href="#a-neuron"') >= 1 and 'href="#a-ribbon"' in HTML and 'href="#a-brain"' in HTML


pw = pytest.importorskip("playwright")
import ui_audit as ua  # noqa: E402

needs_site = pytest.mark.skipif(not ua.SITE.exists(), reason="run python monitor.py build-site first")


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


def comps():
    data = json.loads((ROOT / "data" / "competitors.json").read_text(encoding="utf-8"))
    return [(c["name"], re.sub(r"^\s*(direct|indirect)\s*·\s*", "", c.get("category") or ("Market topic" if c.get("kind") == "topic" else ""), flags=re.I)) for c in data]


@needs_site
def test_every_competitor_has_a_unique_emblem_and_a_grid_screenshot(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b, pg, errs = ua.open_dashboard(p, site, ua.VIEWPORTS["desktop"])
        try:
            cs = comps()
            assert len(cs) >= 20
            svgs = pg.evaluate("cs => cs.map(c => NxEmblem.svg(c[0], c[1]))", cs)
            strip = lambda s: re.sub(r'data-emblem="[^"]*"|id="[^"]*"|url\(#[^)]*\)|#em\w+', "", s)   # compare the drawing, not the ids
            assert len({strip(s) for s in svgs}) == len(cs), "two emblems are identical"
            again = pg.evaluate("cs => cs.map(c => NxEmblem.svg(c[0], c[1]))", cs)
            assert [strip(s) for s in svgs] == [strip(s) for s in again]                           # the drawing is deterministic (Q4: ids are unique per call)
            assert len({re.search(r'id="(em\w+)"', s).group(1) for s in svgs + again}) == len(svgs) * 2   # and no two emblems share an id
            pg.evaluate("""cs => { const d = document.createElement('div'); d.id = 'emgrid';
              d.style.cssText = 'position:fixed;inset:0;z-index:99999;background:#000;display:grid;grid-template-columns:repeat(8,1fr);gap:14px;padding:24px;align-content:start;color:#fff;font:12px sans-serif';
              d.innerHTML = cs.map(c => '<div style="text-align:center"><div style="width:84px;height:84px;margin:0 auto 6px">' + NxEmblem.svg(c[0], c[1]) + '</div>' + c[0] + '</div>').join('');
              document.body.appendChild(d); }""", cs)
            ua.SHOTS.mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(ua.SHOTS / "D4-emblem-grid.png"))
            assert errs == [], errs
        finally:
            b.close()


@needs_site
def test_emblems_replace_initials_on_companies_tab(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b, pg, errs = ua.open_dashboard(p, site, ua.VIEWPORTS["desktop"])
        try:
            ua.show_tab(pg, "companies")
            n = pg.locator(".co-card .av svg.emb").count()
            assert n >= 10 and pg.locator(".co-card .av:not(:has(svg))").count() == 0
            pg.screenshot(path=str(ua.SHOTS / "D4-companies-desktop.png"))
            assert errs == [], errs
        finally:
            b.close()


def feed(mode):
    def handler(route):
        url = route.request.url.split("?")[0]
        if mode == "error" or not url.endswith("/data/items.json"):
            route.fulfill(status=404, body="")
        else:
            route.fulfill(status=200, content_type="application/json", body="[]")
    return ("**/data/**", handler)


@needs_site
@pytest.mark.parametrize("mode,use", [("empty", "a-quiet"), ("error", "a-error")])
def test_empty_and_error_states_have_an_illustration_and_plain_text(site, mode, use):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b, pg, errs = ua.open_dashboard(p, site, ua.VIEWPORTS["phone"], route=feed(mode))
        try:
            assert pg.locator(f'#tdQuiet use[href="#{use}"]').count() == 1 and pg.locator("#tdQuiet").is_visible()
            pg.screenshot(path=str(ua.SHOTS / f"D6-today-{mode}.png"))
            for tab in ("activity", "companies", "reports", "emerging"):
                ua.show_tab(pg, tab)
                empties = pg.locator(f"#v-{tab} .empty")
                for i in range(empties.count()):
                    e = empties.nth(i)
                    assert e.locator("svg.art").count() == 1 and e.inner_text().strip(), f"{tab}: empty state without art or text"
                pg.screenshot(path=str(ua.SHOTS / f"D6-{tab}-{mode}.png"))
            kinds = {"loading": "a-loading"}
            pg.evaluate("""() => { const d = document.createElement('div'); d.className = 'empty'; d.id = 'forcedLoading';
              d.textContent = 'The point-of-care scan runs with the next scheduled check.'; document.querySelector('#v-reports').appendChild(d); }""")
            pg.wait_for_timeout(200)
            assert pg.locator("#forcedLoading use[href='#a-loading']").count() == 1
        finally:
            b.close()


if __name__ == "__main__" and "--write" in sys.argv:
    write_sources()
    print("wrote", ART)
