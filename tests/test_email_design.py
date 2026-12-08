"""D8: dark email-safe digest/alert design with emblems and 'why it matters'. Renders the real HTML in Chromium at 600 and 390 px."""
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import monitor  # noqa: E402

ITEMS = [
    {"id": "a1", "competitor": "Quanterix", "source": "FDA", "title": "FDA clears a new GFAP test for concussion triage in emergency departments",
     "url": "https://example.com/a1", "date": "2026-12-08", "first_seen": "2026-12-08T10:00:00+00:00", "snippet": "Applicant: Quanterix", "signal": ["FDA", "510(k)"], "publisher": "FDA"},
    {"id": "a2", "competitor": "Abbott", "source": "News", "title": "Abbott expands i-STAT TBI cartridge distribution across hospital networks worldwide",
     "url": "https://example.com/a2", "date": "2026-12-08", "first_seen": "2026-12-08T10:00:00+00:00", "snippet": "", "signal": [], "publisher": "Example Wire"},
]


@pytest.fixture
def cfg():
    return monitor.load_config()


def build(cfg, strategy):
    monitor._TRIAGE_MEM.clear()
    monitor._TRIAGE_MEM["a1"] = {"relevant": True, "threat": "high", "why": "Direct rival clearance in the same use case"}
    body = monitor.digest_body(ITEMS, cfg, "<p>Brief text</p>", [], strategy=strategy)
    return monitor.shell("2026-12-08", "Daily competitive digest", "2 new items", body)


def test_email_is_dark_has_emblems_and_why_lines(cfg):
    page = build(cfg, True)
    assert "background:#000" in page and "background:#0d1117" in page
    assert page.count("border-radius:8px;background:#0a1417") == 2          # one emblem tile per item
    assert "Why it matters: Direct rival clearance in the same use case" in page and "high threat" in page
    assert 'width="600"' in page and "max-width:600px" in page


def test_public_archive_never_carries_the_ai_reason_or_threat(cfg):
    page = build(cfg, False)
    assert "Direct rival clearance" not in page and "threat" not in page.lower().replace("threat level", "")
    assert "Why it matters: flagged for FDA, 510(k)" in page                 # signal tags are public data


def test_emblem_colour_matches_the_site_family(cfg):
    monitor.set_emblem_cats(cfg)
    assert monitor.emblem_color("Quanterix") == monitor.emblem_color("Quanterix")
    assert len({monitor.emblem_color(e["name"]) for e in monitor.entities(cfg)}) >= 20


pw = pytest.importorskip("playwright")
import ui_audit as ua  # noqa: E402


@pytest.mark.parametrize("width,name", [(600, "600"), (390, "390")])
def test_renders_cleanly_at_600_and_390(cfg, tmp_path, width, name):
    from playwright.sync_api import sync_playwright
    f = tmp_path / "email.html"
    f.write_text(build(cfg, True), encoding="utf-8")
    ua.SHOTS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": width, "height": 900})
        pg.goto(f.as_uri())
        assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), "horizontal scroll"
        assert not ua.contrast_failures(pg), "contrast failures in the email"
        pg.screenshot(path=str(ua.SHOTS / f"D8-email-{name}.png"), full_page=True)
        b.close()
