"""A3: every collector has a parser test that replays saved responses. No test touches the network.

* Responses in tests/fixtures/responses/ are REAL ones recorded once by tests/capture_fixtures.py.
* Collectors that cannot be recorded here (they need a secret, are paused, or no tracked company currently has the
  source configured) use small FORMAT SAMPLES written below. They use placeholder names such as "Example Corp" and
  exist only to prove the parser reads the documented response shape; they are not data about any real company.
"""
import base64
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor  # noqa: E402

RESP = Path(__file__).parent / "fixtures" / "responses"
CFG = {"lookback_days": 14, "max_items_per_source": 15}


class FakeResp:
    def __init__(self, body: bytes, status=200):
        self.content, self.status_code, self.headers = body, status, {}
        self.text = body.decode("utf-8", "replace")

    def json(self):
        return json.loads(self.content)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class ReplaySession:
    """Answers GET/POST by URL (query string ignored) from a table; fails loudly for anything unexpected."""

    def __init__(self, table):
        self.table, self.calls = {}, []
        for (method, url), bodies in table.items():
            self.table[(method, url.split("?")[0])] = list(bodies)

    def _answer(self, method, url):
        self.calls.append((method, url))
        key = (method, url.split("?")[0])
        if key not in self.table:
            raise AssertionError(f"unexpected network call in a test: {method} {url}")
        bodies = self.table[key]
        status, body = bodies[0]
        if len(bodies) > 1:
            bodies.append(bodies.pop(0))      # same URL asked again (for example contracts, then grants)
        return FakeResp(body, status)

    def get(self, url, **kw):
        return self._answer("GET", url)

    def post(self, url, **kw):
        return self._answer("POST", url)


def recorded(name):
    d = json.loads((RESP / f"{name}.json").read_text(encoding="utf-8"))
    table = {}
    for c in d["calls"]:
        table.setdefault((c["method"], c["url"]), []).append((c["status"], base64.b64decode(c["body_b64"])))
    return d, table


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(monitor, "DATA", tmp_path)          # collectors that remember state write here, not to data/
    monkeypatch.setattr(monitor.time, "sleep", lambda s: None)
    monkeypatch.setattr(monitor, "_robots", {})
    monkeypatch.setattr(monitor, "_sec_tickers", None)
    monkeypatch.setattr(monitor, "_THROTTLED", {})


def check_items(items, name, source):
    assert items, f"{source}: parser returned nothing from the saved response"
    ids = [i["id"] for i in items]
    assert len(ids) == len(set(ids)), "item ids must be unique"
    for i in items:
        assert i["competitor"] == name and i["source"] == source
        assert i["title"].strip(), i
        assert i["url"] is None or str(i["url"]).startswith("http"), i
        assert i["date"] is None or re.fullmatch(r"\d{4}-\d{2}-\d{2}", i["date"]), i


# ---- real recorded responses ------------------------------------------------------------------------------------------
def replay(monkeypatch, fn_name):
    d, table = recorded(fn_name)
    monkeypatch.setattr(monitor, "session", ReplaySession(table))
    return d


def run(fn_name, monkeypatch, cfg=None):
    d = replay(monkeypatch, fn_name)
    ent = {"name": d["entity"], "kind": d["kind"]}
    out = getattr(monitor, fn_name)(d["entity"], d["arg"], cfg or dict(CFG), ent)
    return d, out


def test_google_news(monkeypatch):
    d, out = run("collect_google_news", monkeypatch)
    check_items(out, d["entity"], "News")
    assert all("publisher" in i and "query" in i for i in out)


def test_fda(monkeypatch):
    d, out = run("collect_fda", monkeypatch)
    check_items(out, d["entity"], "FDA")
    assert all(i["fda_kind"] in ("510(k)", "PMA") and i["fda_number"] for i in out)
    assert any(i["title"].startswith("FDA 510(k) K") for i in out)


def test_clinical_trials(monkeypatch):
    d, out = run("collect_trials", monkeypatch)
    check_items(out, d["entity"], "Clinical trial")
    assert all("NCT" in i["snippet"] and "clinicaltrials.gov/study/NCT" in i["url"] for i in out)


def test_pubmed(monkeypatch):
    d, out = run("collect_pubmed", monkeypatch)
    check_items(out, d["entity"], "Publication")


