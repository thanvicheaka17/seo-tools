"""Recording clicks on a short link, and the statistics for one link."""

from collections import Counter
from collections.abc import Iterable
from datetime import datetime, timedelta, timezone, tzinfo
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

from fastapi import Request
from sqlalchemy.orm import Session

from app.models import Click, ShortLink
from app.services.links import build_short_url
from app.utils.geo import get_click_location, get_client_ip
from app.utils.short_code import is_valid_short_code
from app.utils.user_agent import parse_user_agent

TOP_LIMIT = 10
MAX_UTM_LENGTH = 100
UTM_FIELDS = ("utm_source", "utm_medium", "utm_campaign")
QR_MEDIUM = "qr"  # QR codes of short links carry ?utm_medium=qr

# Different hosts of the same site, as they appear in the Referer header.
REFERRER_ALIASES = {
    "l.facebook.com": "facebook.com",
    "lm.facebook.com": "facebook.com",
    "m.facebook.com": "facebook.com",
    "l.instagram.com": "instagram.com",
    "t.co": "x.com",
    "twitter.com": "x.com",
    "telegram.me": "t.me",
    "web.telegram.org": "t.me",
    "org.telegram.messenger": "t.me",  # android-app://org.telegram.messenger/
}


def _query_values(url: str) -> dict[str, list[str]]:
    try:
        return parse_qs(urlsplit(url).query)
    except ValueError:
        return {}


def _utm_values(link: ShortLink, request: Request) -> dict[str, str | None]:
    """UTM tags on the short link win over those on the destination."""
    destination = _query_values(link.original_url)
    values = {}
    for field in UTM_FIELDS:
        value = request.query_params.get(field) or destination.get(field, [""])[0]
        values[field] = value.strip().lower()[:MAX_UTM_LENGTH] or None
    return values


def record_click(db: Session, link: ShortLink, request: Request) -> None:
    """Add the click to the session; the caller commits."""
    ip_address = get_client_ip(request)
    location = get_click_location(request, ip_address)
    link.clicks = ShortLink.clicks + 1  # in SQL, so simultaneous clicks all count
    db.add(
        Click(
            short_link_id=link.id,
            ip_address=ip_address,
            country_code=location.country_code,
            region=location.region,
            city=location.city,
            user_agent=request.headers.get("user-agent"),
            referer=request.headers.get("referer"),
            **_utm_values(link, request),
        )
    )


def tag_qr_destination(db: Session, destination: str, request: Request) -> str:
    """Mark one of our own short links as a QR scan; other URLs are unchanged."""
    try:
        parts = urlsplit(destination)
    except ValueError:
        return destination
    code = parts.path.strip("/")
    if not is_valid_short_code(code) or "utm_medium" in parse_qs(parts.query):
        return destination
    if parts.netloc.lower() != urlsplit(build_short_url(request, code)).netloc.lower():
        return destination
    if not db.query(ShortLink.id).filter(ShortLink.short_code == code).first():
        return destination
    query = f"{parts.query}&" if parts.query else ""
    return parts._replace(query=f"{query}utm_medium={QR_MEDIUM}").geturl()


def referrer_name(referer: str | None) -> str:
    if not referer:
        return "direct"
    try:
        host = (urlsplit(referer).hostname or "").removeprefix("www.")
    except ValueError:
        host = ""
    return REFERRER_ALIASES.get(host, host) or "direct"


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    # SQLite returns UTC without a timezone.
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _zone(name: str) -> tuple[str, tzinfo]:
    """UTC for names this server doesn't know; the response says which one was used."""
    try:
        return name, ZoneInfo(name)
    except (KeyError, ValueError, OSError):
        return "UTC", timezone.utc


def _top(values: Iterable[str | None], other: str | None = None) -> dict[str, int]:
    """Largest first. With `other`, the rest are added up under that name."""
    counts = Counter(value for value in values if value)
    ranked = counts.most_common(TOP_LIMIT)
    rest = counts.total() - sum(count for _, count in ranked)
    if other and rest:
        ranked.append((other, rest))
    return dict(ranked)


