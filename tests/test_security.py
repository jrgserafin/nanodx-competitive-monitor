"""D11: no secrets in the repo or the built site, and CSP-friendly output (a hash-based policy the page really runs under)."""
import html
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor  # noqa: E402
import secretscan as ss  # noqa: E402

ROOT = ss.ROOT
SITE = ROOT / "_site"
pytestmark = pytest.mark.skipif(not (SITE / "index.html").exists(), reason="run python monitor.py build-site first")


def test_no_secrets_in_tracked_files_or_the_built_site():
    hits = ss.scan(ss.tracked(), ROOT) + ss.scan([p for p in SITE.rglob("*") if p.is_file()], ROOT)
    assert hits == [], hits


def test_the_scanner_catches_each_kind_of_secret(tmp_path):
    fakes = {
        "gh": "ghp_" + "a1B2" * 9, "ant": "sk-ant-" + "x9Y8" * 10, "aws": "AKIA" + "ABCDEFGHIJKLMNOP", "slack": "xoxb-" + "1234567890-abcdefghij",
        "hook": "https://hooks.slack.com/services/T" + "01234ABCD/B" + "01234ABCD/" + "a1b2c3d4e5f6g7h8i9j0k1l2",
        "pem": "-----BEGIN " + "PRIVATE KEY-----", "assign": 'api_key = "' + "q" * 24 + '"', "google": "AIza" + "Sy" + "A" * 33,
    }
    for k, v in fakes.items():
        f = tmp_path / f"{k}.txt"
        f.write_text(f"x {v} y", encoding="utf-8")
        assert ss.scan([f], tmp_path), f"{k} was not detected"
    ok = tmp_path / "ok.txt"
    ok.write_text("GMAIL_APP_PASSWORD: ${{ secrets.GMAIL_APP_PASSWORD }}\nTOKEN = os.environ.get('X')\napi_key = 'short'", encoding="utf-8")
    assert ss.scan([ok], tmp_path) == []


def test_no_env_or_key_files_are_tracked_and_workflows_only_use_secrets_by_reference():
    names = [p.relative_to(ROOT).as_posix() for p in ss.tracked()]
    assert not [n for n in names if re.search(r"(^|/)\.env(\.|$)|\.pem$|\.p12$|id_rsa|credentials\.json", n)], names
    for wf in (ROOT / ".github" / "workflows").glob("*.yml"):
        for line in wf.read_text(encoding="utf-8").splitlines():
            m = re.match(r"\s*([A-Z][A-Z0-9_]*(?:TOKEN|KEY|PASSWORD|SECRET|URL|ID))\s*:\s*(\S.*)$", line)
            if m and not m.group(2).startswith(("${{", '"', "'")) and "secrets" in m.group(1).lower():
                pytest.fail(f"{wf.name}: {m.group(1)} has a literal value")


def page():
    return (SITE / "index.html").read_text(encoding="utf-8")


def test_policy_lists_every_inline_script_by_hash_and_never_allows_inline_or_eval_for_scripts():
    p = page()
    meta = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)"', p)
    assert meta, "no CSP meta tag"
    csp = html.unescape(meta.group(1))
    script_src = next(d for d in csp.split(";") if d.strip().startswith("script-src"))
    assert "'unsafe-inline'" not in script_src and "'unsafe-eval'" not in script_src
    scripts = re.findall(r"<script(?![^>]*\ssrc=)[^>]*>(.*?)</script>", p, re.S | re.I)
    assert scripts and all(h in script_src for h in monitor.inline_script_hashes(p))
    assert len(monitor.inline_script_hashes(p)) == len({s for s in scripts})
    for d in ("object-src 'none'", "base-uri 'none'", "form-action 'none'", "default-src 'self'"):
        assert d in csp, d
    assert not re.search(r"https?://(?!fonts\.(googleapis|gstatic)\.com|api\.github\.com)[a-z0-9.-]+", csp)     # no other origin is allowed


def test_no_inline_event_handlers_or_javascript_urls_in_the_page():
    p = re.sub(r"<script.*?</script>", "", page(), flags=re.S | re.I)             # markup only; script text may build elements
    assert not re.search(r"""\son[a-z]+\s*=\s*["']""", p), re.findall(r"""\son[a-z]+\s*=\s*["']""", p)
    assert "javascript:" not in p.lower()


def test_headers_file_matches_the_meta_policy_and_adds_the_header_only_protections():
    h = (SITE / "_headers").read_text(encoding="utf-8")
    meta = html.unescape(re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)"', page()).group(1))
    assert f"Content-Security-Policy: {meta}; frame-ancestors 'none'" in h
    for k in ("X-Content-Type-Options: nosniff", "Referrer-Policy:", "Permissions-Policy:", "X-Frame-Options: DENY"):
        assert k in h


def test_site_runs_under_the_policy_with_no_violations_and_blocks_an_unlisted_script():
    pytest.importorskip("playwright")
    import ui_audit as ua
    from playwright.sync_api import sync_playwright
    srv, url = ua.serve()
    try:
        with sync_playwright() as pw:
            b, pg, errs = ua.open_dashboard(pw, url, ua.VIEWPORTS["desktop"], enforce_csp=True)
            try:
                for tab in ("overview", "companies", "emerging", "activity", "reports", "help", "today"):
                    ua.show_tab(pg, tab)
                pg.goto(url + "#trials")
                pg.wait_for_timeout(800)
                bad = [e for e in errs if "Content Security Policy" in e or "Refused to" in e]
                assert bad == [], bad
                assert [e for e in errs if "404" not in e] == [], errs
                blocked = []
                pg.on("console", lambda m: blocked.append(m.text) if "Content Security Policy" in m.text else None)
                pg.evaluate("() => { const s = document.createElement('script'); s.textContent = 'window.__injected = 1'; document.head.appendChild(s); }")
                pg.wait_for_timeout(300)
                assert pg.evaluate("window.__injected === undefined") and blocked, blocked   # an inline script that is not in the hash list does not run
            finally:
                b.close()
    finally:
        srv.shutdown()


def test_security_doc_records_the_audit_and_the_audit_job_exists():
    doc = (ROOT / "docs" / "SECURITY.md").read_text(encoding="utf-8")
    assert "No known vulnerabilities found" in doc and "pip-audit" in doc and "Content-Security-Policy" in doc
    wf = (ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
    assert "pip-audit -r requirements.txt" in wf