def test_federal_register(monkeypatch):
    d, out = run("collect_federal_register", monkeypatch)
    check_items(out, d["entity"], "Federal Register")
    assert all("federalregister.gov" in i["url"] for i in out)


def test_awards_by_recipient_and_keywords(monkeypatch):
    for fn in ("collect_award_recipient", "collect_award_keywords"):
        d, out = run(fn, monkeypatch)
        check_items(out, d["entity"], "Federal award")
        assert all("usaspending.gov" in i["url"] for i in out)


def test_nih(monkeypatch):
    d, out = run("collect_nih", monkeypatch)
    check_items(out, d["entity"], "NIH grant")


# ---- format samples (placeholder data) ------------------------------------------------------------------------------
ATOM = b"""<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Example Corp posts a sample update</title>
<link href="https://example.com/news/1"/><updated>2026-01-05T10:00:00Z</updated><summary>Sample summary text.</summary></entry>
<entry><title>Second sample entry</title><link href="https://example.com/news/2"/><updated>2026-01-04T10:00:00Z</updated></entry></feed>"""
RSS2 = b"""<?xml version="1.0"?><rss><channel><item><title>Sample RSS headline - Example Wire</title><link>https://example.com/r/1</link>
<pubDate>Mon, 05 Jan 2026 10:00:00 GMT</pubDate><source>Example Wire</source><description>Sample description.</description></item></channel></rss>"""


def test_rss_and_atom_format(monkeypatch):
    monkeypatch.setattr(monitor, "session", ReplaySession({("GET", "https://example.com/atom"): [(200, ATOM)],
                                                           ("GET", "https://example.com/rss"): [(200, RSS2)]}))
    atom = monitor.collect_rss("Example Corp", "https://example.com/atom", dict(CFG), {})
    check_items(atom, "Example Corp", "RSS")
    assert [i["url"] for i in atom] == ["https://example.com/news/1", "https://example.com/news/2"]
    assert atom[0]["date"] == "2026-01-05"
    rss = monitor.parse_feed("Example Corp", "News", RSS2, dict(CFG), query="q")
    assert rss[0]["title"] == "Sample RSS headline" and rss[0]["publisher"] == "Example Wire"   # publisher suffix removed


PAGE1 = b"""<html><body><nav><a href="/n">Navigation link that is long enough to count</a></nav>
<a href="/news/first-story">First sample story headline for the newsroom page</a></body></html>"""
PAGE2 = PAGE1.replace(b"</body>", b'<a href="/news/second-story">Second sample story headline appears later today</a></body>')


def test_watch_page_reports_only_new_links_after_a_baseline(monkeypatch):
    url = "https://www.example.com/newsroom"
    robots = (200, b"User-agent: *\nAllow: /\n")
    sess = ReplaySession({("GET", "https://www.example.com/robots.txt"): [robots], ("GET", url): [(200, PAGE1)]})
    monkeypatch.setattr(monitor, "session", sess)
    assert monitor.collect_page("Example Corp", url, dict(CFG), {}) == []          # first visit is the baseline
    sess.table[("GET", url)] = [(200, PAGE2)]
    out = monitor.collect_page("Example Corp", url, dict(CFG), {})
    check_items(out, "Example Corp", "Website")
    assert [i["url"] for i in out] == ["https://www.example.com/news/second-story"]


def test_watch_page_respects_robots_and_homepage_degrades_to_setup_hint(monkeypatch):
    url = "https://www.example.com/newsroom"
    sess = ReplaySession({("GET", "https://www.example.com/robots.txt"): [(200, b"User-agent: *\nDisallow: /\n")]})
    monkeypatch.setattr(monitor, "session", sess)
    with pytest.raises(RuntimeError, match="robots"):
        monitor.collect_page("Example Corp", url, dict(CFG), {})
    with pytest.raises(monitor.SkipSource, match="newsroom URL"):
        monitor.collect_homepage("Example Corp", url, dict(CFG), {})


