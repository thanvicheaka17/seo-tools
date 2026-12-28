from typing import Any

import requests


class IPCheckerService:
    """Looks addresses up at ipwho.is. It has no database table, so no repository."""

    def lookup(self, addresses: list[str]) -> dict[str, Any]:
        results = [self._lookup_one(address) for address in addresses]
        return {"count": len(results), "results": results}

    def _lookup_one(self, address: str) -> dict[str, Any]:
        try:
            response = requests.get(f"https://ipwho.is/{address}", timeout=10)
            response.raise_for_status()
            return _clean_ipwho_payload(address, response.json())
        except Exception as exc:  # one failed address must not lose the others
            return {"ip": address, "success": False, "error": str(exc)}


def _clean_ipwho_payload(address: str, payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        return {
            "ip": address,
            "success": False,
            "error": "Unexpected response from IP lookup service.",
        }

    location = payload.get("timezone") or {}
    if isinstance(location, dict):
        timezone_name = location.get("id") or location.get("name")
    else:
        timezone_name = location

    return {
        "ip": payload.get("ip") or address,
        "success": payload.get("success", True),
        "type": payload.get("type"),
        "country": payload.get("country"),
        "country_code": payload.get("country_code"),
        "flag": payload.get("flag"),
        "region": payload.get("region"),
        "city": payload.get("city"),
        "continent": payload.get("continent"),
        "latitude": payload.get("latitude"),
        "longitude": payload.get("longitude"),
        "timezone": timezone_name,
        "org": payload.get("org"),
        "isp": payload.get("connection", {}).get("isp")
        if isinstance(payload.get("connection"), dict)
        else payload.get("isp"),
        "error": payload.get("message") or payload.get("error"),
    }
