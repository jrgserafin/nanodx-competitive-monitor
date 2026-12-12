"""R11: speed. A repeat visit shows the dashboard in under a second, and older items are not part of the first load.
* split_recent: items.json holds the recent window (ITEMS_WINDOW_DAYS), items-archive.json the rest, nothing lost.
* In the browser: the first load never requests items-archive.json; "All time" and the search box fetch it, once.
* Timing: the second visit in the same browser context (what a returning reader does) is measured three times; the median
  time until the loading screen is gone must be under 1000 ms. The numbers are written to tests/screenshots/R11-speed.json.
Needs playwright; run `python monitor.py build-site` first."""
import datetime as dt
import json
import statistics
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor  # noqa: E402

TODAY = dt.date(2026, 12, 8)


def it(n, days):
    return {"id": f"i{n}", "date": (TODAY - dt.timedelta(days=days)).isoformat()}


def test_split_recent_keeps_future_and_undated_items_in_the_first_file():
    items = [it(1, 0), it(2, 119), it(3, 121), it(4, 400), it(5, -20), {"id": "i6", "first_seen": ""}]
    recent, older = monitor.split_recent(items, today=TODAY, days=120)
    assert [i["id"] for i in recent] == ["i1", "i2", "i5", "i6"]
    assert [i["id"] for i in older] == ["i3", "i4"]
    assert len(recent) + len(older) == len(items)                      # nothing lost


pytest.importorskip("playwright")
import ui_audit as ua  # noqa: E402

needs_site = pytest.mark.skipif(not (ua.SITE / "index.html").exists(), reason="run python monitor.py build-site first")


def site_json(name):
    return json.loads((ua.SITE / "data" / name).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


@needs_site
def test_built_site_splits_the_items_and_loses_none():
    recent, older = site_json("items.json"), site_json("items-archive.json")
    cutoff = (monitor.today_et() - dt.timedelta(days=monitor.ITEMS_WINDOW_DAYS)).isoformat()
    assert all(monitor.item_date(i) >= cutoff for i in recent if monitor.item_date(i))
    assert older and all(monitor.item_date(i) < cutoff for i in older)
    assert not {i["id"] for i in recent} & {i["id"] for i in older}


@needs_site
def test_older_items_load_only_on_demand(site):
    from playwright.sync_api import sync_playwright
    recent, older = site_json("items.json"), site_json("items-archive.json")
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_context(bypass_csp=True, viewport=ua.VIEWPORTS["desktop"], reduced_motion="reduce").new_page()
        asked, errs = [], []
        pg.on("request", lambda r: asked.append(r.url.split("?")[0].rsplit("/", 1)[-1]) if "/data/" in r.url else None)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(site)
        pg.locator("#loader").wait_for(state="hidden", timeout=30000)
        assert "items.json" in asked and "items-archive.json" not in asked
        before = pg.evaluate("nxArchive()")
        assert before["done"] is False
        ua.show_tab(pg, "activity")
        pg.select_option("#fRange", "0")
        pg.wait_for_function("nxArchive().done")
        assert asked.count("items-archive.json") == 1
        assert pg.evaluate("nxArchive().items") == before["items"] + len([i for i in older if not i.get("stale")])
        pg.wait_for_timeout(300)
        n_all = int(pg.locator("#count").inner_text().split()[0])
        assert n_all > len([i for i in recent if not i.get("stale")]) - 1 and n_all >= before["items"]
        pg.select_option("#fRange", "30")
        pg.select_option("#fRange", "0")
        assert asked.count("items-archive.json") == 1                    # fetched once, then kept
        assert errs == []
        b.close()


@needs_site
def test_search_fetches_the_archive_and_finds_an_old_item(site):
    from playwright.sync_api import sync_playwright
    older = site_json("items-archive.json")
    target = next(i for i in older if len(i["title"]) > 25)
    word = max(target["title"].split(), key=len)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_context(bypass_csp=True, viewport=ua.VIEWPORTS["desktop"], reduced_motion="reduce").new_page()
        pg.goto(site)
        pg.locator("#loader").wait_for(state="hidden", timeout=30000)
        pg.keyboard.press("Control+k")
        pg.wait_for_function("nxArchive().done")
        pg.fill("#qsIn", word)
        pg.wait_for_timeout(300)
        assert target["title"][:25].lower() in pg.locator("#qs").inner_text().lower()
        b.close()


@needs_site
def test_repeat_visit_is_under_a_second_and_numbers_are_recorded(site):
    from playwright.sync_api import sync_playwright
    watch = ("new MutationObserver(function(){ var l = document.getElementById('loader');"
             " if (l && l.classList.contains('done') && !window.__done) window.__done = performance.now(); })"
             ".observe(document, {subtree:true, attributes:true, childList:true});")
    measure = ("() => { var n = performance.getEntriesByType('navigation')[0], fcp = performance.getEntriesByName('first-contentful-paint')[0];"
               " var it = performance.getEntriesByType('resource').filter(r => /items\\.json/.test(r.name))[0];"
               " return {ready_ms: Math.round(window.__done), fcp_ms: fcp ? Math.round(fcp.startTime) : null, dom_ms: Math.round(n.domContentLoadedEventEnd),"
               " items_bytes: it ? (it.encodedBodySize || it.transferSize) : 0}; }")
    runs = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for _ in range(3):
            ctx = b.new_context(bypass_csp=True, viewport=ua.VIEWPORTS["desktop"])
            ctx.add_init_script(watch)
            pg = ctx.new_page()
            pg.goto(site)
            pg.locator("#ldGo").click()                                                 # first visit: pass the intro gate
            pg.locator("#ldSkip").click()
            pg.locator("#loader").wait_for(state="hidden", timeout=30000)
            pg.goto(site)                                                               # the repeat visit
            pg.wait_for_function("window.__done > 0", timeout=30000)
            runs.append(pg.evaluate(measure))
            ctx.close()
        b.close()
    med = {k: statistics.median([r[k] for r in runs if r[k] is not None] or [0]) for k in ("ready_ms", "fcp_ms", "dom_ms", "items_bytes")}
    ua.SHOTS.mkdir(parents=True, exist_ok=True)
    (ua.SHOTS / "R11-speed.json").write_text(json.dumps({"runs": runs, "median": med}, indent=1), encoding="utf-8")
    print("R11 repeat visit:", json.dumps(med))
    assert med["ready_ms"] < 1000, runs
