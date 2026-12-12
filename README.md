# NanoDx Competitive Monitor

Automated competitive intelligence for NanoDx, run by GitHub Actions:

- **Sources:** Google News, competitor web pages (new headlines/links), RSS, FDA 510(k)/PMA, ClinicalTrials.gov, PubMed, **SEC EDGAR filings**, **US patents** (PatentsView), **job boards** (Greenhouse/Lever/Ashby), the **Federal Register** (CMS/FDA rules), **federal awards** (USAspending.gov: DoD/VA/HHS contracts, SBIR/STTR, grants) and **NIH RePORTER** grants.
- **Daily digest** (weekdays ~7am ET) of everything new since the last digest, with an optional **AI analyst brief**.
- **Instant alerts** (three extra sweeps each weekday) for FDA decisions, material SEC 8-Ks, launches, deals, recalls, reimbursement news. With the AI key set, only items rated **high threat** are emailed, at most once per item; everything else waits for the digest.
- **Weekly review** every Monday, folded into the Monday digest email: activity vs. prior week, top moves, recommended actions, refreshed **battlecards**, and a print-friendly **one-pager** (`data/weekly/<date>.html`, linked from Reports) with the top 5 moves, threat change per direct competitor and upcoming catalysts.
- **Emerging competitors:** every run scans the wider point-of-care space (new FDA 510(k) clearances in lab-diagnostic and neurology panels, company-sponsored TBI/concussion diagnostic trials, and a news radar) for companies that are *not* on the watchlist yet, and scores them.
- **Research topics** from the TBI Master Research Workbook: biomarker evidence, point-of-care & capillary sampling, epidemiology & ED burden, CT avoidance & economics, clinical guidelines, CPT 0570U reimbursement, military, EMS and international tests — each tagged with its workstream (Companies → *Topics & research*). The Help tab lists the workbook's source directory and which sources are monitored automatically.
- **Noise control:** the same story from several outlets is grouped into one item ("+2 sources"); paid market-research releases and law-firm "investor alert" spam are dropped; market topics only keep items that are actually about brain injury.
- **Trackers** (reached from the Companies page): **Compare two companies** side by side (`#compare/<a>/<b>`), **Trial tracker**, **FDA tracker** with timeline, **Hiring signals**, **Publications** (GFAP, UCH-L1, S100B evidence) and **Event calendar**. Profiles show **what changed in the last 7 days**.
- **Alert rules:** the "high threat" definition in `DESIGN.md` plus optional `alert_rules:` in `competitors.yaml`; each alert says why it fired (Help tab, Alert rules).
- **Your own view, kept in your browser only:** My watchlist on Today, saved views on Activity, private notes on each profile. Nothing is uploaded.
- **Leadership output:** **Board mode** (key `B`, Save as PDF, five landscape pages), the weekly **one-pager** with company emblems, momentum arrows and sparklines (one printed Letter page), and every tab prints as a clean light page.
- **Email digest** opens with the top 3 moves, says plainly when the night was quiet, and shows a momentum arrow per company.
- **Feeds and calendar:** `feed.xml` / `feed.json` of high-signal items (`docs/FEEDS.md`), an optional private `.ics` calendar (`docs/CALENDAR.md`), an optional Slack webhook for instant alerts.
- **Safety net:** a weekly snapshot of the data folder (`docs/RESTORE.md`), a performance budget and security checks in CI (`docs/SECURITY.md`).
- **Dashboard** on GitHub Pages (or private on Cloudflare, see `docs/ACCESS.md`), dark liquid-glass design: **Today** check-in (what matters, new since your last visit, next 30 days), Overview with landscape map and charts, Companies with generated emblems, profiles and FDA record, Emerging competitors, a searchable Activity feed with CSV export, Reports and source health. Keyboard: `/` search, `←`/`→` switch sections, `P` presentation mode (`Esc` leaves), `Esc` closes a profile. The intro plays on the first visit only; the footer has a replay link.

## Use it

