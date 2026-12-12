"""D10: performance budget. CI fails when a repeat visit takes longer than 1.5 s to show Today's content, or when the page or JS grows more than
15 percent over the recorded baseline without a note in tests/perf_budget.json. Needs playwright; REQUIRE_PERF=1 (set in CI) turns a skip into a failure."""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import perf_budget as pb  # noqa: E402

BUDGET = pb.load_budget()
REQUIRE = bool(os.environ.get("REQUIRE_PERF"))


def test_size_budget_holds_against_the_recorded_baseline():
    assert (pb.SITE / "index.html").exists(), "run python monitor.py build-site first"
    now = pb.sizes()
    problems = [m for m in (pb.growth_verdict(k, now[k], BUDGET) for k in ("page_bytes", "js_bytes")) if m]
    assert not problems, problems


def test_growth_rule_passes_within_limit_fails_over_it_and_accepts_a_note():
    b = {"js_bytes": 1000, "max_growth": 0.15, "notes": []}
    assert pb.growth_verdict("js_bytes", 1150, b) is None
    msg = pb.growth_verdict("js_bytes", 1151, b)
    assert msg and "js_bytes is 1151" in msg and "add a note" in msg
    assert pb.growth_verdict("js_bytes", 1300, dict(b, notes=[{"metric": "js_bytes", "bytes": 1300, "reason": "board mode"}])) is None
    assert pb.growth_verdict("js_bytes", 1300, dict(b, notes=[{"metric": "js_bytes", "bytes": 1300, "reason": ""}]))          # a note needs a reason
    assert pb.growth_verdict("js_bytes", 1400, dict(b, notes=[{"metric": "js_bytes", "bytes": 1300, "reason": "x"}]))          # and must cover the new size
    assert pb.growth_verdict("js_bytes", 1400, dict(b, notes=[{"metric": "page_bytes", "bytes": 1500, "reason": "x"}]))        # and be for this metric


def test_sizes_counts_inline_scripts(tmp_path):
    f = tmp_path / "index.html"
    f.write_text("<html><script>abc</script><script src=\"a.js\"></script><script type=\"x\">de</script></html>", encoding="utf-8")
    (tmp_path / "a.js").write_text("12345", encoding="utf-8")
    assert pb.sizes(f)["js_bytes"] == 3 + 2 + 5


def test_repeat_visit_shows_todays_content_within_budget():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import ui_audit as ua
        from playwright.sync_api import sync_playwright
    except Exception:  # noqa: BLE001
        if REQUIRE:
            pytest.fail("playwright is required for the performance budget in CI")
        pytest.skip("playwright not installed")
    srv, url = ua.serve()
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            ctx = b.new_context(bypass_csp=True, viewport={"width": 1440, "height": 900})
            pg = ctx.new_page()
            pg.goto(url)                                           # first visit: plays the intro once, fills the HTTP cache and localStorage
            pg.locator("#ldGo").click()
            pg.locator("#ldSkip").click()
            pg.locator("#loader").wait_for(state="hidden", timeout=30000)
            pg.wait_for_timeout(1500)
            content, splash = [], []
            for _ in range(3):                                     # repeat visits; the best of three is compared, so one slow tick does not fail CI
                pg.goto(url)
                ready = pg.wait_for_function("() => { const e = document.getElementById('tdMatters'); return e && e.innerText.length > 40 ? performance.now() : false; }", timeout=20000)
                content.append(ready.json_value())
                pg.locator("#loader").wait_for(state="hidden", timeout=20000)
                splash.append(pg.evaluate("performance.now()"))
            b.close()
    finally:
        srv.shutdown()
    best_c, best_s = min(content), min(splash)
    print(f"repeat visit: Today content at {best_c:.0f} ms, splash gone at {best_s:.0f} ms (best of 3)")
    assert best_c <= BUDGET["repeat_visit_ms"], f"Today content took {best_c:.0f} ms on a repeat visit (budget {BUDGET['repeat_visit_ms']} ms)"
    assert best_s <= BUDGET["splash_ms"], f"the splash screen lasted {best_s:.0f} ms (budget {BUDGET['splash_ms']} ms)"
