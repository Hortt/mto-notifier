import os
from dataclasses import dataclass

DEFAULT_DB_PATH = "/data/mto.db"
DEFAULT_NEUCORE_API_URL = "https://account.bravecollective.com/api"
DEFAULT_ESI_COMPATIBILITY_DATE = "2026-08-18"


class ConfigError(Exception):
    pass


def database_path() -> str:
    return os.environ.get("DB_PATH", DEFAULT_DB_PATH)


def _require(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise ConfigError(f"Missing required environment variable: {name}")
    return value


@dataclass(frozen=True)
class MonitorSettings:
    neucore_api_url: str
    neucore_app_token: str
    neucore_eve_login: str | None
    sig_id: str
    esi_compatibility_date: str
    slack_webhook_url: str | None

    @classmethod
    def from_env(cls) -> "MonitorSettings":
        return cls(
            neucore_api_url=os.environ.get("NEUCORE_API_URL", DEFAULT_NEUCORE_API_URL),
            neucore_app_token=_require("NEUCORE_APP_TOKEN"),
            neucore_eve_login=os.environ.get("NEUCORE_EVE_LOGIN") or None,
            sig_id=_require("SIG_ID"),
            esi_compatibility_date=os.environ.get(
                "ESI_COMPATIBILITY_DATE", DEFAULT_ESI_COMPATIBILITY_DATE
            ),
            slack_webhook_url=os.environ.get("SLACK_WEBHOOK_URL") or None,
        )

    def require_slack_webhook_url(self) -> str:
        if not self.slack_webhook_url:
            raise ConfigError("Missing required environment variable: SLACK_WEBHOOK_URL")
        return self.slack_webhook_url


@dataclass(frozen=True)
class SlackSyncSettings:
    neucore_api_url: str
    neucore_app_token: str
    sig_id: str
    service_name: str
    id_field: str

    @classmethod
    def from_env(cls) -> "SlackSyncSettings":
        return cls(
            neucore_api_url=os.environ.get("NEUCORE_API_URL", DEFAULT_NEUCORE_API_URL),
            neucore_app_token=_require("NEUCORE_APP_TOKEN"),
            sig_id=_require("SIG_ID"),
            service_name=os.environ.get("SLACK_SERVICE_NAME") or "Slack",
            id_field=os.environ.get("SLACK_ID_FIELD", "username"),
        )
