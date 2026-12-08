# On-time schedule with cron-job.org

GitHub's own cron is often 10 to 60 minutes late and can skip runs. This guide adds an external scheduler that
calls the repo at exact times. The built-in cron stays as a backup, and the app never emails a second digest on the
same Eastern day, so both can run safely.

It takes about 20 minutes. Never paste the token into chat or into the repo. It goes only into cron-job.org.

## 1. Create a fine-grained GitHub token
1. GitHub, your profile picture, **Settings**, **Developer settings**, **Personal access tokens**, **Fine-grained tokens**, **Generate new token**.
2. Name: `cron-job-dispatch`. Expiration: 1 year (put a reminder in your calendar).
3. Repository access: **Only select repositories**, then pick this repo.
4. Repository permissions: **Contents: Read and write** (this is what GitHub requires to send a repository dispatch). Leave everything else as No access.
5. Generate, then copy the token once.

## 2. Create a free cron-job.org account
Go to cron-job.org and sign up. Set the account time zone to **America/New_York**.

## 3. Create the digest job
1. **Create cronjob**. Title: `NanoDx digest`.
2. URL: `https://api.github.com/repos/OWNER/REPO/dispatches` (replace OWNER/REPO with this repository's owner and name).
3. Schedule: Monday to Friday at 07:00 (New York time).
4. **Advanced**: request method **POST**.
5. Headers (add each):
   - `Accept`: `application/vnd.github+json`
   - `Authorization`: `Bearer ` followed by the token from step 1
   - `X-GitHub-Api-Version`: `2022-11-28`
   - `Content-Type`: `application/json`
6. Request body: `{"event_type":"digest"}`
7. Save. A successful call answers with status 204 (no content).

## 4. Create the alerts job
Repeat step 3 with title `NanoDx alerts`, body `{"event_type":"alerts"}`, and times Monday to Friday at 11:00, 15:00 and 19:00 (New York time).

## 5. Check that it works
1. In cron-job.org open the job and choose **Test run**. The result should say 204.
2. In the GitHub repo, **Actions** shows a new **Competitive monitor** run started by `repository_dispatch`.
3. If the digest run reports "was already emailed today; skipping", that is correct: the guard works.

## What each piece does
- `digest` runs collect, alerts and the daily digest (and the weekly review on Mondays).
- `alerts` runs collect and the alert check only.
- The workflow's cron lines remain as a backup. If both fire, the second digest is skipped.
- A manual run from the **Actions** tab may resend a digest on purpose.

## Undo
Pause or delete the two jobs in cron-job.org, and delete the token in GitHub. Nothing else changes.
