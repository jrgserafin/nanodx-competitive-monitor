# Private calendar feed (.ics)

The monitor can publish the dated events it has collected (trial completion dates, Federal Register dates, conferences listed under `events:` in competitors.yaml) as a calendar you subscribe to in Outlook, Google Calendar or Apple Calendar.

## How the privacy works
- The feed lives at a **random, unguessable address**: `https://nanodx.app/cal/<token>.ics`.
- The token is a repository secret named `ICS_TOKEN`. It is never written to the repository, never printed in logs and never included in the build artifact.
- This is **security by a secret address, not a login**. Anyone who has the full address can read the feed. What the feed holds is public-source data with links, but treat the address like a password anyway: share it only with people who should have it.
- Search engines are told to stay out (`/robots.txt` disallows `/cal/`).

## Set it up (about 3 minutes)
1. Make a token. In a terminal: `python -c "import secrets; print(secrets.token_urlsafe(24))"` (at least 24 characters; letters, digits, `-` and `_` only).
2. GitHub repository, Settings, Secrets and variables, Actions, New repository secret. Name: `ICS_TOKEN`. Value: the token.
3. Run the monitor workflow once (Actions, Competitive monitor, Run workflow). The log says "Calendar feed written with N event(s) (address withheld)".
4. Subscribe by URL (not "import"), so the calendar refreshes by itself:
   - Google Calendar: Other calendars, From URL.
   - Outlook: Add calendar, Subscribe from web.
   - Apple Calendar: File, New Calendar Subscription.
   Paste `https://nanodx.app/cal/<your token>.ics`.

## Rotate it
Change the `ICS_TOKEN` secret and run the workflow again. The old address stops existing on the next deploy; subscribers need the new one.

## What is in it
Whole-day events only. Each has the company, the title, the source, the date as the source states it and the link. A changed date updates the same entry (stable UID). Events that have ended are dropped. With no `ICS_TOKEN` set, nothing is written and nothing else changes.

## Where it is served
The GitHub Pages site only. The Cloudflare copy (docs/ACCESS.md) is kept free of the calendar file on purpose, because that copy goes through a downloadable build artifact and the address must not leave the GitHub secret.
