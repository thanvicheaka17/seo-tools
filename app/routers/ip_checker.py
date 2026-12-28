from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException

from app.dependencies.services import get_ip_checker_service
from app.services.ip_checker import IPCheckerService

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


@router.get("/ip")
def ip_health(ip: str | None = None, service: IPCheckerService = Depends(get_ip_checker_service)):
    if ip:
        return service.lookup([ip])
    return {"message": "IP Checker API is running"}


@router.get("/ip/check")
def get_ip_lookup(
    ip: str | None = None, service: IPCheckerService = Depends(get_ip_checker_service)
):
    if not ip:
        raise HTTPException(status_code=400, detail="Please provide an IP address.")
    return service.lookup([ip])


@router.post("/ip")
def get_ip(
    payload: Any = Body(default=None), service: IPCheckerService = Depends(get_ip_checker_service)
):
    ips = _normalize_ips(payload)
    if not ips:
        raise HTTPException(status_code=400, detail="Please provide at least one IP address.")
    return service.lookup(ips)
