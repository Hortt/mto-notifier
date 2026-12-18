# mto-notifier

One-shot Slack notifier for MTO availability. Pulls SIG members and ESI access tokens
from Neucore, checks each character's MTOs on ESI, and posts to a Slack webhook.
State lives in SQLite on the `/data` volume.

## Setup

1. `cp .env.example .env` and fill it in (never commit `.env`).
2. `docker compose build`
3. Try it: `docker compose run --rm notifier run --dry-run`
   (verbose: logs every API response, DB write and decision, and dumps the DB tables at the end.
   Tokens and the webhook URL are never logged. Use `run -v` for the same detail on a real run.)
4. Real run: `docker compose run --rm notifier`

## Slack IDs

Slack user IDs are read from the Neucore service accounts of each SIG member
(`GET /app/v1/service-accounts/{characterId}`, app role `app-services`):

    docker compose run --rm notifier sync-slack
    docker compose run --rm notifier list

The Slack account is the one whose `serviceName` is `SLACK_SERVICE_NAME` (default `Slack`)
and whose status is `Active`. The ID is taken from `SLACK_ID_FIELD` (default `username`), where
Neucore stores it as `ID U0123ABCD`; the `ID ` prefix is stripped. An existing ID is never cleared if Neucore returns
no account. Characters without a Slack ID are skipped (shown as `no Slack ID` in `list`)
and are announced once an ID is known, if the operation is still available.

## Cron (on the Docker host)

    */5 * * * * cd /opt/mto-notifier && docker compose run --rm -T notifier >> /var/log/mto-notifier.log 2>&1
    15 * * * * cd /opt/mto-notifier && docker compose run --rm -T notifier sync-slack >> /var/log/mto-notifier.log 2>&1

Overlapping runs are prevented by a lock file next to the DB.

## Behaviour

- All announcements of one run go into a single Slack message, one line per person.
- An MTO is notified once, when its ESI state is `Available`. A failed Slack post is retried next run.
- Operations that disappear from ESI are pruned from the DB.
- Characters without a usable Neucore token are skipped and recorded in `last_error`.
- Members leaving the SIG are flagged `in_sig=0` but keep their `slack_id`.
