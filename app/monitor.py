import logging

from app.db import Store
from app.esi import Esi
from app.models import Announcement, Character, Operation
from app.neucore import Neucore, NoTokenError

log = logging.getLogger(__name__)


class SigMonitor:
    """Announces newly available MTOs for every member of a SIG."""

    def __init__(self, sig_id: str, neucore: Neucore, esi: Esi, store: Store, notifier):
        self._sig_id = sig_id
        self._neucore = neucore
        self._esi = esi
        self._store = store
        self._notifier = notifier

    def run(self) -> None:
        self._refresh_members()
        announcements = self._collect_announcements()
        self._deliver(announcements)

    # --- members ----------------------------------------------------------

    def _refresh_members(self) -> None:
        member_ids = self._neucore.group_members(self._sig_id)
        self._store.sync_members(member_ids)
        log.info("SIG %s has %d members", self._sig_id, len(member_ids))

    # --- collecting -------------------------------------------------------

    def _collect_announcements(self) -> list[Announcement]:
        announcements: list[Announcement] = []
        for character in self._store.active_characters():
            announcements.extend(self._check_character(character))
        return announcements

    def _check_character(self, character: Character) -> list[Announcement]:
        """Never raises: one broken character must not stop the others."""
        try:
            announcements = self._announcements_for(character)
        except NoTokenError as error:
            log.warning("Character %s has no usable token: %s", character.char_id, error)
            self._store.record_check(character.char_id, f"no token: {error}")
            return []
        except Exception as error:
            log.error("Character %s failed: %s", character.char_id, error, exc_info=True)
            self._store.record_check(character.char_id, str(error)[:500])
            return []
        self._store.record_check(character.char_id)
        return announcements

    def _announcements_for(self, character: Character) -> list[Announcement]:
        token = self._neucore.access_token(character.char_id)
        active_ids = self._esi.active_operation_ids(token, character.char_id)
        self._store.forget_operations_except(character.char_id, active_ids)

        operations = self._load_unannounced_operations(token, character.char_id, active_ids)
        return [self._announce(character, op) for op in operations if op.is_available]

    def _load_unannounced_operations(
        self, token: str, char_id: int, active_ids: list[str]
    ) -> list[Operation]:
        announced = self._store.notified_operation_ids(char_id)
        unannounced_ids = [op_id for op_id in active_ids if op_id not in announced]
        loaded = (self._load_operation(token, char_id, op_id) for op_id in unannounced_ids)
        return [operation for operation in loaded if operation is not None]

    def _load_operation(self, token: str, char_id: int, op_id: str) -> Operation | None:
        operation = self._esi.operation(token, char_id, op_id)
        if operation is None:
            log.error("Could not fetch details for MTO %s (character %s)", op_id, char_id)
            return None
        self._store.save_operation(operation)
        return operation

    @staticmethod
    def _announce(character: Character, operation: Operation) -> Announcement:
        return Announcement(
            char_id=character.char_id,
            op_id=operation.op_id,
            text=f"{character.mention} New {operation.type_name} is available",
        )

    # --- delivering -------------------------------------------------------

    def _deliver(self, announcements: list[Announcement]) -> None:
        if not announcements:
            log.info("Nothing to announce.")
            return
        message = "\n".join(announcement.text for announcement in announcements)
        if self._notifier.send(message):
            self._store.mark_notified(announcements)
