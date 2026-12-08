# Company login for nanodx.app (Cloudflare Pages + Access)

Goal: only approved NanoDx emails and invited board members can open the dashboard. This guide is for George.
It takes about 30 minutes. Nothing here changes the live site until step 9.

You will need: the account that manages the nanodx.app domain, a free Cloudflare account, and admin rights on the GitHub repo.
Never paste a token or password into chat or into the repo. Tokens go only into GitHub secrets (step 5).

## 1. Create the Cloudflare account
1. Go to dash.cloudflare.com and choose **Sign up**. Use a shared NanoDx admin email, not a personal one, and turn on two-step login.
2. The free plan is enough for Pages and for Access with up to 50 users.

## 2. Create the Pages project (direct upload)
1. In Cloudflare choose **Workers & Pages**, then **Create**, then the **Pages** tab, then **Upload assets**.
2. Name the project exactly `nanodx-competitive-monitor` (the workflow uses this name).
3. Upload any small file to finish creating it. The workflow replaces it on the next run.

## 3. Find your account ID
In **Workers & Pages**, the right-hand column of the overview shows **Account ID**. Copy it for step 5.

## 4. Create an API token
1. Click your profile icon, then **My Profile**, **API Tokens**, **Create Token**, **Create Custom Token**.
2. Name: `nanodx-pages-deploy`. Permission: **Account**, **Cloudflare Pages**, **Edit**. Account resources: your account only.
3. Create the token and copy it once. Keep it in your password manager.

## 5. Add the two GitHub secrets
1. In the GitHub repo choose **Settings**, **Secrets and variables**, **Actions**, **New repository secret**.
2. Add `CLOUDFLARE_ACCOUNT_ID` (step 3) and `CLOUDFLARE_API_TOKEN` (step 4).
3. Run the workflow from the **Actions** tab (**Competitive monitor**, **Run workflow**, mode `collect`). The `cloudflare` job should turn green and the site appears at `nanodx-competitive-monitor.pages.dev`. Until both secrets exist the job is skipped on purpose.

## 6. Turn on Cloudflare Access (the login)
1. In Cloudflare choose **Zero Trust**. If asked, pick a team name and the free plan.
2. Go to **Access**, **Applications**, **Add an application**, **Self-hosted**.
3. Application name: `NanoDx Competitive Monitor`. Add a public hostname for your Pages domain (`nanodx-competitive-monitor.pages.dev`, and `*.nanodx-competitive-monitor.pages.dev` so preview links are covered too).
4. Identity provider: **One-time PIN** is simplest (a code is emailed to the person). Add Google or Microsoft later if wanted.

## 7. Choose who may enter
Add a **policy** named `NanoDx and board`, action **Allow**, with two rules:
- **Include**, **Emails ending in**, then the NanoDx email domain.
- **Include**, **Emails**, then the individual board member emails, one per line.

Keep this list only in Cloudflare. Never write the invite list into this repo, which is public until step 10.
To add or remove a person later, edit this policy; no code change is needed.

## 8. Point nanodx.app at Cloudflare
1. In the Pages project choose **Custom domains**, **Set up a custom domain**, enter `nanodx.app`, and follow the DNS prompt (it adds a CNAME).
2. Add `nanodx.app` as another hostname on the Access application from step 6.
3. Wait until the domain shows **Active**.

## 9. Test before switching anyone over
1. Open `https://nanodx.app` in a private window. You should see a Cloudflare sign-in asking for an email.
2. Enter an allowed email and the code that arrives. The dashboard should load.
3. Try an email that is not on the list. It must be refused.
4. GitHub Pages stays live until you decide to switch, so nothing breaks while you test.

## 10. Make the repo private (only after step 9 passes)
1. GitHub repo, **Settings**, scroll to **Danger Zone**, **Change visibility**, **Make private**.
2. GitHub Pages stops serving a private repo on the free plan. That is expected. The Cloudflare site continues.
3. Re-check that the workflow still runs: **Actions**, **Run workflow**.
4. In **Settings**, **Pages**, set the source to none, so the old public address is gone.

## Undo
Delete the Access application (step 6) to remove the login, or remove the two secrets to stop the Cloudflare deploy. The GitHub Pages deploy is untouched until step 10.
