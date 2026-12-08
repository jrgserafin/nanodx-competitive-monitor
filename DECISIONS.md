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
