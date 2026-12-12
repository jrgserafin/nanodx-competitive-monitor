# Feeds and Slack alerts

## Public feed of high-signal items
Every site build writes two files next to the dashboard:
- `https://nanodx.app/feed.xml` (RSS 2.0)
- `https://nanodx.app/feed.json` (JSON Feed 1.1)

Contents: the newest 50 flagged items from the last 60 days. Each entry has the company, the title, the source, the date, the keywords that flagged it, and a link to the original reporting. It is the same public data the dashboard shows. Threat levels and AI analysis are never in the feed. Add the address to any feed reader (Feedly, Outlook RSS, Slack `/feed subscribe`).

## Optional Slack webhook
If the repository secret `SLACK_WEBHOOK_URL` exists, each batch of new instant alerts is also posted to that Slack channel. With no secret, nothing is sent and nothing else changes.
1. In Slack, create an Incoming Webhook for the channel (api.slack.com/messaging/webhooks) and copy its address (it starts with `https://hooks.slack.com/`).
2. GitHub repository, Settings, Secrets and variables, Actions, New repository secret: name `SLACK_WEBHOOK_URL`, value the address.
3. The next instant alert is posted. The address is never printed in logs; an address that is not a Slack webhook is refused.

The message holds only public item data (title, company, source, link, flagged keywords). To rotate, make a new webhook and replace the secret.
