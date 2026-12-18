from collections import Counter

from app.models import Announcement


def format_message(announcements: list[Announcement]) -> str:
    """One line per Slack user, listing all of their available operations."""
    lines = [
        _format_line(slack_id, type_names)
        for slack_id, type_names in _group_by_person(announcements).items()
    ]
    return "\n".join(lines)


def _group_by_person(announcements: list[Announcement]) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = {}
    for announcement in announcements:
        grouped.setdefault(announcement.slack_id, []).append(announcement.type_name)
    return grouped


def _format_line(slack_id: str, type_names: list[str]) -> str:
    verb = "is" if len(type_names) == 1 else "are"
    return f"<@{slack_id}> New {_describe(type_names)} {verb} available"


def _describe(type_names: list[str]) -> str:
    counts = Counter(type_names)
    return ", ".join(name if count == 1 else f"{name} ×{count}" for name, count in counts.items())
