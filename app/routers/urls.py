from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.dependencies.subscription import require_tool_access
from app.config import RESERVED_PATHS
from app.services.ownership import get_url_for_user, list_urls_for_user
from app.services.url_service import (
    build_short_url,
    build_stats_item,
    build_stats_summary,
    build_url_item,
    get_link_block_reason,
    public_base_url,
)
from app.templates.link_error import render_link_error_page
from app.utils.request_helpers import prefers_html
from app.utils.geo import get_geo_info
from app.utils.short_code import create_unique_short_code
from database import get_db
from models import Click, Url, User
from schemas import StatsResponse, UrlCreate, UrlResponse, UrlShortenResponse, UrlUpdate

router = APIRouter(tags=["UrlShortener"])


@router.post(
    "/shorten",
    response_model=UrlShortenResponse,
    response_model_exclude_none=True,
)
def shorten_url(
    data: UrlCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_tool_access("links")),
):
    short_code = create_unique_short_code(db)

    url = Url(
        user_id=user.id,
        original_url=data.original_url,
        short_code=short_code,
    )

    if "is_active" in data.model_fields_set:
        url.is_active = data.is_active

    if "expires_at" in data.model_fields_set:
        url.expires_at = data.expires_at

    db.add(url)
    db.commit()
    db.refresh(url)

    return {
        "id": url.id,
        "short_code": url.short_code,
        "short_url": build_short_url(request, url.short_code),
        "created_at": url.created_at,
        "updated_at": url.updated_at,
        "expires_at": url.expires_at,
        "is_active": url.is_active,
    }


@router.get("/all", response_model=list[UrlResponse])
def get_all_urls(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_tool_access("links")),
):
    urls = list_urls_for_user(db, user)
    return [build_url_item(url, request) for url in urls]


@router.get("/stats", response_model=StatsResponse)
def get_stats(
    request: Request,
    short_code: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_tool_access("links")),
):
    if short_code:
        urls = [get_url_for_user(db, short_code, user)]
    else:
        urls = list_urls_for_user(db, user)

    links = [build_stats_item(url, request) for url in urls]
    return build_stats_summary(links)


def _link_error_response(request: Request, reason: str, short_code: str | None = None):
    if prefers_html(request):
        home_url = public_base_url(request) + "/"
        html, status = render_link_error_page(reason, short_code=short_code, home_url=home_url)
        return HTMLResponse(content=html, status_code=status)

    messages = {
        "deactivated": (403, "This link has been deactivated"),
        "expired": (410, "This link has expired"),
        "not_found": (404, "URL not found"),
    }
    status, detail = messages.get(reason, messages["not_found"])
    raise HTTPException(status_code=status, detail=detail)


@router.get("/{short_code}", name="redirect")
def redirect_url(short_code: str, request: Request, db: Session = Depends(get_db)):
    if short_code in RESERVED_PATHS:
        return _link_error_response(request, "not_found", short_code)

    url = db.query(Url).filter(Url.short_code == short_code).first()
    if not url:
        return _link_error_response(request, "not_found", short_code)

    block_reason = get_link_block_reason(url)
    if block_reason:
        return _link_error_response(request, block_reason, short_code)

    url.clicks += 1

    country_code, region = get_geo_info(request)
    db.add(Click(
        url_id=url.id,
        country_code=country_code,
        region=region,
        user_agent=request.headers.get("user-agent"),
        referer=request.headers.get("referer"),
    ))
    db.commit()

    return RedirectResponse(url.original_url)


@router.patch("/{short_code}", response_model=UrlResponse)
def update_url(
    short_code: str,
    data: UrlUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_tool_access("links")),
):
    url = get_url_for_user(db, short_code, user)

    if "is_active" in data.model_fields_set and data.is_active is not None:
        url.is_active = data.is_active
    if "expires_at" in data.model_fields_set:
        url.expires_at = data.expires_at

    db.commit()
    db.refresh(url)

    return build_url_item(url, request)


@router.delete("/{short_code}")
def delete_url(
    short_code: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_tool_access("links")),
):
    url = get_url_for_user(db, short_code, user)

    db.delete(url)
    db.commit()

    return {"message": "Deleted successfully"}
