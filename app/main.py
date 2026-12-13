import argparse
import logging
import os
import sys

import requests

from app.config import ConfigError, MonitorSettings, SlackSyncSettings, database_path
from app.db import Store
from app.esi import Esi
from app.monitor import SigMonitor
from app.neucore import Neucore
from app.notifiers import DryRunNotifier, SlackWebhookNotifier
from app.runlock import AlreadyRunningError, exclusive_run
from app.slack_sync import SlackIdSync

log = logging.getLogger("mto")


# --- commands ---------------------------------------------------------------


def run_command(args: argparse.Namespace) -> int:
    settings = MonitorSettings.from_env()
    monitor = SigMonitor(
        sig_id=settings.sig_id,
        neucore=Neucore(
            settings.neucore_api_url, settings.neucore_app_token, settings.neucore_eve_login
        ),
        esi=Esi(settings.esi_compatibility_date),
        store=Store.open(database_path()),
        notifier=build_notifier(settings, args.dry_run),
    )
    try:
        with exclusive_run(database_path() + ".lock"):
            monitor.run()
    except AlreadyRunningError:
        log.warning("Another run is still in progress; exiting.")
    except requests.RequestException as error:
        log.error("Neucore request failed: %s", error)
        return 1
    return 0


def sync_slack_command(_args: argparse.Namespace) -> int:
    settings = SlackSyncSettings.from_env()
    sync = SlackIdSync(
        sig_id=settings.sig_id,
        neucore=Neucore(settings.neucore_api_url, settings.neucore_app_token),
        store=Store.open(database_path()),
        service_name=settings.service_name,
        id_field=settings.id_field,
    )
    try:
        sync.run()
    except requests.RequestException as error:
        log.error("Neucore request failed: %s", error)
        return 1
    return 0


def list_command(_args: argparse.Namespace) -> int:
    for row in Store.open(database_path()).character_report():
        print(
            f"{row['char_id']:>12}  slack={row['slack_id'] or '-':<14} "
            f"sig={row['in_sig']}  checked={row['last_checked'] or '-'}  "
            f"err={row['last_error'] or '-'}"
        )
    return 0


# --- helpers ----------------------------------------------------------------


def build_notifier(settings: MonitorSettings, dry_run: bool):
    if dry_run:
        return DryRunNotifier()
    return SlackWebhookNotifier(settings.require_slack_webhook_url())


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mto-notifier")
    commands = parser.add_subparsers(dest="command")

    run = commands.add_parser("run", help="check all SIG members once and notify (default)")
    run.add_argument("--dry-run", action="store_true", help="print instead of posting")
    run.set_defaults(handler=run_command)

    sync_slack = commands.add_parser(
        "sync-slack", help="fetch Slack user IDs from Neucore service accounts"
    )
    sync_slack.set_defaults(handler=sync_slack_command)

    listing = commands.add_parser("list", help="show characters and their Slack IDs")
    listing.set_defaults(handler=list_command)

    return parser


def configure_logging() -> None:
    logging.basicConfig(
        level=os.environ.get("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
    )


def main() -> None:
    configure_logging()
    parser = build_parser()
    args = parser.parse_args(sys.argv[1:] or ["run"])
    if not hasattr(args, "handler"):
        parser.print_help()
        sys.exit(2)
    try:
        sys.exit(args.handler(args))
    except ConfigError as error:
        sys.exit(str(error))
