"""Count duplicate titles among the last-30-days items in a built site: python tests/count_duplicate_titles.py [_site]"""
import datetime as dt
import json
import re
import sys
from collections import Counter
from pathlib import Path

site = Path(sys.argv[1] if len(sys.argv) > 1 else "_site")
items = json.loads((site / "data" / "items.json").read_text(encoding="utf-8"))
cut = (dt.date.today() - dt.timedelta(days=30)).isoformat()
recent = [i for i in items if (i.get("date") or "") >= cut]
keys = Counter(re.sub(r"[^a-z0-9]+", " ", (i.get("title") or "").lower()).strip() for i in recent)
dups = {k: n for k, n in keys.items() if n > 1 and len(k) >= 12}
print(f"{len(recent)} items in the last 30 days; duplicate titles: {len(dups)}")
for k, n in dups.items():
    print(f"  x{n} {k[:80]}")
sys.exit(1 if dups else 0)
