import logging
import re

from app.db import Store
from app.models import Character
from app.neucore import Neucore, NeucoreAccessError

log = logging.getLogger(__name__)

STATUS_ACTIVE = "Active"

# Slack member IDs: "U" (or "W" for enterprise grid) followed by uppercase letters/digits.
SLACK_ID_PATTERN = re.compile(r"\b[UW][A-Z0-9]{8,}\b")


def extract_slack_id(raw_value: str | None) -> str | None:
    """Neucore's Slack plugin stores the ID with a prefix, e.g. "ID U0AQ43CDU4A"."""
    if not raw_value:
        return None
    match = SLACK_ID_PATTERN.search(str(raw_value))
    return match.group(0) if match else None


class SlackIdSync:
    """Copies Slack user IDs from Neucore service accounts into the local database."""

    def __init__(self, sig_id: str, neucore: Neucore, store: Store, service_name: str, id_field: str):
        self._sig_id = sig_id
        self._neucore = neucore
        self._store = store
        self._service_name = service_name
        self._id_field = id_field

    def run(self) -> None:
        self._store.sync_members(self._neucore.group_members(self._sig_id))
        for character in self._store.active_characters():
            self._sync_character(character)

    def _sync_character(self, character: Character) -> None:
        try:
            accounts = self._neucore.service_accounts(character.char_id)
        except NeucoreAccessError as error:
            log.warning("Character %s: %s", character.char_id, error)
            return

        slack_id = self._find_slack_id(accounts)
        if slack_id is None:
            # Keep an existing ID: Neucore also returns an empty list when a plugin fails.
            log.warning("Character %s: no active %s account found", character.char_id, self._service_name)
            return
        if slack_id != character.slack_id:
            self._store.set_slack_id(character.char_id, slack_id)
            log.info("Character %s: Slack ID set to %s", character.char_id, slack_id)

    def _find_slack_id(self, accounts: list[dict]) -> str | None:
        for account in accounts:
            if account.get("serviceName") != self._service_name:
                continue
            if account.get("status") != STATUS_ACTIVE:
                continue
            slack_id = extract_slack_id(account.get(self._id_field))
            if slack_id:
                return slack_id
        return None
