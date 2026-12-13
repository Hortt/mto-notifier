import requests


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
        resp = self.session.get(
            f"{self.base_url}/app/v1/group-members/{group_id}", timeout=20
        )
        resp.raise_for_status()
        return [int(c) for c in resp.json()]

    def access_token(self, char_id: int) -> str:
        params = {"eveLoginName": self.eve_login} if self.eve_login else None
        resp = self.session.get(
            f"{self.base_url}/app/v1/esi/access-token/{char_id}",
            params=params,
            timeout=20,
        )
        if resp.status_code in (204, 403, 404):
            raise NoTokenError(f"HTTP {resp.status_code} from Neucore token endpoint")
        resp.raise_for_status()
        return resp.json()["token"]

    def service_accounts(self, char_id: int) -> list[dict]:
        """Service accounts (Slack, Discord, ...) of the player owning this character."""
        resp = self.session.get(
            f"{self.base_url}/app/v1/service-accounts/{char_id}", timeout=20
        )
        if resp.status_code == 404:
            return []
        if resp.status_code == 403:
            raise NeucoreAccessError(f"HTTP 403 for character {char_id}")
        resp.raise_for_status()
        return resp.json()
