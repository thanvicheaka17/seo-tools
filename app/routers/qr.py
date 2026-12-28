import os

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, RedirectResponse

from app.dependencies.services import get_qr_service
from app.dependencies.subscription import require_tool_access
from app.models import QRCode, User
from app.schemas import QRAnalyticsResponse, QRResponse
from app.services.qr import QRService, normalize_url, resolve_image_path
from app.utils.request_helpers import prefers_html

router = APIRouter(prefix="/qr", tags=["QRGenerator"])


def _qr_file_response(qr: QRCode) -> FileResponse:
    path = resolve_image_path(qr.image_path)
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="QR image file not found")
    return FileResponse(path, media_type="image/png")


@router.post("", response_model=QRResponse, include_in_schema=False)  # a page in the browser
@router.post("/all", response_model=QRResponse)
async def create_qr(
    request: Request,
    content: str = Form(...),
    fill_color: str = Form("black"),
    back_color: str = Form("white"),
    logo: UploadFile | None = File(None),
    service: QRService = Depends(get_qr_service),
    user: User = Depends(require_tool_access("qr")),
):
    try:
        return service.create_code(
            user,
            content,
            request,
            fill_color=fill_color,
            back_color=back_color,
            logo=(logo.filename, await logo.read()) if logo and logo.filename else None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("", response_model=list[QRResponse], include_in_schema=False)  # a page in the browser
@router.get("/all", response_model=list[QRResponse])
def get_all_qr_codes(
    service: QRService = Depends(get_qr_service),
    user: User = Depends(require_tool_access("qr")),
):
    return service.list_codes(user)


@router.get("/{qr_id}/image")
def get_qr_image(
    qr_id: int,
    service: QRService = Depends(get_qr_service),
    user: User = Depends(require_tool_access("qr")),
):
    """Return QR PNG for in-app preview (does not increment download counter)."""
    qr = service.get_code(qr_id, user)
    return _qr_file_response(qr)


@router.get("/{qr_id}/download")
def download_qr(
    qr_id: int,
    request: Request,
    service: QRService = Depends(get_qr_service),
    user: User = Depends(require_tool_access("qr")),
):
    qr = service.get_code(qr_id, user)
    service.record_event(qr, request, download=True)
    return _qr_file_response(qr)


@router.delete("/{qr_id}")
def delete_qr(
    qr_id: int,
    service: QRService = Depends(get_qr_service),
    user: User = Depends(require_tool_access("qr")),
):
    service.delete_code(qr_id, user)
    return {"message": "Deleted successfully"}


@router.get("/{qr_id}/analytics", response_model=list[QRAnalyticsResponse])
def get_qr_analytics(
    qr_id: int,
    service: QRService = Depends(get_qr_service),
    user: User = Depends(require_tool_access("qr")),
):
    return service.list_events(qr_id, user)


@router.get(
    "/{code}",
    summary="Redirect scan to destination",
    description=(
        "Used when someone scans a QR code. Set **preview=true** to test without a redirect."
    ),
)
def redirect_qr(
    code: str,
    request: Request,
    preview: bool = Query(
        False,
        description="Return JSON instead of redirecting (for Swagger/API testing)",
    ),
    service: QRService = Depends(get_qr_service),
):
    try:
        qr_id = int(code)
    except ValueError:
        raise HTTPException(status_code=404, detail="QR not found")

    qr = service.get_public_code(qr_id)

    destination = normalize_url(qr.content)

    # API clients (e.g. /docs) get JSON; only real scans redirect and count.
    if not preview and not prefers_html(request):
        return {"id": qr.id, "destination": destination}

    service.record_event(qr, request)

    if preview:
        return {
            "id": qr.id,
            "destination": destination,
            "message": "Preview only - real scans redirect to destination",
        }

    return RedirectResponse(destination, status_code=307)
