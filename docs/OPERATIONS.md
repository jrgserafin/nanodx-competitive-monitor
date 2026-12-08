# Operations runbook

For the person who keeps the monitor running. Everything here is done in the browser on GitHub unless it says otherwise. Never paste a secret into chat, an issue, or a file in this repository.

## Add a competitor

1. Open `competitors.yaml` on GitHub and click the pencil icon.
2. Copy an existing block under `competitors:` and change it. Only `name` is required. The most useful fields are:
   - `category`: start it with `Direct ·` or `Indirect ·` (for example `Direct · TBI blood test (lab)`). The word **Direct** decides which companies appear in the threat table of the weekly one-pager and in the Direct filter on the dashboard.
   - `website` and `watch_pages` (newsroom or product pages to watch), `news_queries` (Google News searches, use quotes for exact names).
   - `fda_applicant`, `trials_sponsor`, `pubmed_query`, `sec_ticker`, `jobs` for the source types that apply. The comment block at the top of the file explains every field.
3. Commit. The next run picks it up. To see it sooner, go to **Actions → Competitive monitor → Run workflow**, set `mode` to `collect`, and set `only` to the new company name.
4. The company gets an emblem automatically. It comes from the category and the name, so no image is needed.
5. A company that keeps showing up as "emerging" can be removed from that list with `emerging: ignore:` or by adding it as an `aliases:` entry on the matching competitor.

## Rotate a token or key

Rotate on a calendar reminder, or at once if a value may have been seen by someone who should not have it. Create the new value first, update it where it is used, check it works, and only then delete the old one.

| What | Where it is stored | How to rotate |
|---|---|---|
| Gmail app password (`GMAIL_APP_PASSWORD`) | Repository secret | Google Account → Security → App passwords: create a new one, replace the secret, delete the old app password |
| Anthropic key (`ANTHROPIC_API_KEY`) | Repository secret | console.anthropic.com → API keys: create, replace the secret, delete the old key |
| PatentsView, OpenFDA, NCBI keys (`PATENTSVIEW_API_KEY`, `OPENFDA_API_KEY`, `NCBI_API_KEY`) | Repository secrets | Request a new key from the provider, replace the secret |
| Cloudflare token (`CLOUDFLARE_API_TOKEN`) | Repository secret | Cloudflare dashboard → My Profile → API Tokens: roll the token, replace the secret (see `docs/ACCESS.md`) |
| GitHub token used by cron-job.org | Only inside cron-job.org | Create a new fine-grained token as in `docs/SCHEDULER.md` step 1, paste it into each cron-job.org job, then delete the old token on GitHub |

Replace a repository secret in **Settings → Secrets and variables → Actions**, open the secret, **Update**. Then check: **Actions → Competitive monitor → Run workflow** with `mode` = `digest` and `send_email` unticked. A green run means the new value works. If a key is wrong, the matching feature shows as **Off** on the Help tab instead of breaking the run.

## Handle a health issue

The monitor opens one GitHub issue titled **Monitor health: attention needed** (label `monitor-health`) when a run fails, or when a source has failed three days in a row. It updates that issue instead of opening new ones, and closes it when everything recovers. The dashboard also shows a red banner when no run has finished for more than about 30 hours on a weekday.

1. Open the issue and read the list of sources and how many days each has been failing.
2. Open the **Help** tab on the dashboard, expand **Source status**, and read the error text. A source that is only *waiting for a key or setup* is skipped, not failing, and does not count.
3. Typical causes and fixes:
   - A company website changed its address: fix or remove the entry under `watch_pages` in `competitors.yaml`.
   - An API key expired or was rotated: update the secret as above.
   - A public site is down for a few days: nothing to do, the issue closes when it comes back.
   - The whole run failed: open the run under **Actions**, read the first red step. A failed test step means a code change broke something; do not merge until it is fixed.
4. After fixing, run the workflow once by hand (`mode` = `collect`). The issue closes by itself on the next healthy run.

## Change who gets the email

1. **Settings → Secrets and variables → Actions**.
2. Update `DIGEST_RECIPIENTS` (daily digest and Monday weekly review) and, if used, `ALERT_RECIPIENTS` (instant alerts; it falls back to `DIGEST_RECIPIENTS`). Use a comma-separated list. Recipients receive the email as Bcc.
3. To check without waiting for the morning, run the workflow by hand with `mode` = `digest` and `send_email` ticked. A manual run may resend the day's digest; scheduled runs never send a second digest on the same Eastern day.

## Other routine tasks

- **Cost limits for the AI features:** `settings:` in `competitors.yaml` has `ai_cap_run_usd` and `ai_cap_month_usd`. A call is skipped once the run or month would pass the limit, and the run log shows the spend.
- **Strategy text in the repository:** keep `publish_strategy: false` while the repository is public. Threat levels, AI briefs and battlecard strategy are then emailed only.
- **Private hosting:** `docs/ACCESS.md` moves the dashboard behind a login on Cloudflare Pages.
- **Exact schedule:** `docs/SCHEDULER.md` sets up cron-job.org so the digest arrives on time.
- **Before merging a change:** the **Tests** workflow runs on every branch and pull request. Do not merge on red.