def test_jobs_greenhouse_lever_ashby_formats(monkeypatch):
    gh = {"jobs": [{"id": 1, "title": "Sample Engineer", "location": {"name": "Remote"}, "first_published": "2026-01-02T00:00:00Z",
                    "absolute_url": "https://example.com/jobs/1"}]}
    lv = [{"id": "abc", "text": "Sample Scientist", "categories": {"location": "Boston"}, "createdAt": 1767312000000,
           "hostedUrl": "https://example.com/jobs/abc"}]
    ab = {"jobs": [{"id": "x1", "title": "Sample Analyst", "location": "Remote", "publishedAt": "2026-01-03T00:00:00Z",
                    "jobUrl": "https://example.com/jobs/x1"}]}
    monkeypatch.setattr(monitor, "session", ReplaySession({
        ("GET", "https://boards-api.greenhouse.io/v1/boards/example/jobs"): [(200, json.dumps(gh).encode())],
        ("GET", "https://api.lever.co/v0/postings/example"): [(200, json.dumps(lv).encode())],
        ("GET", "https://api.ashbyhq.com/posting-api/job-board/example"): [(200, json.dumps(ab).encode())]}))
    for kind, title in (("greenhouse", "Hiring: Sample Engineer (Remote)"), ("lever", "Hiring: Sample Scientist (Boston)"),
                        ("ashby", "Hiring: Sample Analyst (Remote)")):
        out = monitor.collect_jobs("Example Corp", {kind: "example"}, dict(CFG), {})
        check_items(out, "Example Corp", "Hiring")
        assert out[0]["title"] == title
        assert json.loads((monitor.DATA / "jobs.json").read_text(encoding="utf-8"))["Example Corp"]["open_roles"] == 1
    with pytest.raises(RuntimeError, match="unknown job board"):
        monitor.collect_jobs("Example Corp", {"workday": "example"}, dict(CFG), {})


def test_sec_filings_format(monkeypatch):
    today = monitor.now_utc().date().isoformat()
    tickers = {"0": {"ticker": "EXMP", "cik_str": 123456, "title": "Example Corp"}}
    subs = {"filings": {"recent": {
        "form": ["8-K", "4", "10-Q"], "filingDate": [today, today, "2001-01-01"],
        "accessionNumber": ["0000123456-26-000001", "0000123456-26-000002", "0000123456-01-000003"],
        "primaryDocument": ["a.htm", "b.xml", "c.htm"], "primaryDocDescription": ["Current report", "", ""],
        "items": ["5.02,9.01", "", ""]}}}
    monkeypatch.setenv("SEC_CONTACT", "tests@example.com")
    monkeypatch.setattr(monitor, "session", ReplaySession({
        ("GET", "https://www.sec.gov/files/company_tickers.json"): [(200, json.dumps(tickers).encode())],
        ("GET", "https://data.sec.gov/submissions/CIK0000123456.json"): [(200, json.dumps(subs).encode())]}))
    out = monitor.collect_sec("Example Corp", "EXMP", dict(CFG), {})
    check_items(out, "Example Corp", "SEC filing")
    assert len(out) == 1                                  # Form 4 is not tracked; the 2001 filing is older than 60 days
    assert out[0]["sec_form"] == "8-K" and out[0]["sec_items"] == ["5.02", "9.01"]
    assert out[0]["title"] == "SEC 8-K: officer or director change"


def test_sec_without_contact_and_patents_are_skipped_not_failed(monkeypatch):
    monkeypatch.delenv("SEC_CONTACT", raising=False)
    monkeypatch.setattr(monitor, "session", ReplaySession({}))
    with pytest.raises(monitor.SkipSource):
        monitor.collect_sec("Example Corp", "EXMP", dict(CFG), {})
    with pytest.raises(monitor.SkipSource, match="paused"):
        monitor.collect_patents("Example Corp", "Example Corp", dict(CFG), {})


def test_every_collector_in_jobs_for_is_covered_here():
    """If a new collector is added to jobs_for, this test fails until someone writes a parser test for it."""
    src = Path(__file__).read_text(encoding="utf-8")
    cfg = monitor.load_config()
    names = {fn.__name__ for e in monitor.entities(cfg) for _, fn, _ in monitor.jobs_for(e)}
    names |= {"collect_page", "collect_rss", "collect_jobs", "collect_sec", "collect_patents", "collect_homepage"}
    missing = sorted(n for n in names if n not in src)
    assert not missing, f"no parser test mentions: {missing}"
