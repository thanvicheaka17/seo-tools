from __future__ import annotations

from typing import Any

import requests
from fastapi import APIRouter, Body, HTTPException

router = APIRouter(tags=["IP Checker"])


def _normalize_ips(payload: Any) -> list[str]:
    if payload is None:
        return []

    if isinstance(payload, list):
        items = payload
    elif isinstance(payload, dict):
        items = payload.get("ips") or payload.get("addresses") or []
    else:
        items = [payload]

    if not isinstance(items, list):
        raise HTTPException(status_code=400, detail="Expected a list of IP addresses.")

    normalized: list[str] = []
    for item in items:
        if item is None:
            continue
        value = str(item).strip()
        if value:
            normalized.append(value)
    return normalized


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


@router.get("/ip")
def ip_health(ip: str | None = None):
    if ip:
        return get_ip_by_value(ip)
    return {"message": "IP Checker API is running"}


@router.get("/ip/check")
def get_ip_lookup(ip: str | None = None):
    if not ip:
        raise HTTPException(status_code=400, detail="Please provide an IP address.")
    return get_ip_by_value(ip)


def get_ip_by_value(address: str) -> dict[str, Any]:
    try:
        response = requests.get(f"https://ipwho.is/{address}", timeout=10)
        response.raise_for_status()
        data = response.json()
        return {
            "count": 1,
            "results": [_clean_ipwho_payload(address, data)],
        }
    except Exception as exc:  # pragma: no cover - simple API fallthrough
        return {
            "count": 1,
            "results": [
                {
                    "ip": address,
                    "success": False,
                    "error": str(exc),
                }
            ],
        }


@router.post("/ip")
def get_ip(payload: Any = Body(default=None)):
    ips = _normalize_ips(payload)
    if not ips:
        raise HTTPException(status_code=400, detail="Please provide at least one IP address.")

    results: list[dict[str, Any]] = []
    for address in ips:
        try:
            response = requests.get(f"https://ipwho.is/{address}", timeout=10)
            response.raise_for_status()
            data = response.json()
            results.append(_clean_ipwho_payload(address, data))
        except Exception as exc:  # pragma: no cover - simple API fallthrough
            results.append(
                {
                    "ip": address,
                    "success": False,
                    "error": str(exc),
                }
            )

    return {
        "count": len(results),
        "results": results,
    }
