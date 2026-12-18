from dataclasses import dataclass

STATE_AVAILABLE = "Available"


@dataclass(frozen=True)
class Character:
    char_id: int
    slack_id: str | None = None


@dataclass(frozen=True)
class Operation:
    char_id: int
    op_id: str
    type_name: str
    state: str

    @property
    def is_available(self) -> bool:
        return self.state == STATE_AVAILABLE


@dataclass(frozen=True)
class Announcement:
    char_id: int
    op_id: str
    slack_id: str
    type_name: str
