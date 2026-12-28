from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.core.config import RESERVED_PATHS
from app.db.session import get_db
from app.dependencies.subscription import require_tool_access
from app.models import ShortLink, User
from app.schemas import (
    LinkClicksResponse,
    LinkDetailsResponse,
    LinkShortenerStatsResponse,
    ShortenLinkResponse,
    ShortLinkCreate,
    ShortLinkResponse,
    ShortLinkUpdate,
)
from app.services.link_analytics import build_link_details, list_link_clicks, record_click
from app.services.links import (
    build_short_link_item,
    build_short_link_stats_item,
    build_short_link_stats_summary,
    build_short_url,
    get_link_block_reason,
    public_base_url,
)
from app.services.ownership import get_short_link_for_user, list_short_links_for_user
from app.templates.link_error import render_link_error_page
from app.utils.request_helpers import prefers_html
from app.utils.short_code import create_unique_short_code, is_valid_short_code

router = APIRouter(tags=["LinkShortener"])


@router.post(
    "/shorten",
    response_model=ShortenLinkResponse,
    response_model_exclude_none=True,
)
def create_short_link(
    data: ShortLinkCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_tool_access("links")),
):
    short_code = create_unique_short_code(db)

    link = ShortLink(
        user_id=user.id,
        original_url=data.original_url,
        short_code=short_code,
    )

    if "is_active" in data.model_fields_set:
        link.is_active = data.is_active

    if "expires_at" in data.model_fields_set:
        link.expires_at = data.expires_at

    db.add(link)
    db.commit()
    db.refresh(link)

    return {
        "id": link.id,
        "short_code": link.short_code,
        "short_url": build_short_url(request, link.short_code),
        "created_at": link.created_at,
        "updated_at": link.updated_at,
        "expires_at": link.expires_at,
        "is_active": link.is_active,
    }


@router.get("/all", response_model=list[ShortLinkResponse])
def list_short_links(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_tool_access("links")),
):
    links = list_short_links_for_user(db, user)
    return [build_short_link_item(link, request) for link in links]


@router.get("/stats", response_model=LinkShortenerStatsResponse)
def get_short_link_stats(
    request: Request,
    short_code: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_tool_access("links")),
):
    if short_code:
        links = [get_short_link_for_user(db, short_code, user)]
    else:
        links = list_short_links_for_user(db, user)

    items = [build_short_link_stats_item(link, request) for link in links]
    return build_short_link_stats_summary(items)


@router.get("/stats/{short_code}", response_model=LinkDetailsResponse)
def get_short_link_details(
    short_code: str,
    request: Request,
    days: int = Query(30, ge=1, le=365, description="Days in clicks_by_date"),
    timezone: str = Query(
        "UTC", max_length=64, description="For clicks_by_hour_local, e.g. Asia/Phnom_Penh"
    ),
    db: Session = Depends(get_db),
    user: User = Depends(require_tool_access("links")),
):
    link = get_short_link_for_user(db, short_code, user)
    return build_link_details(db, link, request, days, timezone)


@router.get("/stats/{short_code}/clicks", response_model=LinkClicksResponse)
def get_short_link_clicks(
    short_code: str,
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(require_tool_access("links")),
):
    """Each click with its IP address, newest first."""
    link = get_short_link_for_user(db, short_code, user)
    return list_link_clicks(db, link, limit, offset)


def _app_not_found_redirect(request: Request):
    if not prefers_html(request):
        raise HTTPException(status_code=404, detail="Short link not found")
    return RedirectResponse(url=f"{public_base_url(request)}/not-found", status_code=302)


def _link_error_response(request: Request, reason: str, short_code: str | None = None):
    if prefers_html(request):
        home_url = public_base_url(request) + "/"
        html, status = render_link_error_page(reason, short_code=short_code, home_url=home_url)
        return HTMLResponse(content=html, status_code=status)

    messages = {
        "deactivated": (403, "This link has been deactivated"),
        "expired": (410, "This link has expired"),
        "not_found": (404, "Short link not found"),
    }
    status, detail = messages.get(reason, messages["not_found"])
    raise HTTPException(status_code=status, detail=detail)


@router.get("/{short_code}", name="redirect")
def redirect_short_link(short_code: str, request: Request, db: Session = Depends(get_db)):
    if short_code in RESERVED_PATHS or not is_valid_short_code(short_code):
        return _app_not_found_redirect(request)

    link = db.query(ShortLink).filter(ShortLink.short_code == short_code).first()
    if not link:
        return _app_not_found_redirect(request)

    block_reason = get_link_block_reason(link)
    if block_reason:
        return _link_error_response(request, block_reason, short_code)

    # API clients (e.g. /docs) get JSON; only real visits redirect and count.
    if not prefers_html(request):
        return {"short_code": link.short_code, "original_url": link.original_url}

    destination = link.original_url
    record_click(db, link, request)
    db.commit()

    return RedirectResponse(destination)


@router.patch("/{short_code}", response_model=ShortLinkResponse)
def update_short_link(
    short_code: str,
    data: ShortLinkUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_tool_access("links")),
):
    link = get_short_link_for_user(db, short_code, user)

    if "original_url" in data.model_fields_set and data.original_url is not None:
        link.original_url = data.original_url
    if "is_active" in data.model_fields_set and data.is_active is not None:
        link.is_active = data.is_active
    if "expires_at" in data.model_fields_set:
        link.expires_at = data.expires_at

    db.commit()
    db.refresh(link)

    return build_short_link_item(link, request)


@router.delete("/{short_code}")
def delete_short_link(
    short_code: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_tool_access("links")),
):
    link = get_short_link_for_user(db, short_code, user)

    db.delete(link)
    db.commit()

    return {"message": "Deleted successfully"}
