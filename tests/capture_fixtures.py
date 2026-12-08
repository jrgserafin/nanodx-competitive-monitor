"""One-off helper: record REAL responses for one entity per collector into tests/fixtures/responses/.
Run it by hand when a source changes its format (it uses the live network, so the test suite never does):
    python tests/capture_fixtures.py
It writes into a temporary data folder, never into data/. Collectors that need a secret (SEC), are paused
(patents) or are blocked by the site (some homepages) are skipped here and covered by format samples in the tests."""
import base64
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor  # noqa: E402

OUT = Path(__file__).parent / "fixtures" / "responses"
MAX_ITEMS = 4      # keep fixtures small: the parsers are the thing under test, not the volume
REC = []


def trim(url, body):
    """Cut very large JSON lists (ClinicalTrials.gov) down to a few records."""
    if "api.fda.gov" in url:
        d = json.loads(body)
        d["results"] = d.get("results", [])[:5]
        return json.dumps(d).encode()
    if "clinicaltrials.gov/api" in url:
        d = json.loads(body)
        d["studies"] = d.get("studies", [])[:3]
        d.pop("nextPageToken", None)
        return json.dumps(d).encode()
    return body


def wrap(session):
    g, p = session.get, session.post

    def rec_get(url, **kw):
        r = g(url, **kw)
        REC.append({"method": "GET", "url": url, "status": r.status_code,
                    "body_b64": base64.b64encode(trim(url, r.content)).decode()})
        return r

    def rec_post(url, **kw):
        r = p(url, **kw)
        REC.append({"method": "POST", "url": url, "status": r.status_code, "payload": kw.get("json"),
                    "body_b64": base64.b64encode(trim(url, r.content)).decode()})
        return r

    session.get, session.post = rec_get, rec_post


def main():
    cfg = monitor.load_config()
    cfg["settings"]["max_items_per_source"] = MAX_ITEMS
    monitor.DATA = Path(tempfile.mkdtemp(prefix="nxcap-"))
    OUT.mkdir(parents=True, exist_ok=True)
    wrap(monitor.session)
    done = set()
    for ent in monitor.entities(cfg):
        for label, fn, arg in monitor.jobs_for(ent):
            if fn.__name__ in done:
                continue
            REC.clear()
            try:
                got = fn(ent["name"], arg, cfg["settings"], ent)
            except Exception as ex:  # noqa: BLE001
                print(f"  skip {fn.__name__} / {ent['name']}: {str(ex)[:100]}")
                continue
            if not got:
                print(f"  empty {fn.__name__} / {ent['name']}, trying the next entity")
                continue
            done.add(fn.__name__)
            (OUT / f"{fn.__name__}.json").write_text(json.dumps(
                {"entity": ent["name"], "arg": arg, "kind": ent["kind"], "calls": REC}, indent=1), encoding="utf-8")
            print(f"recorded {fn.__name__} / {ent['name']}: {len(got)} items, {len(REC)} calls")
    print("recorded:", sorted(done))


if __name__ == "__main__":
    main()
