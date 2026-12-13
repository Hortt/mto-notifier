import requests

from app.models import Operation

ESI_BASE = "https://esi.evetech.net"
REQUEST_TIMEOUT_SECONDS = 15

MTO_TYPES = {
    12369: "Sansha Raiding Party",
    12368: "Drifter Muster Point",
    12367: "Rogue Drone Emergence",
}


class Esi:
    def __init__(self, compatibility_date: str):
        self._compatibility_date = compatibility_date

    def active_operation_ids(self, token: str, char_id: int) -> list[str]:
        response = self._get(f"/characters/{char_id}/mercenary-tactical-operations/", token)
        if response.status_code == 404:
            return []
        response.raise_for_status()
        return [str(op["id"]) for op in response.json().get("operations", [])]

    def operation(self, token: str, char_id: int, op_id: str) -> Operation | None:
        response = self._get(
            f"/characters/{char_id}/mercenary-tactical-operations/{op_id}/", token
        )
        if response.status_code != 200:
            return None
        return self._parse_operation(char_id, op_id, response.json())

    def _get(self, path: str, token: str) -> requests.Response:
        return requests.get(
            f"{ESI_BASE}{path}",
            headers={
                "Authorization": f"Bearer {token}",
                "X-Compatibility-Date": self._compatibility_date,
            },
            timeout=REQUEST_TIMEOUT_SECONDS,
        )

    @staticmethod
    def _parse_operation(char_id: int, op_id: str, details: dict) -> Operation:
        dungeon_type_id = details.get("dungeon_type_id")
        return Operation(
            char_id=char_id,
            op_id=op_id,
            type_name=MTO_TYPES.get(dungeon_type_id, f"Unknown MTO (ID: {dungeon_type_id})"),
            state=details.get("state", "unknown"),
        )
