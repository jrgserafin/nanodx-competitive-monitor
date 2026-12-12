# DECISIONS

Each entry: date · who decided (George / Claude Code / conductor) · decision · why · how to undo it.
Claude Code: log every non-obvious call you make here, so George and the conductor can overrule it.

## Made by George (2026-12-07)
- nanodx.app is **NanoDx-only and will never be sold**, but it should look and feel like a million-dollar product.
- **Company login** is required (approved NanoDx emails plus invited board members). Plan: Cloudflare Pages + Access, with a private repo.
- **Look:** dark liquid glass on black, high contrast, with original custom art (scientific motifs, competitor emblems,
  data as art and empty-state drawings). See DESIGN.md.
- **Key moment:** the 30-second morning check-in. Users are leadership, sales, the board and regulatory/R&D. Surfaces are
  phone, laptop, email and big screen.
- **High threat** = FDA clearance/approval, funding/M&A, clinical data, commercial wins.
- **Email** = a daily digest plus instant alerts for high-threat items only.
- **Intro** plays on the first visit only.
- **AI budget** is up to $100–200/month, with caps of $8 per run and $150 per month.
- **Company context** for the AI will come from a NanoDx PowerPoint that George gives the conductor. It is stored only in the
  COMPANY_CONTEXT secret and never in the repo.

## Made by the conductor (2026-12-07)
- Claude Code works on the `claude/work` branch and opens pull requests. **Only George merges to main**, because a merge deploys the live site.
  Undo: let Claude Code push to main directly once George trusts the checks.
- The default AI models are claude-opus-5-5 (briefs) and claude-haiku-5-5 (triage). Undo: change `settings` in competitors.yaml.
- Competitor emblems are original designs, not real logos (to avoid trademark issues).

