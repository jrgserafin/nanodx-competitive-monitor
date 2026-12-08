"""T4: the intro loader numbers equal the Overview numbers. Needs playwright and a built site; skipped otherwise.
Run: python monitor.py build-site && python -m pytest tests/test_ui_numbers.py"""
import functools
import http.server
import socketserver
import threading
from pathlib import Path

import pytest

playwright = pytest.importorskip("playwright.sync_api")
SITE = Path(__file__).resolve().parent.parent / "_site"
pytestmark = pytest.mark.skipif(not (SITE / "index.html").exists(), reason="run `python monitor.py build-site` first")


def _serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(SITE))
    h.log_message = lambda *a, **k: None
    srv = socketserver.TCPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def _read(viewport):
    srv = _serve()
    try:
        with playwright.sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page(viewport=viewport)
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/")
            pg.locator("#ldGo").click()
            pg.locator("#loader.done").wait_for(state="attached", timeout=30000)
            pg.wait_for_timeout(2500)  # let the Overview count-up finish
            t = lambda i: pg.locator(f"#{i}").inner_text().strip()
            loader = [t("lsA"), t("lsB"), t("lsC"), t("lsD")]
            overview = [t("hcSources"), t("hcTracked"), t("kSig"), t("hcEmerging")]
            b.close()
            return loader, overview, errs
    finally:
        srv.shutdown()


@pytest.mark.parametrize("vp", [{"width": 1440, "height": 900}, {"width": 390, "height": 844}])
def test_loader_numbers_equal_overview(vp):
    loader, overview, errs = _read(vp)
    assert loader == overview, f"loader {loader} vs overview {overview}"
    assert any(int(x) > 0 for x in loader)
    assert not errs, errs
