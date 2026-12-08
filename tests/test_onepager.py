"""P2: executive weekly one-pager (data/weekly/<date>.html), strategy content follows publish_strategy."""
import datetime as dt
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import monitor  # noqa: E402

END = dt.date(2026, 12, 7)   # a Monday


def mk(n, comp, title, d, sig, source="News"):
    return {"id": f"w{n}", "competitor": comp, "source": source, "title": title, "url": f"https://example.com/{n}", "date": d.isoformat(),
            "first_seen": d.isoformat() + "T08:00:00+00:00", "snippet": "", "signal": sig}


ITEMS = [mk(1, "Quanterix", "Quanterix wins FDA clearance for a blood test", END - dt.timedelta(days=1), ["FDA", "510(k)", "approval"]),
         mk(2, "Abbott", "Abbott launches a cartridge reader upgrade", END - dt.timedelta(days=2), ["launch"]),
         mk(3, "Roche", "Roche raises capital for diagnostics unit", END - dt.timedelta(days=3), ["raises", "partnership"]),
         mk(4, "Oculogica", "Oculogica partners with a hospital network", END - dt.timedelta(days=4), ["partnership"]),
         mk(5, "BrainScope", "BrainScope reports new study data", END - dt.timedelta(days=5), ["concussion"]),
         mk(6, "InfraScan", "InfraScan expands distribution", END - dt.timedelta(days=6), ["launch"]),
         mk(7, "Genalyte", "Genalyte hires a commercial chief", END - dt.timedelta(days=2), []),
         mk(8, "Wondfo", "Wondfo schedules a product webinar", END + dt.timedelta(days=9), ["launch"])]


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(monitor, "DATA", tmp_path)
    monkeypatch.setattr(monitor, "today_et", lambda: END)
    monkeypatch.setattr(monitor, "ask_claude", lambda *a, **k: None)
    monkeypatch.setattr(monitor, "regulatory_record", lambda cfg: {})
    monkeypatch.setattr(monitor, "send_email", lambda *a, **k: True)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    (tmp_path / "items.json").write_text(json.dumps(ITEMS), encoding="utf-8")
    (tmp_path / "state.json").write_text("{}", encoding="utf-8")
    return tmp_path


def test_top_moves_are_five_flagged_items_ranked(world):
    mv = monitor.top_moves([i for i in ITEMS if i["date"] <= END.isoformat()])
    assert len(mv) == 5 and mv[0]["id"] == "w1" and all(i["signal"] for i in mv)


def test_threat_change_notes():
    ch = monitor.threat_changes(["A", "B", "C", "D"], {"A": "high", "B": "low", "C": "medium"}, {"A": "medium", "B": "low"})
    assert ch == [("A", "high", "medium", "was medium"), ("B", "low", "low", "unchanged"), ("C", "medium", None, "new rating")]


def test_weekly_writes_the_dated_one_pager_and_links_it_in_the_index(world):
    monitor.weekly()
    f = world / "weekly" / "2026-12-07.html"
    assert f.exists()
    html = f.read_text(encoding="utf-8")
    moves = html.split("<h2>Top moves</h2>")[1].split("</ol>")[0]
    assert moves.count("<li><a href=") == 5 and "Wondfo" not in moves                      # future-dated item is a catalyst, not a move
    assert "Quanterix wins FDA clearance" in html and "Wondfo schedules a product webinar" in html     # the future-dated item is the catalyst
    idx = json.loads((world / "weekly" / "index.json").read_text(encoding="utf-8"))
    assert idx[0]["onepager"] == "2026-12-07.html"


def test_public_one_pager_hides_threat_levels_unless_publish_strategy_is_on(world, monkeypatch):
    cfg = monitor.load_config()
    direct = monitor.direct_names(cfg)
    assert direct
    changes = monitor.threat_changes(direct, {direct[0]: "high"}, {})
    start = END - dt.timedelta(days=7)
    private = monitor.onepager_html("2026-W50", start, END, [], changes, "", [])
    public = monitor.onepager_html("2026-W50", start, END, [], [], "Threat levels are sent by email only (publish_strategy is off for this public repository).", [])
    assert "high" in private and direct[0] in private
    assert "high" not in public.lower().split("<h2>threat change")[1].split("<h2>upcoming")[0]
    assert "email only" in public


pw = pytest.importorskip("playwright")
import ui_audit as ua  # noqa: E402


def test_print_preview_pdf_is_one_page_and_screenshot(world):
    from playwright.sync_api import sync_playwright
    monitor.weekly()
    f = world / "weekly" / "2026-12-07.html"
    ua.SHOTS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 900, "height": 1100})
        pg.goto(f.as_uri())
        pg.screenshot(path=str(ua.SHOTS / "P2-onepager.png"), full_page=True)
        pdf = pg.pdf(format="Letter", print_background=True)
        out = ua.SHOTS / "P2-onepager.pdf"
        out.write_bytes(pdf)
        b.close()
    pages = len(re.findall(rb"/Type\s*/Page[^s]", pdf))
    assert pdf[:4] == b"%PDF" and pages == 1, f"{pages} pages"
