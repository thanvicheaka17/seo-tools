import asyncio
from collections.abc import Callable

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response

from app.dependencies.auth import get_optional_user
from app.dependencies.services import get_amp_service, get_subscription_service
from app.dependencies.subscription import require_tool_access
from app.models import User
from app.schemas.amp import (
    AmpDownloadRequest,
    AmpInspectUploadResponse,
    AmpProcessRequest,
    AmpProcessResponse,
    AmpSitesResponse,
    AmpUploadDownloadRequest,
    AmpUploadResponse,
    AmpValidateHtmlRequest,
    AmpValidationResult,
)
from app.services.amp.service import AmpService
from app.services.billing.subscriptions import SubscriptionService
from app.services.site_preview import serve_site_file

router = APIRouter(prefix="/amp", tags=["AmpChecker"])


@router.get("/sites", response_model=AmpSitesResponse)
async def get_sites(
    _user: User = Depends(require_tool_access("amp")),
    service: AmpService = Depends(get_amp_service),
):
    """List cloned sites available for AMP conversion."""
    return {"sites": await asyncio.to_thread(service.list_sites)}


@router.post("/process", response_model=AmpProcessResponse)
async def process(
    body: AmpProcessRequest,
    _user: User = Depends(require_tool_access("amp")),
    service: AmpService = Depends(get_amp_service),
):
    """Fix cloned HTML to AMP and/or validate with the official AMP validator."""
    try:
        return await asyncio.to_thread(
            service.process_sites,
            body.hostnames,
            fix=body.fix,
            validate=body.should_validate,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/inspect", response_model=AmpInspectUploadResponse)
async def inspect_file(
    file: UploadFile = File(...),
    _user: User = Depends(require_tool_access("amp")),
    service: AmpService = Depends(get_amp_service),
):
    """Preview sites detected inside an uploaded HTML or ZIP archive."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required")
    try:
        content = await file.read()
        return await asyncio.to_thread(service.inspect_upload, content, file.filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/upload", response_model=AmpUploadResponse)
async def upload_file(
    file: UploadFile = File(...),
    fix: bool = Form(True),
    validate: bool = Form(True),
    _user: User = Depends(require_tool_access("amp")),
    service: AmpService = Depends(get_amp_service),
):
    """Fix and/or validate HTML or a ZIP of cloned site folders."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required")
    try:
        content = await file.read()
        return await asyncio.to_thread(
            service.process_upload,
            content,
            file.filename,
            fix=fix,
            validate=validate,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/validate/html", response_model=AmpValidationResult)
async def validate_html_endpoint(
    body: AmpValidateHtmlRequest,
    _user: User = Depends(require_tool_access("amp")),
    service: AmpService = Depends(get_amp_service),
):
    """Validate raw AMP HTML without requiring a cloned site."""
    if not body.html.strip():
        raise HTTPException(status_code=400, detail="html must not be empty")
    try:
        return await asyncio.to_thread(service.validate_html, body.html)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


async def _zip_response(build_zip: Callable[..., tuple[bytes, str]], *args) -> Response:
    try:
        payload, filename = await asyncio.to_thread(build_zip, *args)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(
        content=payload,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/download")
async def download_amp_site(
    hostname: str = Query(..., min_length=1),
    _user: User = Depends(require_tool_access("amp")),
    service: AmpService = Depends(get_amp_service),
):
    """Download a single site's AMP output as a ZIP archive."""
    return await _zip_response(service.build_zip, [hostname])


@router.post("/download")
async def download_amp_batch(
    body: AmpDownloadRequest,
    _user: User = Depends(require_tool_access("amp")),
    service: AmpService = Depends(get_amp_service),
):
    """Download multiple AMP outputs as a ZIP archive."""
    return await _zip_response(service.build_zip, body.hostnames)


@router.get("/download/upload")
async def download_upload_site(
    session_id: str = Query(..., min_length=36, max_length=36),
    hostname: str | None = Query(default=None),
    _user: User = Depends(require_tool_access("amp")),
    service: AmpService = Depends(get_amp_service),
):
    """Download AMP output from an upload session."""
    hostnames = [hostname] if hostname else None
    return await _zip_response(service.build_upload_zip, session_id, hostnames)


@router.post("/download/upload")
async def download_upload_batch(
    body: AmpUploadDownloadRequest,
    _user: User = Depends(require_tool_access("amp")),
    service: AmpService = Depends(get_amp_service),
):
    """Download one or more AMP outputs from an upload session."""
    return await _zip_response(service.build_upload_zip, body.session_id, body.hostnames or None)


# nginx publishes this to browsers as /preview/amp/<session>/<hostname>/<path>.
@router.get("/preview/{session_id}/{hostname}/{file_path:path}", include_in_schema=False)
async def serve_amp_preview(
    session_id: str,
    hostname: str,
    file_path: str = "",
    frame_token: str | None = None,
    user: User | None = Depends(get_optional_user),
    service: AmpService = Depends(get_amp_service),
    subscriptions: SubscriptionService = Depends(get_subscription_service),
):
    """Serve a file of a converted AMP site for in-browser preview."""
    try:
        root = await asyncio.to_thread(service.upload_site_dir, session_id, hostname)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return serve_site_file(
        root, file_path, user, subscriptions, tool_id="amp", frame_token=frame_token
    )
