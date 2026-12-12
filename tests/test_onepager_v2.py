"""C2: executive one-pager v2: emblems and sparklines per company, still exactly one page when printed, even with the fullest content."""
import datetime as dt
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import monitor  # noqa: E402

END = dt.date(2026, 12, 7)
START = END - dt.timedelta(days=7)


def test_week_momentum_needs_a_real_change():
    f = monitor.week_momentum
    assert f(0, 0)[0] == "none" and f(5, 5)[0] == "steady" and f(1, 0)[0] == "steady"       # one extra item is noise
    assert f(4, 2)[0] == "rising" and f(2, 4)[0] == "falling" and f(3, 2)[0] == "steady" and f(10, 6)[0] == "steady" or f(10, 6)[0] == "rising"
    assert f(6, 2) == ("rising", "▲", "Rising") and f(1, 4) == ("falling", "▼", "Falling")


def test_momentum_rows_use_prior_weeks_and_drop_silent_companies():
    counts = [{"name": "A", "this_week": 5, "last_week": 1, "signal": 2}, {"name": "B", "this_week": 0, "last_week": 0, "signal": 0},
              {"name": "C", "this_week": 0, "last_week": 3, "signal": 0}, {"name": "D", "this_week": 0, "last_week": 0, "signal": 0}]
    rows = monitor.momentum_rows(counts, [{"A": 1, "B": 0, "C": 2}, {"A": 2, "B": 0, "C": 3}], limit=10)
    assert [r["name"] for r in rows] == ["A", "C"]                                          # B and D never had activity
    assert rows[0]["series"] == [1, 2, 5] and rows[0]["key"] == "rising" and rows[1]["series"] == [2, 3, 0] and rows[1]["key"] == "falling"
    assert len(monitor.momentum_rows(counts, [], limit=1)) == 1


def test_sparkline_and_emblem_are_inline_svg():
    sp = monitor.sparkline_svg([0, 2, 5, 1])
    assert sp.startswith("<svg") and "<polyline" in sp and "aria-label='4 weeks, latest 1, highest 5'" in sp
    one = monitor.sparkline_svg([3])
    assert "<polyline" not in one and "<circle" in one and "1 week," in one
    flat = monitor.sparkline_svg([0, 0, 0])
    assert "<polyline" in flat
    monitor.EMBLEM_CATS["Acme"] = "Biomarker platform"
    em = monitor.emblem_svg("Acme")
    assert em.startswith("<svg") and "Acme emblem" in em and "<text" in em


def full_page():
    names = [f"Company {n}" for n in range(1, 11)]
    for n in names:
        monitor.EMBLEM_CATS[n] = "TBI blood test (POC)"
    counts = [{"name": n, "this_week": 12 - i, "last_week": i, "signal": 2} for i, n in enumerate(names)]
    prior = [{n: (w + i) % 5 for i, n in enumerate(names)} for w in range(7)]
    mom = monitor.momentum_rows(counts, prior)
    moves = [{"title": "A deliberately long headline about a clearance and a partnership that fills most of two lines in the printed page " + str(k), "url": f"https://example.org/{k}",
              "competitor": names[k], "source": "News", "date": "2026-12-05", "signal": ["FDA", "510(k)", "clearance", "partnership"]} for k in range(5)]
    cats = [{"title": "A trial date with a long name that also wraps " + str(k), "url": f"https://example.org/c{k}", "competitor": names[k], "source": "Clinical trial", "date": f"2026-12-{20 + k}"} for k in range(6)]
    direct = names[:8]
    changes = monitor.threat_changes(direct, {n: "high" for n in direct}, {})
    return monitor.onepager_html("2026-W50", START, END, moves, changes, "", cats, mom), mom


def test_page_has_a_sparkline_and_emblem_per_company_row():
    html, mom = full_page()
    assert html.count("<polyline") == len(mom) == 10 and html.count("emblem'") >= 10
    assert "Momentum by company" in html and "▲" in html or "■" in html
    assert "Momentum by company" not in monitor.onepager_html("2026-W50", START, END, [], [], "", [])          # older callers still work


pw = pytest.importorskip("playwright")
import ui_audit as ua  # noqa: E402


def test_fullest_page_prints_on_exactly_one_page(tmp_path):
    from playwright.sync_api import sync_playwright
    html, _ = full_page()
    f = tmp_path / "w.html"
    f.write_text(html, encoding="utf-8")
    ua.SHOTS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 900, "height": 1100})
        pg.goto(f.as_uri())
        pg.screenshot(path=str(ua.SHOTS / "C2-onepager-v2.png"), full_page=True)
        pdf = pg.pdf(prefer_css_page_size=True, print_background=True)
        (ua.SHOTS / "C2-onepager-v2.pdf").write_bytes(pdf)
        b.close()
    pages = len(re.findall(rb"/Type\s*/Page(?![s])", pdf))
    assert pdf[:4] == b"%PDF" and pages == 1, f"{pages} pages"


def test_phone_width_has_no_sideways_scroll(tmp_path):
    from playwright.sync_api import sync_playwright
    html, _ = full_page()
    f = tmp_path / "w.html"
    f.write_text(html, encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 390, "height": 800})
        pg.goto(f.as_uri())
        assert pg.evaluate("document.documentElement.scrollWidth") <= 390
        b.close()
