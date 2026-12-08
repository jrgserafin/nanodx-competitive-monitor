"""T2: the rule filters must drop >= 90% of labeled junk and at most 1 labeled real item."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor  # noqa: E402

FIXTURE = Path(__file__).parent / "fixtures" / "labeled_items.json"
ITEMS = json.loads(FIXTURE.read_text(encoding="utf-8"))


def setup_module(_):
    monitor.load_config()


def dropped(it):
    return monitor.noise(it)


def test_fixture_size_and_labels():
    assert len(ITEMS) >= 80
    assert {i["label"] for i in ITEMS} == {"junk", "real"}
    assert sum(i["label"] == "junk" for i in ITEMS) >= 30


def test_drops_at_least_90_percent_of_junk():
    junk = [i for i in ITEMS if i["label"] == "junk"]
    missed = [i["title"] for i in junk if not dropped(i)]
    assert len(missed) <= len(junk) * 0.10, f"missed {len(missed)}/{len(junk)}: {missed}"


def test_drops_at_most_one_real_item():
    wrongly = [i["title"] for i in ITEMS if i["label"] == "real" and dropped(i)]
    assert len(wrongly) <= 1, wrongly


def test_known_junk_categories_are_covered():
    for cat in ("bare_name", "insider_holdings", "unrelated_exec", "multi_ticker"):
        rows = [i for i in ITEMS if i["category"] == cat]
        assert rows, cat
        assert all(dropped(i) for i in rows), [(i["title"]) for i in rows if not dropped(i)]


def test_daktronics_cfo_item_tagged_quanterix():
    it = {"competitor": "Quanterix", "source": "News", "publisher": "x",
          "title": "Vandana Sriram to Become Daktronics Chief Financial Officer"}
    assert dropped(it)
    ok = dict(it, title="Quanterix names new Chief Financial Officer")
    assert not dropped(ok)
