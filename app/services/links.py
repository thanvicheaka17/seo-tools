from collections import Counter
from urllib.parse import parse_qs, urlsplit

from fastapi import HTTPException, Request
from sqlalchemy.orm import Session

from app.core.config import API_ROOT_PATH, SHORT_LINK_BASE_URL
from app.models import ShortLink, User
from app.repositories.links import LinkRepository
from app.services.link_analytics import (
    QR_MEDIUM,
    click_to_dict,
    summarize_clicks,
    utm_values,
)
from app.services.roles import owner_filter
from app.utils.geo import get_click_location, get_client_ip
from app.utils.short_code import generate_short_code, is_valid_short_code
from app.utils.time import as_utc, utcnow

MAX_CODE_ATTEMPTS = 10


def public_base_url(request: Request) -> str:
    base = str(request.base_url).rstrip("/")
    if API_ROOT_PATH:
        suffix = f"/{API_ROOT_PATH}"
        if base.endswith(suffix):
            base = base[: -len(suffix)]
    return base


def build_short_url(request: Request, short_code: str) -> str:
    """Public short link at /{code}."""
    if SHORT_LINK_BASE_URL:
        return f"{SHORT_LINK_BASE_URL}/{short_code}"
    return f"{public_base_url(request)}/{short_code}"


def link_to_dict(link: ShortLink, request: Request) -> dict:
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


def link_block_reason(link: ShortLink) -> str | None:
    """Why visitors can't use the link, or None if they can."""
    if not link.is_active:
        return "deactivated"
    expires_at = as_utc(link.expires_at)
    if expires_at and expires_at <= utcnow():
        return "expired"
    return None


class LinkService:
    """Short links. Users manage their own, admins everyone's."""

    def __init__(self, db: Session):
        self.repository = LinkRepository(db)

    def list_links(self, user: User) -> list[ShortLink]:
        return self.repository.list_all(owner_filter(user))

    def get_link(self, short_code: str, user: User) -> ShortLink:
        link = self.repository.get_by_code(short_code, owner_filter(user))
        if not link:
            raise HTTPException(status_code=404, detail="Short link not found")
        return link

    def find_public_link(self, short_code: str) -> ShortLink | None:
        """For visitors, who don't log in."""
        return self.repository.get_by_code(short_code)

    def create_link(self, user: User, values: dict) -> ShortLink:
        return self.repository.save(
            ShortLink(user_id=user.id, short_code=self._new_short_code(), **values)
        )

    def _new_short_code(self) -> str:
        for _ in range(MAX_CODE_ATTEMPTS):
            short_code = generate_short_code()
            if not self.repository.code_exists(short_code):
                return short_code
        raise HTTPException(status_code=500, detail="Could not generate a unique short code")

    def update_link(self, short_code: str, user: User, changes: dict) -> ShortLink:
        """`changes` holds only the fields to change. Only `expires_at` can be emptied."""
        link = self.get_link(short_code, user)
        for name, value in changes.items():
            if value is not None or name == "expires_at":
                setattr(link, name, value)
        return self.repository.save(link)

    def delete_link(self, short_code: str, user: User) -> None:
        self.repository.delete(self.get_link(short_code, user))

    def record_click(self, link: ShortLink, request: Request) -> None:
        ip_address = get_client_ip(request)
        location = get_click_location(request, ip_address)
        self.repository.add_click(
            link,
            ip_address=ip_address,
            country_code=location.country_code,
            region=location.region,
            city=location.city,
            user_agent=request.headers.get("user-agent"),
            referer=request.headers.get("referer"),
            **utm_values(link.original_url, request.query_params),
        )

    def summary(self, user: User, short_code: str | None = None) -> dict:
        """Totals over the user's links, or over one of them."""
        links = [self.get_link(short_code, user)] if short_code else self.list_links(user)
        states = Counter(link_block_reason(link) for link in links)
        countries = Counter(
            click.country_code or "Unknown" for link in links for click in link.click_events
        )
        return {
            "total_links": len(links),
            "total_clicks": sum(link.clicks for link in links),
            "active_links": states[None],
            "inactive_links": states["deactivated"],
            "expired_links": states["expired"],
            "clicks_by_country": [
                {"country_code": country, "count": count}
                for country, count in countries.most_common()
            ],
        }

    def details(
        self, short_code: str, user: User, request: Request, days: int, timezone_name: str
    ) -> dict:
        link = self.get_link(short_code, user)
        return {
            "code": link.short_code,
            "short_url": build_short_url(request, link.short_code),
            "destination_url": link.original_url,
            "created_at": as_utc(link.created_at),
            "stats": summarize_clicks(self.repository.click_rows(link.id), days, timezone_name),
        }

    def list_clicks(self, short_code: str, user: User, limit: int, offset: int) -> dict:
        link = self.get_link(short_code, user)
        clicks, total = self.repository.list_clicks(link.id, limit, offset)
        return {"total": total, "items": [click_to_dict(click) for click in clicks]}

    def tag_qr_destination(self, destination: str, request: Request) -> str:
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
        if not self.repository.code_exists(code):
            return destination
        query = f"{parts.query}&" if parts.query else ""
        return parts._replace(query=f"{query}utm_medium={QR_MEDIUM}").geturl()
