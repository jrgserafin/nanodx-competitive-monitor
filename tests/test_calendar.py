"""C4: .ics feed at a random-token private path. Built only when ICS_TOKEN is set; the token never reaches the repo, the page, the data or the log."""
import datetime as dt
import re
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TOKEN = "Zk3Qn-9vT_pL2xWm8RcYb4HdUe7AfGs1"
NOW = dt.datetime(2026, 12, 11, 15, 0, tzinfo=dt.timezone.utc)


def ev(n, title, date, co="Abbott", source="Clinical trial", **x):
    return {"id": f"e{n}", "competitor": co, "source": source, "title": title, "url": f"https://example.org/e{n}", "date": date, "event": True, "snippet": "", **x}


ITEMS = [ev(1, "Primary completion due: Study A, phase 2; part 1", "2026-12-20", date_label="Dec 2026"),
         ev(2, "Neurotrauma Symposium (Denver, CO)", "2027-06-14", "Industry events", "Event", end_date="2027-06-16"),
         ev(3, "Already over", "2026-12-01"), ev(4, "Ended range", "2026-12-01", end_date="2026-12-05"), ev(5, "Still on", "2026-12-09", end_date="2026-12-12"),
         dict(ev(6, "No link", "2026-12-30"), url=""),
         {"id": "n1", "competitor": "Abbott", "source": "News", "title": "News story", "url": "https://example.org/n", "date": "2026-12-20", "snippet": ""}]


def parse(text):
    assert "\r\n" in text and "\n" not in text.replace("\r\n", "")
    unfolded = re.sub(r"\r\n[ \t]", "", text)
    events, cur = [], None
    for line in unfolded.split("\r\n"):
        if line == "BEGIN:VEVENT":
            cur = {}
        elif line == "END:VEVENT":
            events.append(cur); cur = None
        elif cur is not None and ":" in line:
            k, v = line.split(":", 1)
            cur[k.split(";")[0]] = v
    return events


def test_feed_has_valid_structure_and_only_real_dated_events():
    text, n = monitor.build_ics(ITEMS, now=NOW)
    assert text.startswith("BEGIN:VCALENDAR\r\n") and text.endswith("END:VCALENDAR\r\n") and "VERSION:2.0" in text and "PRODID:" in text
    evs = parse(text)
    assert n == 3 and [e["UID"] for e in evs] == ["e5@nanodx-competitive-monitor", "e1@nanodx-competitive-monitor", "e2@nanodx-competitive-monitor"]   # soonest first; past, ended, linkless and news left out
    by = {e["UID"].split("@")[0]: e for e in evs}
    assert by["e1"]["DTSTART"] == "20261220" and by["e1"]["DTEND"] == "20261221" and by["e1"]["URL"] == "https://example.org/e1"
    assert by["e2"]["DTSTART"] == "20270614" and by["e2"]["DTEND"] == "20270617"            # exclusive end: the last day plus one
    assert by["e5"]["DTEND"] == "20261213" and all(e["DTSTAMP"] == "20261211T150000Z" for e in evs)
    assert by["e1"]["SUMMARY"] == "Abbott: Primary completion due: Study A\\, phase 2\; part 1"      # commas and semicolons escaped
    assert "Dec 2026" in by["e1"]["DESCRIPTION"]                                                  # the registry's month label is kept


def test_long_lines_are_folded_at_75_octets_without_splitting_characters():
    long = ev(9, "Ünïcödé headline " * 12, "2027-01-05")
    text, _ = monitor.build_ics([long], now=NOW)
    assert all(len(l.encode("utf-8")) <= 75 for l in text.split("\r\n"))
    assert parse(text)[0]["SUMMARY"].startswith("Abbott: Ünïcödé headline Ünïcödé")
    assert monitor.build_ics([], now=NOW)[1] == 0


def test_no_token_no_file_and_a_weak_token_is_refused_without_echoing_it(tmp_path, capsys):
    assert monitor.write_calendar(tmp_path, ITEMS, env={}) is None and not (tmp_path / "cal").exists()
    assert monitor.write_calendar(tmp_path, ITEMS, env={"ICS_TOKEN": "short-secret"}) is None
    err = capsys.readouterr().err
    assert "not usable" in err and "short-secret" not in err and not (tmp_path / "cal").exists()
    assert monitor.write_calendar(tmp_path, ITEMS, env={"ICS_TOKEN": "has spaces and is long enough to pass the length"}) is None


def test_token_makes_one_private_file_and_never_appears_in_the_log(tmp_path, capsys):
    n = monitor.write_calendar(tmp_path, ITEMS, env={"ICS_TOKEN": TOKEN})
    out = capsys.readouterr()
    assert n == 3 and (tmp_path / "cal" / f"{TOKEN}.ics").exists() and [p.name for p in (tmp_path / "cal").iterdir()] == [f"{TOKEN}.ics"]
    assert TOKEN not in out.out and TOKEN not in out.err and "address withheld" in out.out
    assert "Disallow: /cal/" in (tmp_path / "robots.txt").read_text(encoding="utf-8")


def test_build_site_with_a_token_keeps_it_out_of_the_page_and_the_data(monkeypatch):
    monkeypatch.setenv("ICS_TOKEN", TOKEN)
    monitor.build_site()
    site = ROOT / "_site"
    try:
        assert (site / "cal" / f"{TOKEN}.ics").exists()
        for f in site.rglob("*"):
            if f.is_file() and f.suffix in (".html", ".json", ".js", ".txt", ".css"):
                assert TOKEN not in f.read_text(encoding="utf-8", errors="ignore"), f
    finally:
        monkeypatch.delenv("ICS_TOKEN")
        monitor.build_site()                                                                    # leave the shared _site without the calendar for other tests
    assert not (site / "cal").exists()


def test_repo_and_workflows_never_hold_the_token_and_the_artifact_leaves_the_calendar_out():
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.splitlines()
    assert not [f for f in tracked if f.endswith(".ics") or f.startswith(("cal/", "_site/"))]
    wf = (ROOT / ".github" / "workflows" / "monitor.yml").read_text(encoding="utf-8")
    assert "ICS_TOKEN: ${{ secrets.ICS_TOKEN }}" in wf and "!_site/cal" in wf
    assert not re.search(r"ICS_TOKEN:\s*[A-Za-z0-9_-]{24,}", wf)
    assert (ROOT / "docs" / "CALENDAR.md").exists() and "ICS_TOKEN" in (ROOT / "docs" / "CALENDAR.md").read_text(encoding="utf-8")
