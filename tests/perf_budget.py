"""D10: the performance budget as plain functions, shared by the test and by anyone who wants the numbers (python tests/perf_budget.py)."""
import json
import re
from pathlib import Path

BUDGET_FILE = Path(__file__).resolve().parent / "perf_budget.json"
SITE = Path(__file__).resolve().parent.parent / "_site"


def sizes(index=None):
    """index.html bytes and the bytes of all its inline and local scripts (the JS bundle)."""
    index = Path(index or SITE / "index.html")
    html = index.read_text(encoding="utf-8")
    js = sum(len(m.group(2).encode("utf-8")) for m in re.finditer(r"<script(\s[^>]*)?>(.*?)</script>", html, re.S | re.I))
    for m in re.finditer(r'<script[^>]*\ssrc="([^"#?]+)"', html, re.I):
        f = index.parent / m.group(1)
        if f.exists():
            js += f.stat().st_size
    return {"page_bytes": index.stat().st_size, "js_bytes": js}


def growth_verdict(metric, current, budget):
    """None when within budget; otherwise the message. Growth over max_growth is accepted only with a note recording the new size and why."""
    base = budget[metric]
    limit = base * (1 + budget["max_growth"])
    if current <= limit:
        return None
    for n in budget.get("notes", []):
        if n.get("metric") == metric and n.get("bytes", 0) >= current and n.get("reason", "").strip():
            return None
    return (f"{metric} is {current} bytes, {current / base - 1:.0%} over the recorded {base} (limit +{budget['max_growth']:.0%}). If the growth is intended, add a note "
            f"to tests/perf_budget.json: {{\"metric\": \"{metric}\", \"bytes\": {current}, \"date\": \"...\", \"reason\": \"...\"}} and raise the baseline.")


def load_budget():
    return json.loads(BUDGET_FILE.read_text(encoding="utf-8"))


if __name__ == "__main__":
    print(json.dumps(sizes(), indent=1))
