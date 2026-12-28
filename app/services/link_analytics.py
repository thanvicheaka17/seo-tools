"""Statistics for one short link, worked out from its clicks. No database access here."""

from collections import Counter
from collections.abc import Iterable, Mapping
from datetime import timedelta, timezone, tzinfo
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

from sqlalchemy import Row

from app.models import Click
from app.utils.time import as_utc, utcnow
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


def utm_values(destination_url: str, params: Mapping[str, str]) -> dict[str, str | None]:
    """UTM tags on the short link (`params`) win over those on the destination."""
    destination = _query_values(destination_url)
    values = {}
    for field in UTM_FIELDS:
        value = params.get(field) or destination.get(field, [""])[0]
        values[field] = value.strip().lower()[:MAX_UTM_LENGTH] or None
    return values


def referrer_name(referer: str | None) -> str:
    if not referer:
        return "direct"
    try:
        host = (urlsplit(referer).hostname or "").removeprefix("www.")
    except ValueError:
        host = ""
    return REFERRER_ALIASES.get(host, host) or "direct"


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


def summarize_clicks(rows: list[Row], days: int, timezone_name: str) -> dict:
    clients = [parse_user_agent(row.user_agent) for row in rows]
    times = [as_utc(row.clicked_at) for row in rows]
    bots = sum(client.is_bot for client in clients)

    today = utcnow().date()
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
    countries = [row.country_code or "Unknown" for row in rows]

    return {
        "total_clicks": len(rows),
        # A visitor is one IP address and browser.
        "unique_clicks": len({(row.ip_address, row.user_agent) for row in rows}),
        "human_clicks": len(rows) - bots,
        "bot_clicks": bots,
        "qr_scans": sum(row.utm_medium == QR_MEDIUM for row in rows),
        "first_clicked_at": min(known_times, default=None),
        "last_clicked_at": max(known_times, default=None),
        "top_countries": _top(countries, "OTHER"),
        "clicks_by_country": dict(Counter(countries).most_common()),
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
    }


def click_to_dict(click: Click) -> dict:
    return {
        "id": click.id,
        "clicked_at": as_utc(click.clicked_at),
        "ip_address": click.ip_address,
        "country_code": click.country_code,
        "region": click.region,
        "city": click.city,
        **parse_user_agent(click.user_agent)._asdict(),
        "referrer": referrer_name(click.referer),
        "utm_source": click.utm_source,
        "utm_medium": click.utm_medium,
        "utm_campaign": click.utm_campaign,
        "user_agent": click.user_agent,
    }
