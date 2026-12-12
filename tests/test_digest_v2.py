"""C3: email digest v2: top 3 moves, a plain quiet-night message, a momentum arrow per company. Rendered in Chromium at 600 and 390 px."""
import datetime as dt
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import monitor  # noqa: E402

TODAY = dt.date(2026, 12, 11)


def it(n, co, title, days_ago, signal=(), source="News"):
    d = (TODAY - dt.timedelta(days=days_ago)).isoformat()
    return {"id": f"i{n}", "competitor": co, "source": source, "title": title, "url": f"https://example.com/{n}", "date": d, "first_seen": d + "T10:00:00+00:00",
            "snippet": "", "signal": list(signal), "publisher": "Example Wire"}


SIGNAL = [it(n, ["Quanterix", "Abbott", "Roche", "BrainScope", "Oculogica"][n % 5], f"High signal story number {n} about a clearance and a new partnership", n % 3, ["FDA", "510(k)"]) for n in range(6)]
QUIET = [it(20 + n, ["Quanterix", "Abbott"][n % 2], f"Routine company update {n}", 1) for n in range(4)]


@pytest.fixture
def cfg():
    return monitor.load_config()


def test_company_momentum_compares_two_weeks_and_ignores_events_and_stale():
    hist = [it(1, "Acme", "a", 1), it(2, "Acme", "b", 2), it(3, "Acme", "c", 3), it(4, "Acme", "d", 4), it(5, "Acme", "e", 0), it(6, "Acme", "f", 9),
            dict(it(7, "Acme", "g", 1), stale=True), dict(it(8, "Acme", "h", 1), event=True), it(9, "Beta", "i", 10), it(10, "Beta", "j", 12), it(11, "Beta", "k", 13), it(12, "Beta", "l", 8)]
    m = monitor.company_momentum(hist, TODAY)
    assert m["Acme"] == ("rising", "▲", "Rising", 5, 1) and m["Beta"][0] == "falling" and (m["Beta"][3], m["Beta"][4]) == (0, 4)
    assert monitor.company_momentum([], TODAY) == {}


def test_top_three_moves_then_the_rest(cfg):
    body = monitor.digest_body(SIGNAL + QUIET, cfg, "", [], strategy=False)
    top = body.split("Top moves")[1].split("More high signal")[0]
    assert top.count("High signal story number") == 3 and "id='quiet'" not in body
    more = body.split("More high signal")[1].split("<h2")[0]
    assert more.count("High signal story number") == 3                                      # the other three signal items, none twice
    assert body.count("High signal story number 0") == 1


def test_quiet_night_message_when_nothing_is_flagged(cfg):
    body = monitor.digest_body(QUIET, cfg, "", [], strategy=False)
    assert monitor.QUIET_NIGHT in body and "Top moves" not in body and "4 lower-priority items below" in body
    empty = monitor.digest_body([], cfg, "", [], strategy=False)
    assert monitor.QUIET_NIGHT in empty and "No new competitor activity found since the last digest" in empty


def test_each_company_heading_carries_a_momentum_arrow(cfg):
    mom = {"Quanterix": ("rising", "▲", "Rising", 6, 1), "Abbott": ("falling", "▼", "Falling", 0, 4), "Roche": ("steady", "■", "Steady", 3, 3)}
    body = monitor.digest_body(SIGNAL[:1] + QUIET, cfg, "", [], strategy=False, momentum=mom)
    assert "▲ Rising" in body and "6 this week, 1 before" in body and "▼ Falling" in body and "#8fe3b0" in body and "#ff8a80" in body
    no = monitor.digest_body(QUIET, cfg, "", [], strategy=False)
    assert "this week," not in no                                                          # no data, no chip


pw = pytest.importorskip("playwright")
import ui_audit as ua  # noqa: E402


@pytest.mark.parametrize("width", [600, 390])
@pytest.mark.parametrize("case", ["busy", "quiet"])
def test_renders_at_600_and_390_without_sideways_scroll(cfg, tmp_path, width, case):
    from playwright.sync_api import sync_playwright
    items = SIGNAL + QUIET if case == "busy" else QUIET
    mom = monitor.company_momentum(items, TODAY)
    page = monitor.shell("2026-12-11", "Daily competitive digest", f"{len(items)} new items", monitor.digest_body(items, cfg, "", [], strategy=False, momentum=mom))
    f = tmp_path / "d.html"
    f.write_text(page, encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": width, "height": 900})
        pg.goto(f.as_uri())
        assert pg.evaluate("document.documentElement.scrollWidth") <= width
        text = pg.locator("body").inner_text()
        if case == "busy":
            assert "Top moves" in text and pg.locator("h2", has_text="Top moves").is_visible() and pg.locator("text=▲").count() + pg.locator("text=■").count() >= 1
        else:
            assert monitor.QUIET_NIGHT in text and pg.locator("#quiet").is_visible()
        ua.SHOTS.mkdir(parents=True, exist_ok=True)
        pg.screenshot(path=str(ua.SHOTS / f"C3-digest-{case}-{width}.png"), full_page=True)
        b.close()
