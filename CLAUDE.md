# CLAUDE.md — NanoDx Competitive Monitor (nanodx.app)

You build; a conductor (in a separate chat) reviews; George (the owner, not an engineer) approves merges.
All project state lives in this repo. At the start of every session read, in this order:
1. `PROGRESS.md` (the Manager summary and Resume here sections)
2. `BLOCKERS.md`
3. `features.json` (what "done" means, and the build order)
4. `DESIGN.md` (vision and design system, read before any UI work)
5. `DECISIONS.md`

## What this is
NanoDx's private competitive-intelligence command center for TBI and point-of-care diagnostics.
GitHub Actions collects news, FDA, trials, PubMed, SEC, patents, jobs, Federal Register, federal awards and NIH
data. It emails a daily digest and threat alerts, and publishes a dashboard at nanodx.app.
Goal: runs itself, is trustworthy (no junk, no false claims), private, and looks like a million-dollar product.

## Files
- `monitor.py`: everything server-side (collectors, filters, digest/alerts/weekly, site build). Single file.
- `dashboard.html`: the whole dashboard (HTML/CSS/JS). Single file.
- `competitors.yaml`: watchlist and settings. `data/` holds generated JSON committed by the workflow; **never hand-edit it**.
- `.github/workflows/monitor.yml`: schedules, run modes, deploy. A push to main redeploys the live site.

## Run and test
```bash
pip install -r requirements.txt
python -m py_compile monitor.py
python -m pytest -q
python monitor.py build-site && python -m http.server -d _site 8765
```
Don't run live `collect` more than needed; use fixtures in `tests/`. For UI work, use Playwright: take 1440×900 and 390×844
screenshots, check for 0 console errors, and click "LOAD UP", then "SKIP INTRO", to reach the dashboard. Tabs are
`[data-tab="..."]`. Save the evidence screenshots under `tests/screenshots/` (gitignored) and describe them in PROGRESS.md.

## Hard rules
1. **The repo is public.** Never commit secrets, emails, tokens, internal strategy, customer names or the
   COMPANY_CONTEXT text. Secrets live only in GitHub Actions secrets. Keep `publish_strategy: false`.
2. **Never invent facts.** No made-up FDA statuses, clinical results, dates, numbers or company claims, in code,
   fixtures, copy or AI prompts. Anything shown as fact must come from collected data with its source link.
   Never claim an action happened that didn't (for example "email sent").
3. **Never push to main and never merge.** Work on the branch `claude/work`. Push it and open or update one PR to main.
   George merges. Never force-push or rewrite history on main. Don't deploy anything yourself.
4. **Never weaken a test or a feature's acceptance/verify** to make it pass. If one is wrong, write why in
   DECISIONS.md and leave the feature as `in_progress`.
5. A feature is `passing` only after every `verify` step has run successfully. Put the evidence (commit hash plus what you
   checked) in the feature's `evidence` field.
6. **Don't stop to ask.** If something needs George (secrets, accounts, content, a decision), add it to BLOCKERS.md,
   set the feature to `blocked` (or finish the parts that don't need it), and move on.
7. Keep the architecture: a single-file Python app and a single-file dashboard. Make no framework changes.
8. Don't delete history in `data/`. Don't add dependencies unless they clearly earn their place.

## Working loop
1. `git checkout claude/work` (create it from main if it's missing) and `git pull`. Merge main into it if main moved.
2. Pick the first feature in `features.json` `order` whose status is `todo` or `in_progress` and isn't blocked.
3. Set it to `in_progress`, build it, run every verify step, then set it to `passing` with evidence.
4. Commit (one feature per commit, with a clear message) together with the updated features.json and a Run log line in PROGRESS.md.
   Push the branch, and keep the PR description updated with the list of features finished in it.
5. Repeat. Before you stop, or when context runs low, rewrite the **Manager summary** and **Resume here** sections in
   PROGRESS.md, then commit and push.

## Style
- Follow DESIGN.md: dark liquid glass on black, high contrast (WCAG AA), original SVG art and the brand waves.
  If a screen looks like a generic template, it isn't done.
- All art is original. Never copy or imitate competitors' logos or artwork.
- Use plain, sentence-case UI text, with no exclamation marks or marketing fluff.
