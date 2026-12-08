# PROGRESS

## Manager summary

- 9 of 23 features passing (T1 to T4, S1, A1 to A4) on branch `claude/work`; the overnight run is still going.
- Done this run: the noise filter now drops 92% of labeled junk and 0 real items; one article shows once with all its tags; loader and Overview numbers match; the Cloudflare login deploy and its guide are ready; scheduler guide, once-a-day digest guard, health issue plus stale banner, tests in CI, and AI cost caps are in.
- Blocked on George (see BLOCKERS.md): email, AI and data secrets, Cloudflare account steps, cron-job.org setup, protecting main.
- Next: A5 (AI triage and threat level), then A6, then the design features D1 to D8 and P1 to P4.

## Resume here

- Branch `claude/work`. Next feature: **A5**. Nothing is half-done.
- Test setup: venv outside the repo at `C:/Code/pages-work/venv-nxapp` (requirements.txt, pytest, playwright, actionlint-py). On Windows set `PYTHONUTF8=1`.
- Commands: `python -m py_compile monitor.py`, `python -m pytest -q` (the Playwright tests need `python monitor.py build-site` first and a free `_site`: stop any server on port 8765), `actionlint .github/workflows/*.yml`.
- Use the Edit tool for source changes; shell heredocs with backslashes proved unreliable. New state helpers: `save_state(state)` (merges AI usage), `ask_claude(..., model=None)` with caps in `BUDGET`, `dedupe_items`, `junk_reason`.
- To record a finished feature: commit code, then add the Run log line and set status and evidence in features.json (a helper script lives in the session scratchpad only).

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
