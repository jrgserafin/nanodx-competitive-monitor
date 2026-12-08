"""R4: the same news from several outlets becomes one story with N sources.
The headlines below are real ones from the collected data, labeled by hand. 'same' pairs must merge, 'different' pairs
must never merge (a wrong merge hides news). Pairs marked (same day) were moved onto one day to test the wording rules
without the date window helping."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor  # noqa: E402


def it(comp, title, pub, date, source="News"):
    return {"id": f"{comp}{title}{pub}{date}", "competitor": comp, "source": source, "title": title, "publisher": pub,
            "url": f"https://example.org/{abs(hash((title, pub)))}", "date": date, "signal": []}


Q, QO = "Quanterix", "QuidelOrtho"
SAME = [
    ("TruPath", it(Q, "Quanterix partners with TruPath Labs to expand Alzheimer's blood test", "StreetInsider", "2026-12-08"),
     it(Q, "Quanterix partners with TruPath Labs to expand Alzheimer’s blood test By Investing.com", "Investing.com Australia", "2026-12-08")),
    ("CEO change", it(Q, "Quanterix CEO Everett Cunningham Resigns, Gute Named Interim", "kalkine.com", "2026-11-18"),
     it(Q, "Quanterix CEO Everett Cunningham resigns; James Gute named interim CEO", "TradingView", "2026-11-18")),
    ("CEO change, Investing.com", it(Q, "Quanterix CEO Everett Cunningham steps down, Jim Gute named interim By Investing.com", "Investing.com South Africa", "2026-11-18"),
     it(Q, "Quanterix CEO Everett Cunningham steps down, Jim Gute named interim", "Investing.com", "2026-11-18")),
    ("Q3 call transcript", it(Q, "Quanterix Corp (QTRX) Q3 2026 Earnings Call Transcript", "The Motley Fool", "2026-11-09"),
     it(Q, "Quanterix Q3 2026 Earnings Call Transcript", "Benzinga", "2026-11-09")),
    ("Q3 results release", it(Q, "Quanterix Corporation Reports Earnings Results for the Third Quarter and Nine Months Ended September 30, 2026", "marketscreener.com", "2026-11-09"),
     it(Q, "Quanterix Corporation reports results for the quarter ended September 30 - Earnings Summary", "TradingView", "2026-11-09")),
    ("QDEL Q3 transcript", it(QO, "Q3 2026 QuidelOrtho Corp Earnings Call Transcript", "GuruFocus", "2026-11-03"),
     it(QO, "QuidelOrtho Q3 2026 Earnings Call Transcript", "Benzinga", "2026-11-03")),
    ("IR appointment", it(QO, "QuidelOrtho Appoints Sanjeev Sharma as Vice President of Investor Relations", "PR Newswire", "2026-10-07"),
     it(QO, "QuidelOrtho appoints Sanjeev Sharma as VP of investor relations By Investing.com", "Investing.com", "2026-10-07")),
    ("topic story, 4 days apart", it("TBI diagnostics market", "Blood test could help identify brain injuries missed by CT scans", "NR Times", "2026-10-27"),
     it("TBI diagnostics market", "Blood Test Could Identify Brain Injuries Missed by CT Scans", "Inside Precision Medicine", "2026-10-23")),
]
DIFFERENT = [
    ("a different partner, 22 days apart", it(Q, "Quanterix partners with TruPath Labs to expand Alzheimer's blood test", "StreetInsider", "2026-12-08"),
     it(Q, "Quanterix partners with Sherman Abrams to expand Alzheimer's blood test", "StreetInsider", "2026-11-16")),
    ("a different partner (same day)", it(Q, "Quanterix partners with TruPath Labs to expand Alzheimer's blood test", "StreetInsider", "2026-12-08"),
     it(Q, "Quanterix partners with Sherman Abrams to expand Alzheimer's blood test", "StreetInsider", "2026-12-08")),
    ("8-K and 10-Q filings", it(Q, "QTRX: Quanterix Corporation filed SEC Form 8-K: Results of...", "Quantisnow", "2026-11-09"),
     it(Q, "QTRX: SEC Form 10-Q filed by Quanterix Corporation", "Quantisnow", "2026-11-09")),
    ("transcript and live blog", it(Q, "Quanterix Q3 2026 Earnings Call Transcript", "Benzinga", "2026-11-09"),
     it(Q, "Quanterix Q3 2026 Earnings Call Is Live", "TradingView", "2026-11-09")),
    ("transcript and summary", it(Q, "Transcript : Quanterix Corporation, Q3 2026 Earnings Call, Nov 09, 2026", "marketscreener.com", "2026-11-09"),
     it(Q, "Quanterix Corporation Q3 2026 Earnings Call Summary", "Yahoo Finance", "2026-11-09")),
    ("Q3 and Q2 transcripts (same day)", it(QO, "QuidelOrtho Q3 2026 Earnings Call Transcript", "Benzinga", "2026-11-03"),
     it(QO, "QuidelOrtho Reports Q2 2026 Results: Full Earnings Call Transcript", "Benzinga", "2026-11-03")),
    ("results and the notice of the date (same day)", it(QO, "QuidelOrtho Reports Third Quarter 2026 Financial Results", "TradingView", "2026-11-03"),
     it(QO, "QuidelOrtho to Report Third Quarter 2026 Financial Results on November 3, 2026", "Yahoo Finance", "2026-11-03")),
    ("Hold and Add (same day)", it(QO, "Reasons to Hold QuidelOrtho Stock in Your Portfolio for Now", "TradingView", "2026-11-23"),
     it(QO, "Reasons to Add QuidelOrtho Stock to Your Portfolio for Now", "Zacks Investment Research", "2026-11-23")),
    ("two different share moves (same day)", it(QO, "QuidelOrtho (QDEL) Shares Surge 11.52% Amid Volatile Trading on October 20, 2026", "GuruFocus", "2026-10-20"),
     it(QO, "QuidelOrtho (QDEL) Shares Surge 12.7% on October 5, 2026, Amid E", "GuruFocus", "2026-10-20")),
    ("results call versus expectations, 3 days apart", it(QO, "What QuidelOrtho (QDEL) Said on Its Q3 Earnings Call", "Yahoo Finance", "2026-11-04"),
     it(QO, "What to expect from QuidelOrtho’s (QDEL) Q3 earnings", "StockStory", "2026-11-01")),
    ("two analyst targets (same day)", it(Q, "TD Cowen maintains Quanterix at Hold, raises price target to $4 from $3.50", "TradingView", "2026-11-10"),
     it(Q, "TD Cowen Maintains Quanterix(QTRX.US) With Hold Rating, Raises Target Price to $3.5", "Moomoo", "2026-11-10")),
    ("conference notice and transcript", it(Q, "Quanterix To Participate in the Piper Sandler 38th Annual Healthcare Conference", "StreetInsider", "2026-11-30"),
     it(Q, "Quanterix Corp Piper Sandler Healthcare Conference Transcript", "GuruFocus", "2026-12-03")),
    ("same words, different company", it(Q, "Chief executive named interim after resignation announced today", "A", "2026-11-18"),
     it(QO, "Chief executive named interim after resignation announced today", "B", "2026-11-18")),
]


@pytest.mark.parametrize("name,a,b", SAME, ids=[x[0] for x in SAME])
def test_same_story_merges(name, a, b):
    assert monitor.same_story(a, b) and monitor.same_story(b, a)


@pytest.mark.parametrize("name,a,b", DIFFERENT, ids=[x[0] for x in DIFFERENT])
def test_different_stories_never_merge(name, a, b):
    assert not monitor.same_story(a, b) and not monitor.same_story(b, a)


def test_group_stories_counts_distinct_outlets_and_keeps_every_link():
    items = [SAME[1][1], SAME[1][2], DIFFERENT[0][1], DIFFERENT[0][2]]
    out = monitor.group_stories(items)
    assert len(out) == 3                                     # the CEO story merged; the two partner stories stay apart
    ceo = next(i for i in out if "Cunningham" in i["title"])
    assert ceo["sources"] == 2 and [a["publisher"] for a in ceo["also"]] == ["TradingView"]
    assert ceo["also"][0]["url"].startswith("https://") and ceo["also"][0]["title"]
    assert all("also" not in i for i in out if "Cunningham" not in i["title"])


def test_investing_dot_com_editions_count_as_one_outlet():
    a, b = SAME[0][1], SAME[0][2]
    c = it(Q, "Quanterix partners with TruPath Labs to expand Alzheimer's blood test By Investing.com", "Investing.com Canada", "2026-12-08")
    (head,) = monitor.group_stories([a, b, c])
    assert head["sources"] == 2 and len(head["also"]) == 2   # StreetInsider plus the Investing.com editions
    assert monitor.outlet_key("https://www.dars.gov.et/") == monitor.outlet_key("www.dars.gov.et")


def test_non_news_sources_are_never_merged():
    a = it(Q, "Primary completion due: Example study of a blood test", "", "2026-12-08", source="Clinical trial")
    assert len(monitor.group_stories([a, dict(a, id="x")])) == 2
