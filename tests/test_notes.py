"""B10: private per-company notes. Stored only in this browser, never sent anywhere (no network request carries them), never in the repo, and printed with the profile."""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parent.parent
pytest.importorskip("playwright")
import ui_audit as ua  # noqa: E402

pytestmark = pytest.mark.skipif(not (ua.SITE / "index.html").exists(), reason="run python monitor.py build-site first")
SECRET = "Call regional lead about the Q3 tender, price floor 41"


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


def test_notes_save_per_company_and_survive_reload(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site + "#company/abbott", ua.VIEWPORTS["desktop"])
        try:
            pg.wait_for_selector("#noteBox")
            assert pg.input_value("#noteBox") == ""
            pg.fill("#noteBox", SECRET)
            pg.wait_for_function("document.getElementById('noteState').textContent.startsWith('Saved')")
            assert pg.evaluate("JSON.parse(localStorage.getItem('ndx-notes'))['Abbott']") == SECRET
            pg.reload(); pg.wait_for_selector("#noteBox")
            assert pg.input_value("#noteBox") == SECRET
            pg.evaluate("location.hash = '#company/quanterix'")
            pg.wait_for_function("document.querySelector('#dTitle') && document.querySelector('#dTitle').textContent === 'Quanterix'")
            assert pg.input_value("#noteBox") == ""                                              # another company has its own note
            pg.fill("#noteBox", "")
            pg.evaluate("document.getElementById('noteBox').blur()")
            assert "Quanterix" not in pg.evaluate("JSON.parse(localStorage.getItem('ndx-notes') || '{}')")   # an emptied note is removed
        finally:
            b.close()


def test_typing_a_note_sends_nothing_anywhere(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site + "#company/abbott", ua.VIEWPORTS["desktop"])
        try:
            pg.wait_for_selector("#noteBox")
            sent = []
            pg.on("request", lambda r: sent.append((r.method, r.url, r.post_data or "")))
            pg.fill("#noteBox", SECRET)
            pg.evaluate("document.getElementById('noteBox').blur()")
            pg.wait_for_timeout(1500)
            assert [s for s in sent if s[0] != "GET"] == []
            assert all("tender" not in (s[1] + s[2]) and "price%20floor" not in s[1] for s in sent)
            assert all(s[1].startswith("http://127.0.0.1") for s in sent)                          # nothing left the local server
        finally:
            b.close()


def test_note_is_printed_with_the_profile_and_empty_note_is_not(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site + "#company/abbott", ua.VIEWPORTS["desktop"])
        try:
            pg.wait_for_selector("#noteBox")
            pg.emulate_media(media="print")
            assert not pg.locator("#pfNotes").is_visible()                                          # no note: no empty box on paper
            pg.emulate_media(media="screen")
            pg.fill("#noteBox", SECRET)
            pg.emulate_media(media="print")
            assert pg.locator("#pfNotes").is_visible() and pg.locator("#notePrint").is_visible() and not pg.locator("#noteBox").is_visible()
            assert SECRET in pg.locator("#notePrint").inner_text()
            assert not pg.locator("#noteHint").is_visible()
        finally:
            b.close()


def test_blocked_storage_keeps_the_note_for_the_tab(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site + "#company/abbott", ua.VIEWPORTS["desktop"],
                                        init_script="Object.defineProperty(window, 'localStorage', {get(){ throw new Error('blocked'); }});")
        try:
            pg.wait_for_selector("#noteBox")
            pg.fill("#noteBox", "tab only")
            pg.evaluate("document.getElementById('noteBox').blur()")
            assert "this tab only" in pg.locator("#noteState").inner_text()
        finally:
            b.close()


def test_notes_never_reach_the_repo_or_the_built_site():
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.splitlines()
    assert not [f for f in tracked if "notes" in Path(f).name.lower() and f.startswith(("data/", "_site/"))]
    assert "ndx-notes" not in (ROOT / "monitor.py").read_text(encoding="utf-8")                  # the collector and workflows never read them
    for wf in (ROOT / ".github" / "workflows").glob("*.yml"):
        assert "ndx-notes" not in wf.read_text(encoding="utf-8")
    page = (ROOT / "dashboard.html").read_text(encoding="utf-8")
    seg = page[page.index("B10: private notes per company"):page.index("quick search")]
    assert "fetch(" not in seg and "XMLHttpRequest" not in seg and "sendBeacon" not in seg and "GH_KEY" not in seg


@pytest.mark.parametrize("vp_name", ["desktop", "phone"])
def test_notes_card_is_axe_clean(site, vp_name):
    from playwright.sync_api import sync_playwright
    from axe_playwright_python.sync_playwright import Axe
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site + "#company/abbott", ua.VIEWPORTS[vp_name])
        try:
            pg.wait_for_selector("#noteBox")
            ua.SHOTS.mkdir(parents=True, exist_ok=True)
            pg.locator("#pfNotes").screenshot(path=str(ua.SHOTS / f"B10-notes-{vp_name}.png"))
            res = Axe().run(pg, options={"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"]}})
            bad = [(v["id"], [n["target"] for n in v["nodes"]][:3]) for v in res.response.get("violations", [])]
            assert bad == [], bad
        finally:
            b.close()
