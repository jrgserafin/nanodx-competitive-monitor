# PROGRESS

## Manager summary

Run 5 (branch claude/run-5, PR 7): all 25 features are passing with evidence in features.json (S2-S6, B1-B10, C1-C6, D9-D12); the full suite is 382 tests, green, and the pull request checks are green. What George gets: Compare, Trial tracker, FDA tracker, Hiring signals, Publications and Event calendar pages; "what changed in the last 7 days" on every profile; alert rules with a stated reason per alert; a watchlist, saved views and private notes that stay in the browser; Board mode (key B, five landscape pages as PDF); a weekly one-pager with emblems, momentum arrows and sparklines on one printed page; an email digest that opens with the top 3 moves and says plainly when the night was quiet; every tab prints cleanly; RSS and JSON feeds; a weekly data snapshot with a verified restore; a performance budget, a secret scan, a content security policy and a dependency audit in CI; and a one-page morning checklist (docs/morning-checklist.html). CI now runs once per push on claude/** pull requests, and a manual update-baselines job retakes the Linux screenshots. Waiting on George: review and merge PR 7; create the optional secrets ICS_TOKEN (private calendar) and SLACK_WEBHOOK_URL (Slack alerts), plus the older secrets in BLOCKERS.md. Known limits: Hiring signals is empty because no company has a job board configured in competitors.yaml; no events are configured, so the Events page and calendar start empty; styles keep 'unsafe-inline' in the security policy because the page uses inline style attributes; A6 (live email send) stays blocked on the email secrets; GitHub Pages cannot send security headers, so the policy there is a meta tag.

## Resume here

Run 5 (branch claude/run-5, PR 7) is finished: every feature in the order list (S2-S6, B1-B10, C1-C6, D9-D12) is passing and recorded. Nothing is left to build. Do not merge: George reviews and merges PR 7. Human steps still open are in BLOCKERS.md (secrets, protecting main, scheduler, Cloudflare login) plus the optional ICS_TOKEN and SLACK_WEBHOOK_URL. For any follow-up work: test venv C:/Code/pages-work/venv-nxapp; run `python monitor.py build-site` before browser tests; run the suite without PYTHONUTF8 (about 30 minutes); after a design change run the update-baselines job (DECISIONS.md, CI section); push at most once per 3 features.

## Run log
_(One line per finished or attempted feature: date · id · result · commit · notes.)_

- 2026-12-07 · setup · CLAUDE.md, features.json, DESIGN.md, PROGRESS.md, DECISIONS.md and BLOCKERS.md created by the conductor.
- 2026-12-07 · T1 · passing · c8d9f92 · pytest 7 passed; Playwright at 1440x900 and 390x844 shows 'detected (email not set up)' with email off and 0 console errors; grep of data/ for secrets found none. Screenshots in tests/screenshots/ (gitignored): T1-overview-desktop.png, T1-help-desktop.png and the phone versions.
- 2026-12-07 · T2 · passing · 087f0aa · pytest 12 passed. Fixture of 127 labeled items: rules drop 49 of 53 junk (92%) and 0 of 74 real items. Last 30 days of data/items.json (by item date): 201 items before, 153 after, 48 dropped (insider/holdings 15, bare names 10, stock roundups 9, law-firm 9, unrelated exec moves 3, market-report farm 2). data/ is not hand-edited; the next collect re-applies the filter to history.
- 2026-12-07 · T3 · passing · 8867877 · pytest 15 passed (3 new dedupe tests). tests/count_duplicate_titles.py on the built site: 8 duplicate titles in the last 30 days before, 0 after (191 items). Playwright 1440x900: Activity feed shows 0 duplicate titles, merged rows read "TBI diagnostics market · TBI biomarker evidence", 0 console errors. Screenshot tests/screenshots/T3-activity-desktop.png.
- 2026-12-07 · T4 · passing · 9fc3578 · pytest 17 passed. tests/test_ui_numbers.py (Playwright, 1440x900 and 390x844) reads the loader and Overview numbers: both are sources 117, companies 21, key moves 18, emerging 16; 0 console errors.
- 2026-12-07 · S1 · passing · fb6e3b3 · actionlint exits 0 on monitor.yml; pytest tests/test_workflow.py 6 passed (YAML parses, cloudflare steps gated on the secret check, the check script outputs ready=false with either or both secrets missing and ready=true with both); docs/ACCESS.md has 10 click-by-click steps plus undo, covering the email-domain-plus-invite policy and making the repo private.
- 2026-12-07 · A1 · passing · 04eeb99 · pytest 25 passed incl. test_digest_guard.py (second same-day digest sends nothing; FORCE_DIGEST resends; no guard set when email was not sent) and test_workflow.py (dispatch types, cron backup); actionlint exits 0; docs/SCHEDULER.md exists with token, header and body steps.
- 2026-12-07 · A2 · passing · d8413ea · pytest 30 passed + 2 Playwright stale-banner tests; test_health_issue.py (mocked GitHub API) proves one issue opens on a failed run, updates with 3-day source failures, closes with a comment on recovery, and no token means no calls; actionlint 0. Playwright at 1440x900 with a fake clock (Wed, last run 53 h ago) shows the banner with 0 page errors; it stays hidden at 5 h, 29 h, on Saturday and early Monday. Screenshot tests/screenshots/A2-stale-banner-desktop.png.
- 2026-12-07 · A3 · passing · d6d322e · pytest 48 passed locally with no network (test_collectors.py: 14 tests, real recorded responses for 8 collectors, format samples for RSS, pages, homepage, jobs, SEC, patents; a guard test fails if a collector lacks a test); actionlint 0 on both workflows; monitor.yml runs pytest before collect; tests.yml runs on every non-main push and PR. Branch CI result recorded after the push in the next line.
- 2026-12-07 · A4 · passing · e7ec339 · pytest 53 passed; test_ai_budget.py (mocked API): per-run $8 cap and monthly $150 cap stop calls before they reach the API, a new month resets the total, cost is computed from usage, models are configurable per call, usage is stored as numbers only, and with no key the API is never called and the digest guard test runs the whole digest without a key; build-site runs with ANTHROPIC_API_KEY unset.
- 2026-12-07 · A5 · passing · 200555a · pytest 61 passed; test_triage.py (mocked API, 8 tests): each new item gets relevant/threat/why from the triage model, results cached by item id, batches of 25, irrelevant items go to data/filtered.json and stay out of items.json, fail-open with no key or a cap hit, public-repo mode stores only the relevant flag, cost per run is printed ("Triage: n item(s)... cost $"). Live check with a real key is still pending (BLOCKERS: ANTHROPIC_API_KEY).
- 2026-12-07 · A6 · blocked (live send only) · 99a5dc4 · pytest 68 passed incl. test_email_cadence.py: only high-threat alerts go out, medium/low are marked handled, one email per item (also for merged duplicates), unanswered items stay alerts, no-key uses the old rules, the Monday digest carries the weekly review in a single email, weekly(embed=True) sends nothing itself; actionlint 0. The verify step 'test send to DIGEST_RECIPIENTS' needs GMAIL_USER, GMAIL_APP_PASSWORD and DIGEST_RECIPIENTS (BLOCKERS).
- 2026-12-07 · D1 · passing · 5d76aec · D1 done: glass tokens and five components on every tab, solid fallback, fixed background waves; tests/test_design_system.py; test servers made threaded (fixes flaky ERR_CONNECTION_REFUSED)
- 2026-12-07 · D2 · passing · aa2f019 · D2 done: Today tab with greeting/status, What matters top 3, new since last visit by competitor, next 30 days, quiet-night state; tests/test_today.py
- 2026-12-07 · D3 · passing · c4768a2 · D3/D4/D6 built together: 8 SVG sources in assets/art, generative emblems, illustrated empty/error states
- 2026-12-07 · D4 · passing · 1c4452f · D4: emblems replace initials on Companies cards and drawer; email part deferred (DECISIONS.md)
- 2026-12-07 · D6 · passing · 64017c9 · D6: every .empty gets a line illustration; Today error state
- 2026-12-07 · D5 · passing · 8ab2977 · D5: glowing landscape/bars/donut, values exposed as data-*, tests/test_charts.py
- 2026-12-07 · D7 · passing · 2130159 · D7: full-screen presentation mode with 4 panels, P/Esc/arrows, header button
- 2026-12-07 · P1 · passing · 8c1e057 · P1: intro.mp3 5.9 MB to 588 KB, first-visit-only intro, fast returning load, footer replay link
- 2026-12-07 · D8 · passing · 8b4ace3 · D8: dark emails at 600/390 px, emblem tiles, why-it-matters lines; strategy fields email-only
- 2026-12-07 · P2 · passing · 735c2d3 · P2: dated print-friendly one-pager linked from Reports; threat section follows publish_strategy
- 2026-12-07 · P3 · passing · bc50c00 · P3: axe 0 violations on 7 tabs x 2 sizes, keyboard and focus tests, 390 px screenshots
- 2026-12-07 · P4 · passing · 2efb1b0 · P4: README updated, docs/OPERATIONS.md added, docs tested against code
- 2026-12-08 · fix · source count · Today counted all sources (141) while the header, intro and Overview counted working ones (117). All four now use one sourceStats() computation; tests/test_source_counts.py checks header, intro, Today and Overview agree at 1440 and 390 px; full pytest 112 passed
- 2026-12-08 · P5 · passing · cfd944f · P5: unrated threat is muted plain text; high, medium, low get distinct glass chips
- 2026-12-08 · P6 · passing · bab4cd8 · P6: tab bar scrolls at 390 px with side fades; active tab kept in view
- 2026-12-08 · P7 · passing · 3f9c7eb · P7: Today panels use 28 px blur, brighter top edge, colour glow and stronger waves; AA verified on real pixels
- 2026-12-08 · P8 · passing · 11d6fea · P8: Today with AI off says 'Matched: X' plus a note that AI ranking turns on with the key; no invented threat levels; full pytest 121 passed
- 2026-12-08 · R1 · passing · 570cc2e · R1: every file read and write names utf-8; build-site and the suite run on Windows without PYTHONUTF8
- 2026-12-08 · R2 · passing · ec9a7d3 · R2: Today Upcoming and the one-pager list real trial completion dates and Federal Register due dates with source links
- 2026-12-08 · R3 · passing · ad2e393 · R3: #company/<slug> profile with emblem, 90-day timeline, trials, FDA, publications, jobs, website changes and sources; drawer is now a div so axe is clean
- 2026-12-08 · R4 · passing · ab9047e · R4: same news from several outlets is one story with N sources; conservative rules, labeled real-headline fixture, no wrong merges
- 2026-12-08 · R5 · passing · 8b6adf2 · R5: rising, steady or falling (last 30 days against the 30 before) on Companies and Overview, with the counts in the tooltip
- 2026-12-08 · R6 · passing · ac6a30d · R6: python monitor.py ai-smoke; weekly battlecards for direct competitors with an input-hash cache; strategy stays out of the repo
- 2026-12-08 · R7 · passing · 498ff52 · R7: search filters by type, company and date, highlights matches, keyboard navigation, result count
- 2026-12-08 · R8 · passing · aa2cd40 · R8: technology by care setting grid with stage on each company, filters, presentation panel; derived only from competitors.yaml text
- 2026-12-08 · R9 · passing · 96dca4b · R9 export: CSV of current Activity filter, print-friendly profile. Suite 187 passed. Known limit: emblem blank in print.
- 2026-12-08 · R10 · passing · e345058 · R10 visual regression: 14 baselines, tolerance 0.5 percent, deliberate change caught at 24 percent.
- 2026-12-08 · R11 · passing · 0324d71 · R11 speed: repeat visit median 492 ms to ready (localhost), older items lazy-loaded. items.json 254 KB, archive 29 KB. Network latency on the live site is not included.
- 2026-12-08 · R12 · passing · 84a9a8d · R12 help: how to read this dashboard plus sourced glossary. All of R1-R12 passing.
- 2026-12-09 · Q4 · passing · 3220dd9 · Q4 print emblem: duplicate SVG ids fixed; emblem prints. Suite 199 passed.
- 2026-12-09 · Q3 · passing · 162072c · Q3 data quality: Monday report in data/status.json plus Help panel. Suite 208 passed.
- 2026-12-09 · Q2 · passing · 8524b64 · Q2 smoke test: post-deploy job, fails on console errors, empty Today, stale data; opens/updates monitor-health issue. Suite 225 passed. First live run happens on the next deploy after merge.
- 2026-12-09 · Q1 · passing · 1a53598 · Q1 Linux visual baselines: 14 baselines in tests/visual/baseline/linux; CI visual job passes on ubuntu-24.04 (3 passed, not skipped).
- 2026-12-11 · S2 · passing · 425a692 · S2 source count independent of data age
- 2026-12-11 · S3 · passing · 425a692 · S3 visual test skips clearly where there are no baselines
- 2026-12-11 · S4 · passing · 6756636 · S4 design audit: top 3 fixed, gaps 4 and 5 documented
- 2026-12-11 · S5 · passing · 37482b8 · S5 source reliability on Help
- 2026-12-11 · S6 · passing · 597525c · S6 known limits: fixed what is fixable, documented the rest
- 2026-12-11 · B1 · passing · 08bec28 · B1 head-to-head compare
- 2026-12-11 · B2 · passing · f22cbff · B2 weekly what-changed on profile
- 2026-12-11 · B3 · passing · bd7942f · B3 trial tracker page
- 2026-12-11 · B4 · passing · 5cb6d20 · B4 FDA tracker
- 2026-12-11 · B5 · passing · 1a82927 · B5 hiring signals
- 2026-12-11 · B6 · passing · 2c4f2c2 · B6 publications tracker
- 2026-12-11 · B7 · passing · ce7a6f4 · B7 event calendar
- 2026-12-11 · B8 · passing · f311929 · B8 alert rules
- 2026-12-11 · B9 · passing · eaaadee · B9 saved views and watchlists
- 2026-12-11 · B10 · passing · 6cc0e96 · B10 private notes
- 2026-12-11 · C1 · passing · 275539f · C1 board mode
- 2026-12-11 · C2 · passing · 0386792 · C2 executive one-pager v2
- 2026-12-11 · C3 · passing · b0c3b85 · C3 email digest v2
- 2026-12-11 · C4 · passing · f05cdeb · C4 private .ics feed
- 2026-12-11 · C5 · passing · 79f0dc9 · C5 feeds and Slack webhook
- 2026-12-11 · C6 · passing · cf3b268 · C6 print styles for every tab
- 2026-12-11 · D9 · passing · fad3d0c · D9 backup and restore
- 2026-12-11 · D10 · passing · 8cae8fd · D10 performance budget
- 2026-12-11 · D11 · passing · b13c372 · D11 security pass
- 2026-12-11 · D12 · passing · 037dad6 · D12 docs and morning checklist
