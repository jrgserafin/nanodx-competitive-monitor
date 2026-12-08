"""R2: Today 'Upcoming' lists real dated events with their source links. Needs playwright; run build-site first."""
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("playwright")
import ui_audit as ua  # noqa: E402

pytestmark = pytest.mark.skipif(not (ua.SITE / "index.html").exists(), reason="run python monitor.py build-site first")


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


def feed(items):
    def handler(route):
        if route.request.url.split("?")[0].endswith("/data/items.json"):
            route.fulfill(status=200, content_type="application/json", body=json.dumps(items))
        else:
            route.fulfill(status=404, body="")
    return ("**/data/**", handler)


def test_today_upcoming_lists_trial_and_federal_register_dates_with_links(site):
    from playwright.sync_api import sync_playwright
    today = dt.date.today()
    soon, later = today + dt.timedelta(days=9), today + dt.timedelta(days=20)
    month_end = (today.replace(day=1) + dt.timedelta(days=62)).replace(day=1) - dt.timedelta(days=1)   # last day of next month
    mk = lambda n, comp, src, title, url, date, **extra: {"id": f"e{n}", "competitor": comp, "source": src, "title": title, "url": url,
        "date": date.isoformat(), "first_seen": dt.datetime.combine(today, dt.time(8)).isoformat() + "+00:00", "snippet": "", "signal": [], **extra}
    items = [mk(1, "Example Corp", "Clinical trial", "Primary completion due: Example study", "https://clinicaltrials.gov/study/NCT00000001", soon, event=True),
             mk(2, "Example Corp", "Federal Register", f"Comments due {later}: Example notice", "https://www.federalregister.gov/d/2026-00001", later, event=True),
             mk(3, "Example Corp", "Clinical trial", "Study completion due: Month-only study", "https://clinicaltrials.gov/study/NCT00000002", dt.date.today() + dt.timedelta(days=25),
                event=True, date_label="Jan 2099")]
    with sync_playwright() as pw:
        b, pg, errs = ua.open_dashboard(pw, site, ua.VIEWPORTS["desktop"], route=feed(items))
        try:
            body = pg.locator("#tdEventsBody")
            assert body.locator("li").count() == 3
            hrefs = body.locator("a").evaluate_all("els => els.map(a => a.href)")
            assert hrefs == ["https://clinicaltrials.gov/study/NCT00000001", "https://www.federalregister.gov/d/2026-00001",
                             "https://clinicaltrials.gov/study/NCT00000002"]            # sorted by date, each with its source link
            assert "Jan 2099" in body.inner_text()                                       # a month-only date shows its month, not a made-up day
            assert [e for e in errs if "404" not in e] == []
        finally:
            b.close()
