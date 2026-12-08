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
