"""A2: the dashboard shows a 'data is stale' banner when status.last_run_utc is over 30 h old on a weekday.
Needs playwright and a built site; skipped otherwise. Writes evidence screenshots to tests/screenshots/."""
import datetime as dt
import functools
import http.server
import json
import socketserver
import threading
from pathlib import Path

import pytest

playwright = pytest.importorskip("playwright.sync_api")
ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "_site"
pytestmark = pytest.mark.skipif(not (SITE / "index.html").exists(), reason="run `python monitor.py build-site` first")

# Wednesday 2026-12-09 10:00 New York time (15:00 UTC)
WED = dt.datetime(2026, 12, 9, 15, 0, tzinfo=dt.timezone.utc)
SAT = dt.datetime(2026, 12, 12, 15, 0, tzinfo=dt.timezone.utc)
MON_EARLY = dt.datetime(2026, 12, 7, 10, 0, tzinfo=dt.timezone.utc)   # 05:00 New York, before the morning run


def _serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(SITE))
    h.log_message = lambda *a, **k: None
    socketserver.ThreadingTCPServer.request_queue_size = 128   # threaded: a single-threaded server refused parallel requests
    socketserver.ThreadingTCPServer.daemon_threads = True
    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def _banner(now, last_run, shot=None):
    srv = _serve()
    try:
        with playwright.sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page(viewport={"width": 1440, "height": 900})
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.clock.install(time=now)
            status = {"email_enabled": False, "ai_enabled": False, "patents_enabled": False, "sec_contact_set": False,
                      "last_run_utc": last_run.strftime("%Y-%m-%dT%H:%M:%SZ"), "last_run_mode": "digest"}
            pg.route("**/data/status.json", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(status)))
            pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/")
            pg.locator("#ldGo").click()
            pg.clock.resume()
            pg.locator("#ldSkip").click()
            pg.locator("#loader").wait_for(state="hidden", timeout=20000)   # the intro is gone: the dashboard is showing
            pg.wait_for_timeout(500)
            visible = pg.locator("#staleBanner").is_visible()
            text = pg.locator("#staleTxt").inner_text() if visible else ""
            if shot:
                pg.screenshot(path=str(ROOT / "tests" / "screenshots" / shot))
            b.close()
            return visible, text, errs
    finally:
        srv.shutdown()


def test_banner_shows_when_over_30h_old_on_a_weekday():
    (ROOT / "tests" / "screenshots").mkdir(parents=True, exist_ok=True)
    visible, text, errs = _banner(WED, WED - dt.timedelta(hours=53), "A2-stale-banner-desktop.png")
    assert visible and "stale" in text.lower() and "53" in text
    assert not errs


def test_banner_hidden_when_fresh_on_weekends_and_early_monday():
    assert not _banner(WED, WED - dt.timedelta(hours=5))[0]
    assert not _banner(WED, WED - dt.timedelta(hours=29))[0]
    assert not _banner(SAT, SAT - dt.timedelta(hours=60))[0]
    assert not _banner(MON_EARLY, MON_EARLY - dt.timedelta(hours=63))[0]
