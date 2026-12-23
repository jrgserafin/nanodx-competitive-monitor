"""D12: George's morning checklist fits one printed Letter page, its HTML matches its Markdown, and what it tells the reader to use exists."""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import docs_render as dr  # noqa: E402

ROOT = dr.ROOT
MD = (ROOT / "docs" / "morning-checklist.md").read_text(encoding="utf-8")
HTML = ROOT / "docs" / "morning-checklist.html"


def test_html_is_in_step_with_the_markdown():
    assert HTML.read_text(encoding="utf-8") == dr.render(MD), "run python tests/docs_render.py"


def test_checklist_prints_on_exactly_one_letter_page():
    pytest.importorskip("playwright")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page()
        pg.goto(HTML.as_uri())
        pdf = pg.pdf(prefer_css_page_size=True, print_background=True)
        b.close()
    pages = len(re.findall(rb"/Type\s*/Page(?![s])", pdf))
    assert pdf[:4] == b"%PDF" and pages == 1, f"{pages} pages"
    assert MD.count("- [ ]") >= 12                                    # a real checklist, not a paragraph


def test_everything_the_checklist_points_to_exists():
    dash = (ROOT / "dashboard.html").read_text(encoding="utf-8")
    for label in ("What matters", "New in the last two days", "Next 30 days", "My watchlist", "Compare two companies", "What changed in the last 7 days", "Source status", "Run a lookup"):
        assert label.lower() in dash.lower(), label
    assert 'e.key === "b"' in dash and "Save as PDF" in dash
    for f in ("docs/OPERATIONS.md", "docs/RESTORE.md", "competitors.yaml"):
        assert (ROOT / f).exists(), f
    code = (ROOT / "monitor.py").read_text(encoding="utf-8")
    assert "Monitor health: attention needed" in code and "QUIET_NIGHT" in code and "Top moves" in code
    assert "alert_rules:" in (ROOT / "competitors.yaml").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "morning-checklist.html" in readme and "snapshot" in readme and "docs/SECURITY.md" in readme
    ops = (ROOT / "docs" / "OPERATIONS.md").read_text(encoding="utf-8")
    for k in ("update-baselines", "RESTORE.md", "SECURITY.md", "perf_budget.json"):
        assert k in ops, k
