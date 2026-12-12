"""Shared browser helpers for the UI tests and for manual audits (needs playwright; axe-playwright-python for contrast).
Run by hand:  python monitor.py build-site && python tests/ui_audit.py        (writes tests/screenshots/)"""
import functools
import http.server
import json
import socketserver
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "_site"
SHOTS = ROOT / "tests" / "screenshots"
TABS = ["today", "overview", "companies", "emerging", "activity", "reports", "help"]
VIEWPORTS = {"desktop": {"width": 1440, "height": 900}, "phone": {"width": 390, "height": 844}}


def serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(SITE))
    h.log_message = lambda *a, **k: None
    socketserver.ThreadingTCPServer.request_queue_size = 128   # a single-threaded server refused some parallel requests (flaky ERR_CONNECTION_REFUSED)
    socketserver.ThreadingTCPServer.daemon_threads = True
    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/"


def open_dashboard(pw, url, viewport, reduced_motion=False, block_backdrop=False, route=None, init_script=None, enforce_csp=False):
    """Open the page, pass the intro, return (browser, page, errors)."""
    b = pw.chromium.launch()
    # D11: the page ships a Content-Security-Policy. Playwright's wait_for_function evaluates strings, which that policy forbids, so test pages bypass it
    # unless a test asks to enforce it (tests/test_security.py does, and proves the policy blocks an unlisted inline script).
    ctx = b.new_context(bypass_csp=not enforce_csp, viewport=viewport, reduced_motion="reduce" if reduced_motion else "no-preference")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    if block_backdrop:   # emulate a browser without backdrop-filter support
        pg.add_init_script("""const _s = CSS.supports.bind(CSS); CSS.supports = function(a, b){
            const t = String(a) + String(b || ''); return /backdrop-filter/.test(t) ? false : _s.apply(null, arguments); };""")
    if init_script:   # e.g. emulate a browser that refuses storage
        pg.add_init_script(init_script)
    if route:
        pg.route(*route)
    pg.goto(url)
    if not reduced_motion:   # with reduced motion the page skips the intro by itself
        pg.locator("#ldGo").click()
        pg.locator("#ldSkip").click()
    pg.locator("#loader").wait_for(state="hidden", timeout=30000)
    pg.wait_for_timeout(1800)   # count-ups and reveal animations settle
    return b, pg, errs


def show_tab(pg, tab):
    pg.locator(f'[data-tab="{tab}"]').first.click()
    pg.wait_for_timeout(1500)


def contrast_failures(pg):
    from axe_playwright_python.sync_playwright import Axe
    res = Axe().run(pg, options={"runOnly": {"type": "rule", "values": ["color-contrast"]}})
    out = []
    for v in res.response.get("violations", []):
        for n in v["nodes"]:
            out.append({"target": n["target"], "summary": n.get("failureSummary", "")[:200]})
    return out


def main():
    from playwright.sync_api import sync_playwright
    SHOTS.mkdir(parents=True, exist_ok=True)
    srv, url = serve()
    total = 0
    try:
        with sync_playwright() as pw:
            for vp_name, vp in VIEWPORTS.items():
                b, pg, errs = open_dashboard(pw, url, vp)
                for tab in TABS:
                    show_tab(pg, tab)
                    bad = contrast_failures(pg)
                    total += len(bad)
                    pg.screenshot(path=str(SHOTS / f"D1-{tab}-{vp_name}.png"))
                    print(f"{vp_name:7} {tab:10} contrast failures: {len(bad)}")
                    for x in bad[:6]:
                        print("    ", x["target"], x["summary"].replace("\n", " ")[:150])
                print(vp_name, "console/page errors:", errs)
                b.close()
            b, pg, errs = open_dashboard(pw, url, VIEWPORTS["desktop"], reduced_motion=True)
            pg.screenshot(path=str(SHOTS / "D1-today-desktop-reduced-motion.png"))
            print("reduced-motion console/page errors:", errs)
            b.close()
    finally:
        srv.shutdown()
    print("TOTAL contrast failures:", total)
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