def build_link_details(
    db: Session, link: ShortLink, request: Request, days: int, timezone_name: str = "UTC"
) -> dict:
    rows = (
        db.query(
            Click.ip_address,
            Click.country_code,
            Click.city,
            Click.user_agent,
            Click.referer,
            Click.utm_source,
            Click.utm_medium,
            Click.utm_campaign,
            Click.clicked_at,
        )
        .filter(Click.short_link_id == link.id)
        .all()
    )
    clients = [parse_user_agent(row.user_agent) for row in rows]
    times = [_as_utc(row.clicked_at) for row in rows]
    bots = sum(client.is_bot for client in clients)

    today = datetime.now(timezone.utc).date()
    daily_total: Counter = Counter()
    daily_visitors: dict = {}
    hours: Counter = Counter()
    zone_name, zone = _zone(timezone_name)
    local_hours: Counter = Counter()
    for row, clicked_at in zip(rows, times):
        if clicked_at is None:
            continue
        day = clicked_at.date()
        daily_total[day] += 1
        daily_visitors.setdefault(day, set()).add((row.ip_address, row.user_agent))
        hours[clicked_at.hour] += 1
        local_hours[clicked_at.astimezone(zone).hour] += 1
    dates = [today - timedelta(days=offset) for offset in range(days - 1, -1, -1)]
    known_times = [value for value in times if value]

    return {
        "code": link.short_code,
        "short_url": build_short_url(request, link.short_code),
        "destination_url": link.original_url,
        "created_at": _as_utc(link.created_at),
        "stats": {
            "total_clicks": len(rows),
            # A visitor is one IP address and browser.
            "unique_clicks": len({(row.ip_address, row.user_agent) for row in rows}),
            "human_clicks": len(rows) - bots,
            "bot_clicks": bots,
            "qr_scans": sum(row.utm_medium == QR_MEDIUM for row in rows),
            "first_clicked_at": min(known_times, default=None),
            "last_clicked_at": max(known_times, default=None),
            "top_countries": _top((row.country_code or "Unknown" for row in rows), "OTHER"),
            "top_cities": _top(row.city for row in rows),
            "devices": _top(client.device for client in clients),
            "os": _top(client.os for client in clients),
            "browsers": _top((client.browser for client in clients), "Other"),
            "referrers": _top((referrer_name(row.referer) for row in rows), "other"),
            "utm_breakdown": {
                "sources": _top(row.utm_source for row in rows),
                "mediums": _top(row.utm_medium for row in rows),
                "campaigns": _top(row.utm_campaign for row in rows),
            },
            "clicks_by_date": [
                {
                    "date": day,
                    "total": daily_total[day],
                    "unique": len(daily_visitors.get(day, ())),
                }
                for day in dates
            ],
            "clicks_by_hour_utc": {f"{hour:02d}": hours[hour] for hour in range(24)},
            "timezone": zone_name,
            "clicks_by_hour_local": {f"{hour:02d}": local_hours[hour] for hour in range(24)},
        },
    }


def list_link_clicks(db: Session, link: ShortLink, limit: int, offset: int) -> dict:
    """Newest first."""
    query = db.query(Click).filter(Click.short_link_id == link.id)
    items = []
    for click in query.order_by(Click.id.desc()).offset(offset).limit(limit):
        client = parse_user_agent(click.user_agent)
        items.append(
            {
                "id": click.id,
                "clicked_at": _as_utc(click.clicked_at),
                "ip_address": click.ip_address,
                "country_code": click.country_code,
                "region": click.region,
                "city": click.city,
                **client._asdict(),
                "referrer": referrer_name(click.referer),
                "utm_source": click.utm_source,
                "utm_medium": click.utm_medium,
                "utm_campaign": click.utm_campaign,
                "user_agent": click.user_agent,
            }
        )
    return {"total": query.count(), "items": items}
