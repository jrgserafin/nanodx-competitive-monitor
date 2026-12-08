"""T3: one article matching several topics shows once, with every tag."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor  # noqa: E402


def mk(i, competitor, title, **kw):
    return {"id": f"id{i}", "competitor": competitor, "source": "News", "title": title, "url": f"https://x/{i}",
            "date": "2026-12-01", "first_seen": f"2026-12-02T0{i}:00:00+00:00", "signal": [], **kw}


def setup_module(_):
    monitor.load_config()


def test_cross_topic_duplicates_merge_with_all_tags():
    t = "Brain Injury Biomarkers at 72 Hours Match Neurological Exams"
    out = monitor.dedupe_items([mk(1, "TBI diagnostics market", t), mk(2, "TBI biomarker evidence", t.upper() + "."),
                                mk(3, "Quanterix", "Quanterix reports third quarter results")])
    assert len(out) == 2
    m = next(i for i in out if i["title"].lower().startswith("brain injury"))
    assert m["tags"] == ["TBI diagnostics market", "TBI biomarker evidence"]
    assert m["ids"] == ["id2"]


def test_company_beats_topic_as_primary_and_signals_union():
    t = "Abbott launches new rapid brain injury test"
    out = monitor.dedupe_items([mk(1, "TBI diagnostics market", t, signal=["launch"]), mk(2, "Abbott", t, signal=["FDA"])])
    assert len(out) == 1 and out[0]["competitor"] == "Abbott"
    assert out[0]["tags"] == ["Abbott", "TBI diagnostics market"] and set(out[0]["signal"]) == {"launch", "FDA"}


def test_distinct_titles_and_short_titles_stay_separate_and_idempotent():
    items = [mk(1, "Quanterix", "Quanterix names a new chief"), mk(2, "Quanterix", "Quanterix names a new director"),
             mk(3, "Quanterix", "Hi"), mk(4, "Abbott", "Hi")]
    once = monitor.dedupe_items(items)
    assert len(once) == 4
    t = "Same long headline about brain injury"
    merged = monitor.dedupe_items([mk(1, "TBI biomarker evidence", t), mk(2, "TBI diagnostics market", t)])
    assert monitor.dedupe_items(merged) == merged
