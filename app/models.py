from dataclasses import dataclass

STATE_AVAILABLE = "Available"


@dataclass(frozen=True)
class Character:
    char_id: int
    slack_id: str | None = None

    @property
    def mention(self) -> str:
        if self.slack_id:
            return f"<@{self.slack_id}>"
        return f"Character {self.char_id}"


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
    text: str
