import os

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.subscription import require_tool_access
from app.models import QRAnalytics, QRCode, User
from app.schemas import QRAnalyticsResponse, QRResponse
from app.services.link_analytics import tag_qr_destination
from app.services.ownership import get_qr_for_user, list_qr_codes_for_user
from app.services.qr import (
    generate_qr,
    get_qr_or_404,
    normalize_url,
    record_qr_event,
    resolve_image_path,
    save_logo,
)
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
    db: Session = Depends(get_db),
    user: User = Depends(require_tool_access("qr")),
):
    logo_path = None

    if logo and logo.filename:
        logo_path = save_logo(logo.filename, await logo.read())

    destination = normalize_url(content)

    try:
        image_path = generate_qr(
            tag_qr_destination(db, destination, request),
            fill_color,
            back_color,
            logo_path,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    qr = QRCode(user_id=user.id, content=destination, image_path=image_path)
    db.add(qr)
    db.commit()
    db.refresh(qr)

    return qr


@router.get("", response_model=list[QRResponse], include_in_schema=False)  # a page in the browser
@router.get("/all", response_model=list[QRResponse])
def get_all_qr_codes(
    db: Session = Depends(get_db),
    user: User = Depends(require_tool_access("qr")),
):
    return list_qr_codes_for_user(db, user)


@router.get("/{qr_id}/image")
def get_qr_image(
    qr_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_tool_access("qr")),
):
    """Return QR PNG for in-app preview (does not increment download counter)."""
    qr = get_qr_for_user(db, qr_id, user)
    return _qr_file_response(qr)


@router.get("/{qr_id}/download")
def download_qr(
    qr_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_tool_access("qr")),
):
    qr = get_qr_for_user(db, qr_id, user)

    record_qr_event(db, qr, request)
    qr.downloads += 1
    db.commit()

    return _qr_file_response(qr)


@router.delete("/{qr_id}")
def delete_qr(
    qr_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_tool_access("qr")),
):
    qr = get_qr_for_user(db, qr_id, user)

    db.delete(qr)
    db.commit()

    return {"message": "Deleted successfully"}


@router.get("/{qr_id}/analytics", response_model=list[QRAnalyticsResponse])
def get_qr_analytics(
    qr_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_tool_access("qr")),
):
    get_qr_for_user(db, qr_id, user)
    return db.query(QRAnalytics).filter(QRAnalytics.qr_id == qr_id).all()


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
    db: Session = Depends(get_db),
):
    try:
        qr_id = int(code)
    except ValueError:
        raise HTTPException(status_code=404, detail="QR not found")

    qr = get_qr_or_404(db, qr_id)

    destination = normalize_url(qr.content)

    # API clients (e.g. /docs) get JSON; only real scans redirect and count.
    if not preview and not prefers_html(request):
        return {"id": qr.id, "destination": destination}

    record_qr_event(db, qr, request)
    db.commit()

    if preview:
        return {
            "id": qr.id,
            "destination": destination,
            "message": "Preview only - real scans redirect to destination",
        }

    return RedirectResponse(destination, status_code=307)
