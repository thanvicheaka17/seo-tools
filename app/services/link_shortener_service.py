from datetime import datetime, timezone

from fastapi import HTTPException, Request

from app.config import API_ROOT_PATH, SHORT_LINK_BASE_URL
from models import ShortLink


def public_base_url(request: Request) -> str:
    base = str(request.base_url).rstrip("/")
    if API_ROOT_PATH:
        suffix = f"/{API_ROOT_PATH}"
        if base.endswith(suffix):
            base = base[: -len(suffix)]
    return base


def build_short_url(request: Request, short_code: str) -> str:
    """Public short link at /{code} - not under /api."""
    if SHORT_LINK_BASE_URL:
        return f"{SHORT_LINK_BASE_URL}/{short_code}"
    return f"{public_base_url(request)}/{short_code}"


def build_short_link_item(link: ShortLink, request: Request) -> dict:
    return {
        "id": link.id,
        "original_url": link.original_url,
        "short_code": link.short_code,
        "short_url": build_short_url(request, link.short_code),
        "clicks": link.clicks,
        "created_at": link.created_at,
        "updated_at": link.updated_at,
        "expires_at": link.expires_at,
        "is_active": link.is_active,
    }


def is_short_link_expired(link: ShortLink) -> bool:
    if not link.expires_at:
        return False

    expires_at = link.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    return expires_at <= datetime.now(timezone.utc)


def build_short_link_stats_item(link: ShortLink, request: Request) -> dict:
    return {
        **build_short_link_item(link, request),
        "is_expired": is_short_link_expired(link),
        "click_events": link.click_events,
    }


def build_short_link_stats_summary(items: list[dict]) -> dict:
    total_clicks = 0
    active_links = 0
    inactive_links = 0
    expired_links = 0
    country_counts: dict[str, int] = {}

    for item in items:
        total_clicks += item["clicks"]
        if not item["is_active"]:
            inactive_links += 1
        elif item["is_expired"]:
            expired_links += 1
        else:
            active_links += 1

        for click in item["click_events"]:
            country = click.country_code or "Unknown"
            country_counts[country] = country_counts.get(country, 0) + 1

    clicks_by_country = [
        {"country_code": country, "count": count}
        for country, count in sorted(country_counts.items(), key=lambda item: item[1], reverse=True)
    ]

    return {
        "total_links": len(items),
        "total_clicks": total_clicks,
        "active_links": active_links,
        "inactive_links": inactive_links,
        "expired_links": expired_links,
        "clicks_by_country": clicks_by_country,
    }


def get_link_block_reason(link: ShortLink) -> str | None:
    if not link.is_active:
        return "deactivated"
    if is_short_link_expired(link):
        return "expired"
    return None


def ensure_short_link_available(link: ShortLink) -> None:
    reason = get_link_block_reason(link)
    if reason == "deactivated":
        raise HTTPException(status_code=403, detail="This link has been deactivated")
    if reason == "expired":
        raise HTTPException(status_code=410, detail="This link has expired")
