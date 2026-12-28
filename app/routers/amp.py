import asyncio

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_optional_user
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
from app.services.amp.service import (
    build_amp_zip,
    build_upload_zip,
    inspect_upload,
    list_clone_sites,
    process_sites,
    process_upload,
    resolve_upload_output_dir,
    validate_html,
)
from app.services.site_preview import serve_site_file

router = APIRouter(prefix="/amp", tags=["AmpChecker"])


@router.get("/sites", response_model=AmpSitesResponse)
async def get_sites(_user: User = Depends(require_tool_access("amp"))):
    """List cloned sites available for AMP conversion."""
    return {"sites": await asyncio.to_thread(list_clone_sites)}


@router.post("/process", response_model=AmpProcessResponse)
async def process(
    body: AmpProcessRequest,
    _user: User = Depends(require_tool_access("amp")),
):
    """Fix cloned HTML to AMP and/or validate with the official AMP validator."""
    try:
        return await asyncio.to_thread(
            process_sites,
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
):
    """Preview sites detected inside an uploaded HTML or ZIP archive."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required")
    try:
        content = await file.read()
        return await asyncio.to_thread(inspect_upload, content, file.filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/upload", response_model=AmpUploadResponse)
async def upload_file(
    file: UploadFile = File(...),
    fix: bool = Form(True),
    validate: bool = Form(True),
    _user: User = Depends(require_tool_access("amp")),
):
    """Fix and/or validate HTML or a ZIP of cloned site folders."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required")
    try:
        content = await file.read()
        return await asyncio.to_thread(
            process_upload,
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
):
    """Validate raw AMP HTML without requiring a cloned site."""
    if not body.html.strip():
        raise HTTPException(status_code=400, detail="html must not be empty")
    try:
        return await asyncio.to_thread(validate_html, body.html)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/download")
async def download_amp_site(
    hostname: str = Query(..., min_length=1),
    _user: User = Depends(require_tool_access("amp")),
):
    """Download a single site's AMP output as a ZIP archive."""
    try:
        data, filename = await asyncio.to_thread(build_amp_zip, [hostname])
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/download")
async def download_amp_batch(
    body: AmpDownloadRequest,
    _user: User = Depends(require_tool_access("amp")),
):
    """Download multiple AMP outputs as a ZIP archive."""
    try:
        data, filename = await asyncio.to_thread(build_amp_zip, body.hostnames)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/download/upload")
async def download_upload_site(
    session_id: str = Query(..., min_length=36, max_length=36),
    hostname: str | None = Query(default=None),
    _user: User = Depends(require_tool_access("amp")),
):
    """Download AMP output from an upload session."""
    try:
        hostnames = [hostname] if hostname else None
        data, filename = await asyncio.to_thread(build_upload_zip, session_id, hostnames)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/download/upload")
async def download_upload_batch(
    body: AmpUploadDownloadRequest,
    _user: User = Depends(require_tool_access("amp")),
):
    """Download one or more AMP outputs from an upload session."""
    try:
        hostnames = body.hostnames or None
        data, filename = await asyncio.to_thread(
            build_upload_zip,
            body.session_id,
            hostnames,
        )
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# nginx publishes this to browsers as /preview/amp/<session>/<hostname>/<path>.
@router.get("/preview/{session_id}/{hostname}/{file_path:path}", include_in_schema=False)
async def serve_amp_preview(
    session_id: str,
    hostname: str,
    file_path: str = "",
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Serve a file of a converted AMP site for in-browser preview."""
    try:
        root = await asyncio.to_thread(resolve_upload_output_dir, session_id, hostname)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return serve_site_file(str(root), file_path, user, db, tool_id="amp")