## Made by Claude Code
- 2026-12-07 · Claude Code · **T1 status flags.** `data/status.json` is written at the start of each `collect`, `alerts`, `digest` and `weekly` run, so it exists even if a later step fails. `email_enabled` is true only when SEND_EMAIL=true, GMAIL_USER, GMAIL_APP_PASSWORD and a recipient list are all set. `patents_enabled` also needs the new `PATENTS_AVAILABLE` constant (False while PatentsView is paused). Why: the page must never claim something that did not happen. Undo: edit `build_status` in monitor.py.
- 2026-12-07 · Claude Code · If status.json is missing or empty, the dashboard shows neutral wording ("detected", status "Unknown") instead of guessing. `build_site` adds an empty `{}` file so the browser never gets a 404. `data/status.json` is not committed from a local machine; the workflow creates it on the next run.
- 2026-12-07 · Claude Code · **T2 noise filters.** New title rules live in `JUNK_TITLE_PATTERNS` (insider/holdings, stock roundups incl. multi-ticker, law-firm notices) plus a bare-name/bare-domain rule, a publisher blocklist (`openpr.com`) and an executive-move rule: an exec-move News headline that never names its competitor (name, first word, ticker or `aliases`) is dropped. Why: the Daktronics CFO and Teva R&D head items were tagged Quanterix. Side effect: "GeneDx appoints Everett Cunningham as CEO" (a former Quanterix CEO) is also dropped, because its headline does not name Quanterix; other items already cover that story. Undo: remove the group from `JUNK_TITLE_PATTERNS` or add an alias in competitors.yaml.
- 2026-12-07 · Claude Code · **T2 fixture labels.** `tests/fixtures/labeled_items.json` has 127 items taken unedited from data/items.json (53 junk, 74 real). I labeled them by reading the headlines. The 30 non-News "real" items are collected FDA, trial, publication and federal records, assumed real because they come from the source record. Four labeled-junk items (San Diego tourism, Singapore shipping grant, a stolen-car story, a Calgary artist) are off-topic and no rule catches them; they stay in the fixture so the 90% figure is honest (49 of 53, 92%).
- 2026-12-07 · Claude Code · **T3 de-duplication.** `dedupe_items` merges items with the same normalised title (12+ characters) into one item with `tags` (all competitors/topics matched) and `ids` (merged ids, so none is collected again as new). A company is preferred over a topic as the primary `competitor`. It runs in `collect` (so history stays clean) and in `build_site` (so the published items.json is clean before the next collect; data/ itself is not hand-edited). The dashboard counts, filters and searches use all tags. Undo: remove the two `dedupe_items` calls in `collect` and the one in `build_site`.
- 2026-12-07 · Claude Code · **T4 shared counts.** `headlineCounts()` in dashboard.html is the one computation for sources, companies, signals and emerging; the loader and the Overview both read it. The loader's third number was "all items ever" and now equals the Overview's "Key moves · 30 days" (signal-flagged items in the last 30 days), so its label changed from "Signals" to "Key moves". The loader writes the exact values when it finishes. Undo: restore the old inline loader counts.
- 2026-12-07 · Claude Code · **S1 Cloudflare job.** The `monitor` job now also uploads a plain `site` artifact; a new `cloudflare` job downloads it and runs `wrangler pages deploy` only when CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID are both set (a first step checks the secrets and gates the rest). The Pages project name is fixed as `nanodx-competitive-monitor`. GitHub Pages deploy is unchanged. I reviewed docs/ACCESS.md myself against the acceptance text; a human read of it is still worth doing. Undo: delete the `cloudflare` job and the `site` upload step.
- 2026-12-07 · Claude Code · **A1 schedule.** `repository_dispatch` types `digest` and `alerts` map to the same plans as the cron runs; cron stays as backup. The guard is `state.digest_emailed_day`, set only when `send_email` returns True (an email that was off or failed does not count), checked at the start of `digest()`. Manual `workflow_dispatch` runs set FORCE_DIGEST so George can resend. The guard skips the whole digest function, including rebuilding the archive page, because the first run of the day already did. Undo: remove the guard call in `digest()`.
- 2026-12-07 · Claude Code · **A2 self-monitoring.** `collect` records the first day each source began failing in a row (`state.fail_since`, skipped sources excluded). A new `health-issue` step runs last in the workflow (`always()`, not on deploy-only runs, non-fatal) with the built-in GITHUB_TOKEN (`issues: write` added): it opens or updates ONE open issue labeled `monitor-health` when the job failed or a source has failed 3+ days, and comments then closes it on recovery. The `monitor-health` label is created by GitHub on first use with no colour. The stale banner uses status.last_run_utc as the spec says; it is hidden on Saturday and Sunday and on Monday before 08:00 New York, because the last run was Friday. Limitation: status.json is written at the start of a run, so a run that crashes after starting still refreshes last_run_utc; the issue (failed run) covers that case. Undo: remove the workflow step and the banner element.
- 2026-12-07 · Claude Code · **A3 collector tests.** Real responses for 8 collectors (Google News, FDA, ClinicalTrials, PubMed, Federal Register, awards by recipient and by keyword, NIH) were recorded once with `tests/capture_fixtures.py` (live network, writes only to a temp folder, trimmed to a few records) into `tests/fixtures/responses/`. These collectors had no real response to record here: RSS/Atom, watch pages, homepage, jobs boards, SEC (needs SEC_CONTACT; I did not send anyone's email to the SEC) and patents (paused). They use small FORMAT SAMPLES with placeholder names ("Example Corp") inside `tests/test_collectors.py`, which prove the parser reads the documented shape and are not claims about any real company. A guard test fails if a new collector is added to `jobs_for` without being mentioned in that file. CI: `pytest` now runs before collect in monitor.yml, plus a new `tests.yml` that runs on every non-main push and every pull request. Undo: delete the step and the file.
- 2026-12-07 · Claude Code · **A4 AI caps.** Defaults: ai_model claude-opus-5-5, ai_triage_model claude-haiku-5-5; caps $8 per run and $150 per month (`ai_cap_run_usd`, `ai_cap_month_usd` in competitors.yaml settings; competitors.yaml previously pinned claude-sonnet-5-5 and now uses the conductor's default). Cost is computed from the API's own `usage` using Anthropic's published per-million prices (Opus 5.5 $4/$20, Sonnet 5.5 $2/$10, Haiku 5.5 $0.10/$0.50, cache reads 0.1x, writes 1.25x; override with `settings.ai_prices`; an unknown model is priced at the dearest known rate so caps stay safe). Before each call the worst case (prompt tokens estimated at 3.5 characters each, plus all of max_tokens) is checked against both caps; a call that could pass a cap is skipped and the callers fall back to "no AI", the same as having no key. Haiku's higher price above 100K-token prompts is not modelled; triage prompts are far smaller. Usage is stored in `state.json` under `ai_usage` (numbers only) by `save_state`, and `main()` saves it even for commands that never save state. The run keeps using `requests` instead of the Anthropic SDK to avoid adding a dependency. Undo: set the caps very high.
- 2026-12-07 · Claude Code · **A5 triage.** After the rule filters and de-duplication, `collect` sends each NEW non-stale item to the triage model (claude-haiku-5-5) in batches of 25. The prompt carries the DESIGN.md threat definitions and asks for relevant yes/no, high/medium/low and a one-line why, as JSON; unreadable answers are ignored. Items judged irrelevant move to `data/filtered.json` (kept for auditing, not read by the dashboard, so hidden) and their ids stay in `known` so they are not collected again. Fail-open: no key, a cap reached, or no usable answer leaves the item visible. **Privacy call:** the repo is public and `threat_level` and strategy text are treated as email-only elsewhere in this app, so with `publish_strategy: false` the committed `state.json` cache keeps only `{"r": relevant}` per item id; threat and why are kept in memory for the process and asked again (cheap with Haiku) when an email or the Today screen needs them. Set `publish_strategy: true` after the repo is private (S1 step 10) to cache all three. Not yet done: a live check with a real key (BLOCKERS: ANTHROPIC_API_KEY); alerts and the digest consume `triage_items` in A6. Undo: remove the `apply_triage` call in `collect`.
- 2026-12-07 · Claude Code · **A6 email cadence.** Alerts: the keyword/FDA/8-K rules still pick candidates; with an API key the triage then keeps only `high` threat (DESIGN.md definitions); medium, low and irrelevant candidates are marked as already handled and wait for the digest, so no item is ever emailed twice. An item the AI gives no answer for stays an alert (fail-open, so FDA news is not lost), and with no key the old keyword rules apply, because "high" cannot be judged without AI. Merged duplicate ids also count as alerted. Monday: `digest --weekly` generates the weekly review in the same process and appends it to the one digest email (battlecard strategy stays email-only); the workflow runs that on Mondays and keeps the standalone weekly step only for manual `weekly` runs. The digest guard (A1) skips the whole thing, weekly included, if the digest already went out. Not done: the live test send to DIGEST_RECIPIENTS needs the email secrets (BLOCKERS), so A6 is `blocked`, not `passing`. Undo: revert the `alerts()` triage block and the `--weekly` flag.

## D2 Today check-in (data honesty)
- Today is now the first and landing tab; Overview stays as the second tab (its tests now click it first).
- **Threat level**: per-item threat is email-only (A5, `publish_strategy: false`) and `battlecards.json` is not in the public repo, so the public site has no threat data. "What matters" shows a competitor's `threat_level` only when a battlecard provides it, otherwise the chip reads "Threat not rated". Nothing is guessed.
- **Why**: the reason line is built only from the item's own signal tags (for example "flagged for FDA, approval"), not from invented analysis.
- **Events in the next 30 days**: the collectors store no scheduled-event data (no PDUFA dates, conferences or trial milestones). The section lists only items that carry a future date and otherwise says so plainly. If George wants a real calendar, a dated-events source has to be added first.
- **New since last visit** uses the existing last-visit timestamp; on a first visit it shows the last two days instead and says so.

## D3 / D4 / D6 art, emblems and states
- Art source: eight original line SVGs in `assets/art/*.svg`, inlined as `<symbol>`s in dashboard.html (single-file rule). `tests/test_art.py` fails if the two copies drift; regenerate with `python tests/test_art.py --write`.
- D4 emblems: shape comes from the category, pattern and colour detail from the name (the data has no separate technology field, so category stands in for it). Pure abstract geometry; no letters or marks taken from any real logo. A uniqueness test covers all 32 tracked names.
- **D4 in emails is not done**: email clients (Gmail, Outlook) do not render inline SVG or data-URI images, and the digest has never shown initials, so there is nothing to replace. A PNG route would need a rasteriser dependency or a hosted image; left for D8 to decide. The site side is complete.
- D6: one MutationObserver adds an illustration to every `.empty` block (quiet, loading or error picked from its text); Today also shows an error state when `data/items.json` fails to load.

## D5 data as art
- Only styling changed: glow (drop-shadow) on bars, bubbles and donut segments, a soft radial wash behind each chart, and three decorative flowing contour lines behind the landscape map (aria-hidden, no values). The computations are untouched.
- Each shown value is now also exposed as a data attribute (`data-total`, `data-n`, `data-day`) so `tests/test_charts.py` can feed known items and check bars, donut and bubbles against counts computed in Python.

## D7 presentation mode
- Panels: Today (greeting, status, top 3), Competitive landscape (copy of the live map), Top moves (flagged items, 30 days), Next 30 days (dated items only, same data limit as D2). Auto-advances every 12 s; arrow keys move, P or Esc exits, and the browser goes full screen when it allows it. The key is ignored while typing in a field and before the intro has finished.

## P1 fast load, intro on first visit only
- `assets/intro.mp3` was 5.9 MB (320 kbps stereo, 2:27). It is now 588 KB: same full song, mono, 22 kHz, 30 kbps. That is clearly lower fidelity (fine for background music through laptop speakers, thin on good headphones). The original stays in git history (commit 048b2b5) if a better cut is wanted; a shorter clip at higher quality is the alternative.
- Visitors who already have the old `ndx-intro-at` flag count as returning, so nobody sees the intro again just because of this change. The old 12-hour rule is gone.
- Returning visitors get a 250 ms boot and a short outro, so Today shows in well under a second locally. Footer link "replay intro" clears the flags and reloads.
- Tooling: the re-encode used `imageio-ffmpeg` installed in the test venv only (not in requirements.txt, not in the repo).

## D8 email design
- Digest and alert emails are now dark email-safe cards (600 px, fluid on phones) with a per-item emblem tile and a "Why it matters" line.
- **Emblem in email** is a glyph tile, not the SVG (mail clients do not render SVG): shape glyph from the category hash, colour family from the same hash the site uses. It echoes the site emblem but is not identical. This resolves the email half of D4.
- "Why it matters": the item's own signal tags everywhere. The AI reason and threat level are added only in the sent email (`strategy=True`) or when `publish_strategy` is on, so the committed public digest archive never carries them. Tested.
- Source label colours were lightened (axe contrast on the rendered email caught the old dark ones).
- Not verified: real mail clients (Gmail, Outlook, Apple Mail). Verified in Chromium at 600 and 390 px only; a live test send needs the email secrets (BLOCKERS.md).

## P2 executive weekly one-pager
- `weekly()` now also writes `data/weekly/<Monday date>.html` (light, print-friendly, one Letter page) and records it as `onepager` in `weekly/index.json`; the Reports tab links it next to each week.
- Top moves = the five flagged items of the week (most signal tags, then newest); future-dated items are excluded from moves.
- **Threat change**: threat levels are strategy, so with `publish_strategy: false` the public page says they are sent by email only, and the Monday email carries the table. Week-over-week change needs last week's levels, which are only stored (in the weekly JSON) when `publish_strategy` is on. With it off, the email shows each current level as "new rating" every week. Persisting them privately would need a private store (a secret or a separate private repo); not built.
- **Catalysts**: same data limit as D2/D7. Only future-dated items appear; otherwise the page says none.
- Verified: generated sample page screenshot and a print-preview PDF (exactly one page). Real battlecard ratings were not exercised because no Anthropic key is set.

## P4 docs and runbook
- README brought up to date (Today tab, presentation mode, first-visit intro, one-pager, high-threat alerts, new secrets, tests). New `docs/OPERATIONS.md` covers adding a competitor, rotating each token, handling the health issue and changing recipients.
- "Reviewed against the current code" is enforced by `tests/test_docs.py`: every secret, command, setting and file the docs name must exist, and every workflow secret must be documented. A manual read also corrected where source status lives (Help tab, not Reports).
- Not verified: the rotation steps for third-party sites (Google, Anthropic, Cloudflare, cron-job.org) describe their screens from memory of those products and may have moved; the repository-secret steps match GitHub's current layout as far as known.

## R2 · Real upcoming catalysts (2026-12-08)
- Dated events come from two sources only: ClinicalTrials.gov primary and study completion dates (from the trial response the collector already fetches, so no extra requests) and Federal Register `comments_close_on` and `effective_on`. Only future dates become events, each with the source link. The registry's estimated or actual flag is written in the snippet.
- A month-only registry date (for example 2031-10) is stored as the last day of that month for sorting and shown as the month ("Oct 2031"). No day is invented, and it appears in the next-30-days list only when the end of that month falls inside the window.
- A changed registry date creates a new event id; `current_events` keeps only the newest item per event_key so the old date disappears.
- FDA: openFDA 510(k) and PMA records carry decision dates only (past). Advisory-committee meeting dates are not in a structured source we can verify offline, so none are added. Add one later only with a saved real response and a parser test.
- Trial milestones keep source "Clinical trial" (title starts "Primary completion due" or "Study completion due") so the existing trial source filters and tests apply unchanged.

## R6 · AI ready to switch on (2026-12-08)
- `python monitor.py ai-smoke` is a local command only. It is not a workflow button: the Actions log of a public repository is public, and with `publish_strategy: false` it prints only counts, models and cost there (threat levels, reasons and the brief text are withheld; `--show` is refused inside Actions).
- It sends the 3 newest collected items to the triage model in one call and the same items to the brief model in a second call, writes nothing to data/ (only the AI spend numbers are saved, as for any run), and exits 1 if either answer is missing or a cost cap stopped a call.
- Weekly battlecards are now built for the direct competitors only (category starts with "Direct"). Cards already stored for indirect competitors are left as they are and no longer refreshed.
- Caching: a card carries an `input_key` hash of its inputs. With `publish_strategy` on, a card with unchanged inputs costs no call. With it off, the strategy part may not be stored in this public repo, so it is asked for again each week (only the public part is kept, with its hash). This is the price of keeping strategy out of the repo.
- COMPANY_CONTEXT only reaches the system prompt of each call. A test checks it never appears in the command output or in any written file.

## R8 · Landscape matrix (2026-12-08)
- Nothing in competitors.yaml states "technology" or "care setting" as a field, and inventing one per company would be inventing facts. The grid is therefore read from the text that is there: the category (after Direct or Indirect) gives the technology and the care setting, and `profile.stage` gives the stage. The rules are plain keyword matches in `landClass()` in dashboard.html; any text that does not match is shown as "Not stated".
- Technology: EEG, eye-tracking, near-infrared, scanner, hematoma, imaging = Neuro device; blood test, biomarker, immunoassay, microRNA, fingerstick, multiplex, saliva, urine = Biomarker assay; IVD or diagnostics = General diagnostics.
- Care setting: "POC" or "point-of-care" and/or "lab" in the category. Many companies say neither, so many sit under "Not stated".
- Stage: seed, pre-, early development, late-stage development, clinical = Pre-commercial; mature or enterprise = Mature; public = Public company; growth or commercial = Growing.
- The presentation mode (D7) now has a fifth panel, the matrix, placed after the landscape panel. tests/test_present.py asserted exactly four panels, so its list of titles was updated to five; it still checks that every panel renders at 1080p, that P opens and Esc closes, and that it wraps around.
- To change a placement, edit the category or stage text in competitors.yaml (or the rules in `landClass()`); a unit test lists 13 hand-checked companies.

## R10-R12 (run 3)
- R10: baselines are per platform; only win32 exists. Other platforms skip the visual test until UPDATE_VISUAL=1 creates theirs. Tolerance is 0.5 percent of pixels at a channel step of 12.
- R11: items.json keeps 120 days (ITEMS_WINDOW_DAYS) plus anything dated in the future; older items go to items-archive.json and load only for the All time range or the search box. The Help baselines and the search test were adjusted for this and for R12, not loosened.
- R12: glossary definitions are written in plain English from the cited pages; every outside term links to a page confirmed reachable on 2026-12-08. Terms the dashboard defines itself (Signal, Momentum, N sources, TBI) are marked "Defined by this dashboard" instead of citing a source.

## Q4 (run 4)
- Emblem SVG ids are now unique per drawing (suffix counter). tests/test_art.py compared the raw SVG text of two calls for determinism; it now compares the drawing with ids removed and separately asserts that no two emblems share an id. The property it protects (same company, same drawing) is unchanged.

## Q1-Q3 (run 4)
- Q1: the Linux baselines were taken from a CI run on ubuntu-24.04 rather than made locally, because the runner's fonts are the reference. If GitHub changes the runner image and fonts move, the visual job fails; refresh by copying visual-actual/linux/*.png from that run's "visual" artifact into tests/visual/baseline/linux/ after looking at them. The pytest job stays without a browser so it stays fast; the browser tests run locally and the visual ones also in the visual job.
- Q2: "empty Today" means the status line is missing or still waiting for the first run, the page says the data could not be loaded, or items.json has no items. A quiet day with data is not a failure. "Stale" reuses the dashboard's own limits (84 hours on Sat/Sun/Mon, 36 hours otherwise). A failed look is repeated up to three times because a fresh deploy can take a moment to reach everyone. A pass does not close the monitor-health issue; the monitor's own run does that, and the next smoke test reopens it if the site is still broken.
- Q3: the week's counters live in data/state.json (key dq). "Filtered by rules" counts distinct headlines the relevance rules rejected (each counted once per week); "set aside by AI" is the triage audit list and stays 0 until an API key exists. The report is written by the Monday weekly or weekly-digest run.

## S4 design audit (run 5): every tab at 1440 and 390 px against DESIGN.md
The five biggest gaps, found by comparing the screens (tests/visual/audit/S4-before-*.png) with DESIGN.md:
1. **Glass depth (fixed).** Cards were 60 percent opaque dark slabs (rgba(6,10,16,.6)); DESIGN.md asks for translucent white 0.06 to 0.10 with a bright top edge and a lifted shadow, so the waves barely showed through. Now a translucent white gradient over a light dark tint, a brighter top edge, a stronger shadow and an inner highlight.
2. **Type hierarchy (fixed).** Card titles were 12.5 px all-caps micro labels between 64 px page titles and 14 px body text, against the sentence-case, 14 px-or-larger rule from the Dec 1 readability pass. Card titles are now 18 px, sentence case, weight 600; the Today item titles are 16 px.
3. **Spacing (fixed).** Stacked cards sat 14 px apart with 22 and 24 px padding, and the Today "What matters" list left the right half of a laptop screen empty. Cards are now 20 px apart with 24 and 28 px padding (20 and 18 on phones), and the three items sit side by side from 1100 px.
4. **"Why it matters to NanoDx" line and threat level on Today (not fixed, blocked).** DESIGN.md asks for a one-sentence reason and a threat level on each item; both need the AI key and strategy publishing (BLOCKERS.md), so Today says "Threat not rated" and shows the matched keywords only.
5. **Phone tab bar and landscape matrix (not fixed).** The tab bar scrolls sideways and clips "Emerging" and "Help"; the matrix table scrolls sideways inside its card. Both work, but neither hints that there is more. A scroll hint is a small follow-up; it was left out to keep the three requested fixes reviewable.
Visual baselines (win32 and linux) were refreshed on purpose for this change.

## S6 known limits and issues (run 5): what was fixed, what cannot be
Every "Known limit", "Known issue" and "Not verified" note found in DECISIONS.md, PROGRESS.md and the Manager summaries, with its outcome:

| Limit | Outcome |
|---|---|
| Company emblem blank when a profile is printed (R9) | **Fixed in Q4** (duplicate SVG ids). |
| Only future-dated items appear in Upcoming; otherwise the page says none (D2, D7, D-run catalysts note) | **Fixed in R2**: dated trial milestones and Federal Register dates, each with a source link. The older notes above refer to the situation before R2. |
| No per-item threat level or future events in public data (earlier Manager summary) | Future events: fixed in R2. Threat level: **by design while `publish_strategy` is off**, because the repository is public; needs the AI key and George's decision to publish (BLOCKERS.md). |
| Data quality panel empty until the first Monday after merge (Q3) | **Fixed**: the first report is written by the first run that finds none; later reports are written on Mondays. |
| Wide tables (the landscape matrix on a phone) scroll sideways with no hint (S4 gap 5) | **Fixed**: every scrollable table fades its cut edge, as the tab bar already did. The S4 note said the tab bar had no hint; that was wrong, it already fades its cut edge (checked in the code). |
| Emblem in email is a glyph tile, not the SVG | **Left as is, with the reason**: mail clients do not render SVG, and a picture would need an image renderer added to the monitor workflow. The tile uses the same colour family as the site emblem. |
| Real mail clients (Gmail, Outlook, Apple Mail) not checked; a live test send needs the email secrets | **Blocked** on GMAIL_USER, GMAIL_APP_PASSWORD, DIGEST_RECIPIENTS (BLOCKERS.md). Chromium renders at 600 and 390 px are tested. |
| Rotation steps for Google, Anthropic, Cloudflare and cron-job.org written from memory | **Cannot be verified from here**; those sites need George's logins. Stays listed in docs/OPERATIONS.md. |
| Live `ai-smoke --show` check (R6) | **Blocked** on ANTHROPIC_API_KEY (BLOCKERS.md). |
| Speed numbers measured on localhost, not over a real network (R11) | **Partly fixed in D10**: the repeat-visit time is also measured on the CI runner and has a budget. A real-network number needs a test from outside the runner. |
| Landscape matrix cells are read from the category and stage text in competitors.yaml (R8) | **By design**: no technology or care-setting fields exist, and inventing them would be inventing facts. |
| Linux visual baselines depend on the runner image's fonts (Q1) | **Mitigated**: the refresh steps are in DECISIONS.md Q1-Q3 and the CI run uploads its screenshots. |
| "Why it matters" line on Today (S4 gap 4) | **Blocked** on the AI key and strategy publishing. |

## CI: Linux visual baselines, one run per push, push cadence (2026-12-11)
- **Cause of the red Visual job:** the Linux screenshots in tests/visual/baseline/linux were taken before the intended design changes of this run (C1 board button in the header, B9 watchlist on Today and saved views on Activity). Not a regression.
- **Fix:** the Tests workflow has a manual `update-baselines` job (Actions, Tests, Run workflow, on a claude/** branch). It retakes the Linux screenshots on the CI runner, commits them to the branch, and re-runs the visual check against the committed files in the same job (a push made with GITHUB_TOKEN does not start other workflows, so the job proves the result itself). Run on claude/run-5 as run 48899545049. The new screenshots were looked at (Today shows the board button, watchlist card; Activity phone shows the saved-views row) and match the intended changes.
- **One run per push:** the Tests workflow now triggers on `pull_request` only, and its jobs run only when the head branch starts with `claude/`. Before, each push ran once as a push and once as a pull request. Consequence: pushes to branches without a pull request, and pull requests from other branch names, are no longer checked by this workflow. main is only written by the monitor workflow and merged pull requests.
- **Cadence:** from now on at most one push per 3 features (commits stay local between pushes; Resume here in PROGRESS.md is committed with each feature). Exception: a push that fixes CI.
- Refresh routine after any intended design change: push, run update-baselines, pull the bot commit, look at the changed PNGs.

## D10: what the performance budget measures
- **Repeat visit** = a visit after the intro has been seen (the page then goes straight to Today). The budget is on the time until Today's "What matters" card has content: 1.5 s, best of three loads, measured by Playwright on the CI runner (visual job). Recorded locally: 319 ms.
- **The splash screen** (the loader that fades out on every visit, about 1.7 s locally) is a design choice and is not counted inside the 1.5 s; it has its own, looser limit of 3 s so a slower splash is still caught. Counting it would fail the budget by design, not by a slow page.
- **Size**: index.html (388,186 bytes) and the JS inside it (175,427 bytes) are recorded in tests/perf_budget.json. More than 15 percent growth fails unless the same file has a note naming the metric, the new size and the reason. Data files are not in the size budget because they grow daily by design.
