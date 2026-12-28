from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.core.config import RESERVED_PATHS
from app.dependencies.services import get_link_service
from app.dependencies.subscription import require_tool_access
from app.models import User
from app.schemas import (
    LinkClicksResponse,
    LinkDetailsResponse,
    LinkShortenerStatsResponse,
    ShortenLinkResponse,
    ShortLinkCreate,
    ShortLinkResponse,
    ShortLinkUpdate,
)
from app.services.links import LinkService, link_block_reason, link_to_dict, public_base_url
from app.templates.link_error import render_link_error_page
from app.utils.request_helpers import prefers_html
from app.utils.short_code import is_valid_short_code

router = APIRouter(tags=["LinkShortener"])


@router.post(
    "/shorten",
    response_model=ShortenLinkResponse,
    response_model_exclude_none=True,
)
def create_short_link(
    data: ShortLinkCreate,
    request: Request,
    service: LinkService = Depends(get_link_service),
    user: User = Depends(require_tool_access("links")),
):
    link = service.create_link(user, data.model_dump(exclude_unset=True))
    return link_to_dict(link, request)


@router.get("/all", response_model=list[ShortLinkResponse])
def list_short_links(
    request: Request,
    service: LinkService = Depends(get_link_service),
    user: User = Depends(require_tool_access("links")),
):
    return [link_to_dict(link, request) for link in service.list_links(user)]


@router.get("/stats", response_model=LinkShortenerStatsResponse)
def get_short_link_stats(
    short_code: str | None = None,
    service: LinkService = Depends(get_link_service),
    user: User = Depends(require_tool_access("links")),
):
    return service.summary(user, short_code)


@router.get("/stats/{short_code}", response_model=LinkDetailsResponse)
def get_short_link_details(
    short_code: str,
    request: Request,
    days: int = Query(30, ge=1, le=365, description="Days in clicks_by_date"),
    timezone: str = Query(
        "UTC", max_length=64, description="For clicks_by_hour_local, e.g. Asia/Phnom_Penh"
    ),
    service: LinkService = Depends(get_link_service),
    user: User = Depends(require_tool_access("links")),
):
    return service.details(short_code, user, request, days, timezone)


@router.get("/stats/{short_code}/clicks", response_model=LinkClicksResponse)
def get_short_link_clicks(
    short_code: str,
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
    service: LinkService = Depends(get_link_service),
    user: User = Depends(require_tool_access("links")),
):
    """Each click with its IP address, newest first."""
    return service.list_clicks(short_code, user, limit, offset)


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
def redirect_short_link(
    short_code: str, request: Request, service: LinkService = Depends(get_link_service)
):
    if short_code in RESERVED_PATHS or not is_valid_short_code(short_code):
        return _app_not_found_redirect(request)

    link = service.find_public_link(short_code)
    if not link:
        return _app_not_found_redirect(request)

    block_reason = link_block_reason(link)
    if block_reason:
        return _link_error_response(request, block_reason, short_code)

    # API clients (e.g. /docs) get JSON; only real visits redirect and count.
    if not prefers_html(request):
        return {"short_code": link.short_code, "original_url": link.original_url}

    destination = link.original_url
    service.record_click(link, request)

    return RedirectResponse(destination)


@router.patch("/{short_code}", response_model=ShortLinkResponse)
def update_short_link(
    short_code: str,
    data: ShortLinkUpdate,
    request: Request,
    service: LinkService = Depends(get_link_service),
    user: User = Depends(require_tool_access("links")),
):
    link = service.update_link(short_code, user, data.model_dump(exclude_unset=True))
    return link_to_dict(link, request)


@router.delete("/{short_code}")
def delete_short_link(
    short_code: str,
    service: LinkService = Depends(get_link_service),
    user: User = Depends(require_tool_access("links")),
):
    service.delete_link(short_code, user)
    return {"message": "Deleted successfully"}