| I want to… | Do this |
|---|---|
| See / search activity | Open the dashboard (GitHub Pages URL in the repo's About box) |
| Look something up now | Dashboard → **Run a lookup**. It runs in the background with a live progress panel and refreshes the page in place when the new data is published (usually 3–8 min). The first time, paste a fine-grained GitHub token (this repo only, *Actions: Read and write*); it is stored only in that browser. Alternative: **Actions → Competitive monitor → Run workflow** (pick a mode, optionally a competitor, tick *send email*) |
| Update a battlecard's notes | Edit the competitor's `profile` block in `competitors.yaml` |
| Describe NanoDx for the AI | Edit `company_context` in `competitors.yaml` |
| Add or change a competitor | Edit `competitors.yaml` on GitHub and commit; the next run uses it |
| Promote an emerging company | Dashboard → Emerging competitors → **Add to watchlist** (copies the YAML), paste under `competitors:` |
| Stop a company appearing as "emerging" | Add its name to `emerging: ignore:` (or as an `aliases:` entry on the matching competitor) |
| Hide a kind of junk headline | Add a regular expression to `settings: exclude_title_patterns:` |
| Change who gets the email | Update the `DIGEST_RECIPIENTS` or `ALERT_RECIPIENTS` secret (see `docs/OPERATIONS.md`) |
| Change or remove the intro music | Replace `assets/intro.mp3` (keep it under 600 KB), or delete it. Visitors can switch it off with the speaker button; the choice is remembered |
| Change the schedule | Edit the `cron` lines in `.github/workflows/monitor.yml` (times are UTC), or use the exact-time scheduler in `docs/SCHEDULER.md` |
| Add a competitor, rotate a token, handle a health issue | `docs/OPERATIONS.md` |
| Start the day | `docs/morning-checklist.html` (one printed page) |
| Add a conference or dated event to the calendar | `events:` list in `competitors.yaml` (documented in the file) |
| Change what counts as an instant alert | `alert_rules:` in `competitors.yaml` (documented in the file) |
| Restore data from a backup | `docs/RESTORE.md` |
| Subscribe to the feed, calendar or Slack | `docs/FEEDS.md`, `docs/CALENDAR.md` |

## One-time setup: email secrets

In **Settings → Secrets and variables → Actions → New repository secret**, add:

| Secret | Value |
|---|---|
| `GMAIL_USER` | The Gmail address that sends the digest |
| `GMAIL_APP_PASSWORD` | A 16-character Gmail **app password** (Google Account → Security → 2-Step Verification → App passwords). Not the normal password. |
| `DIGEST_RECIPIENTS` | Comma-separated list of recipient emails (sent as Bcc) |
| `ALERT_RECIPIENTS` | Optional: who gets instant alerts (defaults to `DIGEST_RECIPIENTS`) |
| `ANTHROPIC_API_KEY` | Optional: turns on AI analyst briefs and battlecard summaries (console.anthropic.com) |
| `PATENTSVIEW_API_KEY` | Optional: turns on US patent tracking (free key from patentsview.org) |
| `SEC_CONTACT` | Optional: a contact email SEC asks automated clients to send |
| `OPENFDA_API_KEY`, `NCBI_API_KEY` | Optional: higher rate limits for the FDA and PubMed sources |
| `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` | Optional: only for the private Cloudflare hosting in `docs/ACCESS.md` |
| `SLACK_WEBHOOK_URL` | Optional: a Slack incoming-webhook address; instant alerts are also posted there (`docs/FEEDS.md`) |
| `ICS_TOKEN` | Optional: names the private calendar feed file (`docs/CALENDAR.md`); no secret, no calendar |
| `COMPANY_CONTEXT` | Optional but recommended with the AI key: a private description of NanoDx (product, stage, customers, differentiators) so the analysis is relevant |

Recipients live in a secret so the addresses are not visible in this public repo.

## Notes

- **Public repo:** everything in `data/` and the dashboard is publicly readable. Do not add confidential notes, internal strategy, or customer names to this repo.
- With `publish_strategy: false` (the default) the AI briefs and battlecard strategy (threat level, strengths, weaknesses, talk track) are **emailed only** and never written to the repo or site.
- Only headlines, links and short snippets are stored — never full articles.
- Website scraping honors each site's `robots.txt` and uses an identifying user agent.
- First visit to a watched page records a baseline; only links that appear after that are reported.
- A broken source never stops the run; it shows under **Source status** on the dashboard's Help tab and at the foot of the email.

## Run locally

```bash
pip install -r requirements.txt
python monitor.py collect          # fetch all sources
python monitor.py alerts           # alerts (no email unless SEND_EMAIL=true)
python monitor.py digest           # daily digest
python monitor.py digest --weekly  # Monday digest with the weekly review inside
python monitor.py weekly           # weekly review, battlecards and one-pager on its own
python monitor.py ai-smoke         # with ANTHROPIC_API_KEY: triage 3 items, write one brief, print the cost (add --show to read the text on a local run)
python monitor.py health-issue     # update the monitor-health issue (needs GITHUB_TOKEN)
python monitor.py build-site       # dashboard into _site/
python monitor.py snapshot         # zip data/ with a hash manifest into snapshots/ (weekly artifact in CI)
python monitor.py restore snapshots/nanodx-data-<date>.zip --into restored-data   # verified restore, see docs/RESTORE.md
python -m http.server -d _site     # open http://localhost:8000
```

## Tests

```bash
pip install pytest playwright axe-playwright-python   # the browser tests are skipped without playwright
python -m pytest -q
python monitor.py build-site && python tests/ui_audit.py   # screenshots in tests/screenshots/ (gitignored)
```

The **Tests** workflow runs on pull requests from `claude/**` branches (once per push): the offline tests, the visual regression check, the performance budget and a dependency audit. The daily run tests before it collects anything. After an intended design change, run **Actions → Tests → Run workflow** on the branch (job `update-baselines`) to retake the Linux screenshots, then look at them.
