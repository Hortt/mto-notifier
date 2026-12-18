import logging

import requests

log = logging.getLogger(__name__)

REQUEST_TIMEOUT_SECONDS = 20


class NoTokenError(Exception):
    """Neucore has no usable ESI token for this character."""


class NeucoreAccessError(Exception):
    """Neucore refused the request (missing app role, or player outside the app's access groups)."""


class Neucore:
    def __init__(self, base_url: str, app_token: str, eve_login: str | None = None):
        self.base_url = base_url.rstrip("/")
        self.eve_login = eve_login or None
        self.session = requests.Session()
        self.session.headers["Authorization"] = f"Bearer {app_token}"

    def group_members(self, group_id: str) -> list[int]:
        response = self._get(f"/app/v1/group-members/{group_id}")
        response.raise_for_status()
        member_ids = [int(char_id) for char_id in response.json()]
        log.debug("Neucore group %s members: %s", group_id, member_ids)
        return member_ids

    def access_token(self, char_id: int) -> str:
        params = {"eveLoginName": self.eve_login} if self.eve_login else None
        response = self._get(f"/app/v1/esi/access-token/{char_id}", params)
        if response.status_code in (204, 403, 404):
            raise NoTokenError(f"HTTP {response.status_code} from Neucore token endpoint")
        response.raise_for_status()
        data = response.json()
        log.debug(
            "Neucore access token for %s: scopes=%s expires=%s (token value is never logged)",
            char_id, data.get("scopes"), data.get("expires"),
        )
        return data["token"]

    def service_accounts(self, char_id: int) -> list[dict]:
        """Service accounts (Slack, Discord, ...) of the player owning this character."""
        response = self._get(f"/app/v1/service-accounts/{char_id}")
        if response.status_code == 404:
            return []
        if response.status_code == 403:
            raise NeucoreAccessError(f"HTTP 403 for character {char_id}")
        response.raise_for_status()
        accounts = response.json()
        log.debug(
            "Neucore service accounts of %s: %s",
            char_id,
            [{key: a.get(key) for key in ("serviceName", "status", "username", "name")} for a in accounts],
        )
        return accounts

    def _get(self, path: str, params: dict | None = None) -> requests.Response:
        response = self.session.get(
            f"{self.base_url}{path}", params=params, timeout=REQUEST_TIMEOUT_SECONDS
        )
        log.debug("Neucore GET %s params=%s -> HTTP %s", path, params, response.status_code)
        return response
