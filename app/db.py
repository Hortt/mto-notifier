import logging
import os
import sqlite3

from app.models import Announcement, Character, Operation

log = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS characters (
    char_id      INTEGER PRIMARY KEY,
    slack_id     TEXT,
    in_sig       INTEGER NOT NULL DEFAULT 1,
    last_checked TEXT,
    last_error   TEXT,
    created_at   TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS seen_mtos (
    char_id    INTEGER NOT NULL,
    op_id      TEXT NOT NULL,
    type_name  TEXT NOT NULL,
    state      TEXT,
    notified   INTEGER NOT NULL DEFAULT 0,
    first_seen TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (char_id, op_id)
);
"""


class Store:
    def __init__(self, connection: sqlite3.Connection):
        self._db = connection

    @classmethod
    def open(cls, path: str) -> "Store":
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        connection = sqlite3.connect(path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA journal_mode=WAL")
        connection.executescript(SCHEMA)
        return cls(connection)

    # --- characters -------------------------------------------------------

    def sync_members(self, char_ids: list[int]) -> None:
        """Flags exactly these characters as SIG members. slack_id is never touched."""
        previous = {
            row["char_id"]
            for row in self._db.execute("SELECT char_id FROM characters WHERE in_sig = 1")
        }
        with self._db:
            self._db.execute("UPDATE characters SET in_sig = 0")
            self._db.executemany(
                "INSERT INTO characters (char_id, in_sig) VALUES (?, 1) "
                "ON CONFLICT(char_id) DO UPDATE SET in_sig = 1",
                [(char_id,) for char_id in char_ids],
            )
        current = set(char_ids)
        log.debug(
            "DB characters synced: %d active, joined=%s, left=%s",
            len(current), sorted(current - previous), sorted(previous - current),
        )

    def active_characters(self) -> list[Character]:
        rows = self._db.execute(
            "SELECT char_id, slack_id FROM characters WHERE in_sig = 1 ORDER BY char_id"
        ).fetchall()
        return [Character(row["char_id"], row["slack_id"]) for row in rows]

    def set_slack_id(self, char_id: int, slack_id: str | None) -> None:
        with self._db:
            self._db.execute(
                "INSERT INTO characters (char_id, slack_id, in_sig) VALUES (?, ?, 0) "
                "ON CONFLICT(char_id) DO UPDATE SET slack_id = excluded.slack_id",
                (char_id, slack_id),
            )
        log.debug("DB character %s: slack_id = %s", char_id, slack_id)

    def record_check(self, char_id: int, error: str | None = None) -> None:
        with self._db:
            self._db.execute(
                "UPDATE characters SET last_checked = datetime('now'), last_error = ? "
                "WHERE char_id = ?",
                (error, char_id),
            )
        log.debug("DB character %s: check recorded, last_error = %s", char_id, error)

    def operation_report(self) -> list[sqlite3.Row]:
        return self._db.execute(
            "SELECT char_id, op_id, type_name, state, notified, first_seen "
            "FROM seen_mtos ORDER BY char_id, op_id"
        ).fetchall()

    def character_report(self) -> list[sqlite3.Row]:
        return self._db.execute(
            "SELECT char_id, slack_id, in_sig, last_checked, last_error "
            "FROM characters ORDER BY char_id"
        ).fetchall()

    # --- operations -------------------------------------------------------

    def notified_operation_ids(self, char_id: int) -> set[str]:
        rows = self._db.execute(
            "SELECT op_id FROM seen_mtos WHERE char_id = ? AND notified = 1", (char_id,)
        ).fetchall()
        return {row["op_id"] for row in rows}

    def save_operation(self, operation: Operation) -> None:
        with self._db:
            self._db.execute(
                "INSERT INTO seen_mtos (char_id, op_id, type_name, state) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(char_id, op_id) DO UPDATE SET "
                "type_name = excluded.type_name, state = excluded.state",
                (operation.char_id, operation.op_id, operation.type_name, operation.state),
            )
        log.debug("DB operation saved: %s", operation)

    def mark_notified(self, announcements: list[Announcement]) -> None:
        with self._db:
            self._db.executemany(
                "UPDATE seen_mtos SET notified = 1 WHERE char_id = ? AND op_id = ?",
                [(a.char_id, a.op_id) for a in announcements],
            )
        log.debug("DB operations marked as notified: %s", [(a.char_id, a.op_id) for a in announcements])

    def forget_operations_except(self, char_id: int, active_op_ids: list[str]) -> None:
        placeholders = ",".join("?" * len(active_op_ids))
        with self._db:
            cursor = self._db.execute(
                f"DELETE FROM seen_mtos WHERE char_id = ? AND op_id NOT IN ({placeholders})",
                (char_id, *active_op_ids),
            )
        log.debug("DB operations of %s no longer active, removed: %d", char_id, cursor.rowcount)
