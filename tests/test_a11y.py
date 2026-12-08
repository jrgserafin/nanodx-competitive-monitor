"""P3: accessibility and mobile. axe (WCAG 2 A/AA, 2.1 A/AA and best practice) on every tab at both sizes, keyboard focus visibility, 390 px layout.
Needs playwright + axe-playwright-python + a built site. Writes tests/screenshots/axe-report.json and P3-<tab>-390.png."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("playwright")
pytest.importorskip("axe_playwright_python")
import ui_audit as ua  # noqa: E402

pytestmark = pytest.mark.skipif(not ua.SITE.exists(), reason="run python monitor.py build-site first")
TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"]


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


def axe(pg):
    from axe_playwright_python.sync_playwright import Axe
    res = Axe().run(pg, options={"runOnly": {"type": "tag", "values": TAGS}})
    return [{"id": v["id"], "impact": v["impact"], "nodes": len(v["nodes"]), "target": v["nodes"][0]["target"]} for v in res.response.get("violations", [])]


def test_axe_has_no_violations_on_any_tab_at_either_size(site):
    from playwright.sync_api import sync_playwright
    report = {}
    with sync_playwright() as p:
        for vn, vp in ua.VIEWPORTS.items():
            b, pg, errs = ua.open_dashboard(p, site, vp)
            try:
                for tab in ua.TABS:
                    ua.show_tab(pg, tab)
                    report[f"{vn}/{tab}"] = axe(pg)
                    if vn == "phone":
                        pg.screenshot(path=str(ua.SHOTS / f"P3-{tab}-390.png"))
                        assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), f"{tab}: horizontal scroll at 390 px"
                assert errs == [], errs
            finally:
                b.close()
    (ua.SHOTS / "axe-report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    serious = {k: [v for v in vs if v["impact"] in ("serious", "critical")] for k, vs in report.items()}
    assert all(not v for v in serious.values()), serious
    assert all(not v for v in report.values()), report          # the page is clean for moderate and minor too


JS_FOCUS = """() => { const e = document.activeElement; if (!e || e === document.body) return null;
  const s = getComputedStyle(e), r = e.getBoundingClientRect();
  const ring = (s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0) || (s.boxShadow && s.boxShadow !== 'none');
  return {sig: e.outerHTML.slice(0, 120), tag: e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + (e.className && typeof e.className === 'string' ? '.' + e.className.split(' ')[0] : ''), ring, visible: r.width > 0 && r.height > 0}; }"""


def test_keyboard_reaches_controls_and_shows_a_focus_ring(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b, pg, _ = ua.open_dashboard(p, site, ua.VIEWPORTS["desktop"])
        try:
            for tab in ("today", "companies", "activity", "reports"):
                ua.show_tab(pg, tab)
                pg.evaluate("document.activeElement && document.activeElement.blur(); window.scrollTo(0,0)")
                seen, bad = [], []
                for _ in range(30):
                    pg.keyboard.press("Tab")
                    f = pg.evaluate(JS_FOCUS)
                    if not f:
                        continue
                    seen.append(f["sig"])
                    if f["visible"] and not f["ring"]:
                        bad.append(f["tag"])
                assert len(set(seen)) >= 8, f"{tab}: keyboard reached only {len(set(seen))} controls"
                assert not bad, f"{tab}: focused without a visible ring: {sorted(set(bad))}"
        finally:
            b.close()


def test_tabs_work_with_arrow_keys_and_dialogs_close_with_escape(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b, pg, _ = ua.open_dashboard(p, site, ua.VIEWPORTS["desktop"])
        try:
            pg.locator('nav.tabs button[data-tab="today"]').focus()
            pg.keyboard.press("ArrowRight")
            assert pg.locator('nav.tabs button[aria-selected="true"]').get_attribute("data-tab") == "overview"
            pg.keyboard.press("Control+k")
            pg.locator("#qsIn").wait_for(state="visible")
            pg.wait_for_timeout(400)
            assert pg.evaluate("document.activeElement.id") == "qsIn"
            assert axe(pg) == []
            pg.keyboard.press("Escape")
            pg.locator("#qsIn").wait_for(state="hidden")
        finally:
            b.close()
