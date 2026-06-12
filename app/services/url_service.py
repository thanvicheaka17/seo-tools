from datetime import datetime, timezone

from fastapi import HTTPException, Request

from models import Url


def build_short_url(request: Request, short_code: str) -> str:
    return str(request.url_for("redirect", short_code=short_code))


def build_url_item(url: Url, request: Request) -> dict:
    return {
        "id": url.id,
        "original_url": url.original_url,
        "short_code": url.short_code,
        "short_url": build_short_url(request, url.short_code),
        "clicks": url.clicks,
        "created_at": url.created_at,
        "updated_at": url.updated_at,
        "expires_at": url.expires_at,
        "is_active": url.is_active,
    }


def is_url_expired(url: Url) -> bool:
    if not url.expires_at:
        return False

    expires_at = url.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    return expires_at <= datetime.now(timezone.utc)


def build_stats_item(url: Url, request: Request) -> dict:
    return {
        **build_url_item(url, request),
        "is_expired": is_url_expired(url),
        "click_events": url.click_events,
    }


def build_stats_summary(items: list[dict]) -> dict:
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


def ensure_url_available(url: Url) -> None:
    if not url.is_active:
        raise HTTPException(status_code=403, detail="This link has been deactivated")

    if is_url_expired(url):
        raise HTTPException(status_code=410, detail="This link has expired")
