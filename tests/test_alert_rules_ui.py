"""B8: Help shows the high-threat definition (from DESIGN.md) and the alert rules from competitors.yaml. Needs playwright; run `python monitor.py build-site` first."""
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


def test_built_site_carries_the_definition_from_design_md():
    got = json.loads((ua.SITE / "data" / "alert_rules.json").read_text(encoding="utf-8"))
    assert [d["title"] for d in got["definition"]][:2] == ["FDA clearance or approval", "Funding or acquisitions"] and len(got["definition"]) == 4
    assert isinstance(got["rules"], list) and got["problems"] == []


def route(data):
    def handler(r):
        if r.request.url.split("?")[0].endswith("/data/alert_rules.json"):
            r.fulfill(status=200, content_type="application/json", body=json.dumps(data))
        else:
            r.fallback()
    return ("**/data/**", handler)


def test_help_lists_definition_rules_and_problems(site):
    from playwright.sync_api import sync_playwright
    data = {"definition": [{"title": "FDA clearance or approval", "detail": "(510(k), De Novo, PMA)."}, {"title": "Funding or acquisitions", "detail": "large raises."}],
            "rules": [{"name": "Any CPT code news", "keywords": ["CPT code"], "company": "", "source": "", "severity": "high"},
                      {"name": "Mute Abbott launches", "keywords": ["launch"], "company": "Abbott", "source": "News", "severity": "low"}],
            "problems": ["alert_rules entry 3 (x): needs severity high, medium or low, and a keyword, company or source"]}
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site + "#help", ua.VIEWPORTS["desktop"], route=route(data))
        try:
            pg.wait_for_selector("#alertDef li")
            assert pg.locator("#alertDef li").count() == 2 and "Funding or acquisitions" in pg.locator("#alertDef").inner_text()
            assert pg.locator("#alertTable tbody tr").count() == 2
            assert pg.locator('#alertTable tr[data-sev="low"]').inner_text().split("\t")[1] == "Abbott" and "any" in pg.locator('#alertTable tr[data-sev="high"]').inner_text()
            assert "needs severity" in pg.locator("#alertBad").inner_text()
        finally:
            b.close()


def test_help_with_no_rules_says_so_and_is_axe_clean(site):
    from playwright.sync_api import sync_playwright
    from axe_playwright_python.sync_playwright import Axe
    with sync_playwright() as pw:
        for vp in ("desktop", "phone"):
            b, pg, errs = ua.open_dashboard(pw, site + "#help", ua.VIEWPORTS[vp], route=route({"definition": [{"title": "A", "detail": "b"}], "rules": [], "problems": []}))
            try:
                pg.wait_for_selector("#alertNoRules")
                assert "No custom rules" in pg.locator("#alertNoRules").inner_text()
                res = Axe().run(pg, options={"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"]}})
                bad = [(v["id"], [n["target"] for n in v["nodes"]][:3]) for v in res.response.get("violations", [])]
                assert bad == [], bad
            finally:
                b.close()
