# BLOCKERS

Things only George can do. Claude Code: add a line here instead of stopping, mark the affected feature `blocked`
in features.json, and move on to the next feature. Never ask for secret values; name the secret only.

## Open
- [ ] **Protect main**: add a ruleset requiring a pull request to merge, with GitHub Actions allowed to bypass it (the workflow commits data to main).
- [ ] **Email secrets**: GMAIL_USER, GMAIL_APP_PASSWORD, DIGEST_RECIPIENTS (optional: ALERT_RECIPIENTS). Affects A6 and D8 live checks.
- [ ] **AI secrets**: ANTHROPIC_API_KEY, and COMPANY_CONTEXT (drafted by the conductor from George's PowerPoint). Affects A5.
- [ ] **Data secrets**: SEC_CONTACT (an email for SEC's fair-access policy); optional: PATENTSVIEW_API_KEY, OPENFDA_API_KEY, NCBI_API_KEY.
- [ ] **Live AI check**: once ANTHROPIC_API_KEY is added, run `python monitor.py ai-smoke --show` locally once and confirm the cost line (R6 is tested with a mocked API only).
- [ ] **Company login**: once S1 is done, create a Cloudflare account and follow docs/ACCESS.md; give the board invite list in Cloudflare only.
- [ ] **External scheduler**: once A1 is done, follow docs/SCHEDULER.md.

## Resolved
_(move items here with the date)_
- [x] **Claude GitHub app**: not needed. Claude pushes with George's own GitHub login. Resolved 2026-12-07.

## C4: ICS_TOKEN secret needed for the calendar feed
The code, tests and docs (docs/CALENDAR.md) are done. The feed is only written when the repository secret `ICS_TOKEN` exists, because the secret address is the protection. George: create the secret as described in docs/CALENDAR.md. Until then the site simply has no calendar file.

## C5: SLACK_WEBHOOK_URL secret (optional)
The webhook sender and its tests are done (docs/FEEDS.md). It only runs when George creates the Slack incoming webhook and stores it as the `SLACK_WEBHOOK_URL` repository secret. Not needed for the feeds.
