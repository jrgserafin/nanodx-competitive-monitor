# Security notes

Scope: this repository, the monitor workflow and the published site (https://nanodx.app). It holds public-source data only.

## What is public and what is not
- The repository and the site are public. Everything in `data/` and `_site/` is built from public sources (news, FDA, ClinicalTrials.gov, PubMed, SEC, job boards).
- **Never public while `publish_strategy` is false:** threat levels and AI reasons. They go by email only. The feeds (feed.xml, feed.json) and the .ics calendar carry public item data only.
- **Never uploaded:** private notes, watchlist and saved views. They live in each browser's localStorage.

## Secrets
Only GitHub repository secrets, referenced as `${{ secrets.NAME }}` in the workflows: GMAIL_USER, GMAIL_APP_PASSWORD, DIGEST_RECIPIENTS, ALERT_RECIPIENTS, ANTHROPIC_API_KEY, PATENTSVIEW_API_KEY, SEC_CONTACT, OPENFDA_API_KEY, NCBI_API_KEY, COMPANY_CONTEXT, ICS_TOKEN, SLACK_WEBHOOK_URL, CLOUDFLARE_API_TOKEN, CLOUDFLARE_ACCOUNT_ID (several are optional; see README).
- No secret value is in the repository, the built site, the logs or a workflow artifact. `tests/test_security.py` scans every tracked file and every file of `_site/` for GitHub, Anthropic/OpenAI, AWS, Google, Slack and Cloudflare tokens, Slack webhooks, private keys and long literals assigned to key/secret/password names, and checks that no `.env` or key file is tracked. The scanner is itself tested against planted fakes.
- The calendar address (ICS_TOKEN) and the Slack webhook are never printed; the calendar file is left out of the downloadable site artifact (docs/CALENDAR.md).
- To rotate any secret: change it in Settings, Secrets and variables, Actions, then run the monitor workflow once.

## Browser protections (CSP)
`build-site` adds a Content-Security-Policy to the page and writes `_site/_headers` with the same policy:
- scripts: only this page's own inline scripts, listed by SHA-256 hash, plus same-origin files. No `'unsafe-inline'` and no `'unsafe-eval'` for scripts; the page has no inline event handlers and no `javascript:` links.
- styles: same-origin, Google Fonts CSS and inline styles (`'unsafe-inline'`, because the page uses inline style attributes; this is the one relaxation).
- connections: same-origin and https://api.github.com (the optional refresh button); images: same-origin and data:; fonts: fonts.gstatic.com; no plugins (`object-src 'none'`), no `<base>`, no form posts.
- `_headers` also sets frame-ancestors 'none', nosniff, a strict referrer policy and a permissions policy. GitHub Pages ignores `_headers` and cannot set response headers, so on GitHub Pages the meta tag is the protection and framing is stopped by the page's own frame-busting script; the Cloudflare copy (docs/ACCESS.md) gets the full set.
- `tests/test_security.py` loads the real site under the policy, clicks every tab, fails on any violation, and proves an inline script that is not in the hash list is blocked.

## Dependencies
Runtime: requests, PyYAML, beautifulsoup4 (requirements.txt). Audited with pip-audit (pip-audit 2.10.1) against the PyPI advisory data:

| Date | Command | Result |
|---|---|---|
| 2026-12-11 | `pip-audit -r requirements.txt` | No known vulnerabilities found |

CI re-runs the audit on every pull request (job `audit` in the Tests workflow) and fails on a known vulnerability. The workflows pin actions to major versions (checkout v5, setup-python v6, upload-artifact v4).

## Outbound requests
The collector sends a descriptive User-Agent, respects robots.txt where it fetches pages, and the SEC requests carry SEC_CONTACT as the contact address.

## Reporting a problem
Tell George Serafin Jr. directly. Do not open a public issue that contains a secret; rotate the secret first.
