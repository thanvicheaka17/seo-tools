import asyncio
import json
import queue
import threading
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse, Response, StreamingResponse

from app.dependencies.auth import get_optional_user
from app.dependencies.services import get_clone_service, get_subscription_service
from app.dependencies.subscription import require_tool_access
from app.models import User
from app.schemas.clone import CloneBatchRequest, CloneBatchResponse, CloneDownloadRequest
from app.services.billing.subscriptions import SubscriptionService
from app.services.clone.jobs import CloneJob
from app.services.clone.service import CloneService
from app.services.site_preview import serve_site_file

router = APIRouter(prefix="/clone", tags=["WebsiteClone"])


def _sse_line(data: dict) -> str:
    return f"data: {json.dumps(data, default=str)}\n\n"


# Padding comment forces nginx / proxies to flush each SSE chunk immediately.
_SSE_FLUSH = ":" + (" " * 2048) + "\n\n"


def _sse_response(events: AsyncIterator[str]) -> StreamingResponse:
    return StreamingResponse(
        events,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/batch", response_model=CloneBatchResponse)
async def clone_batch(
    body: CloneBatchRequest,
    _user: User = Depends(require_tool_access("clone")),
    service: CloneService = Depends(get_clone_service),
):
    """Clone websites into static mirrors. Multiple domains run in parallel."""
    try:
        result = await asyncio.to_thread(
            service.clone,
            body.urls,
            body.path_overrides,
            body.max_pages,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, **result}


@router.post("/batch/stream")
async def clone_batch_stream(
    body: CloneBatchRequest,
    _user: User = Depends(require_tool_access("clone")),
    service: CloneService = Depends(get_clone_service),
):
    """Stream per-site clone progress as Server-Sent Events."""

    async def generate():
        sync_queue: queue.Queue = queue.Queue()

        yield ": connected\n\n"
        yield _SSE_FLUSH

        def producer() -> None:
            try:
                for event in service.clone_events(body.urls, body.path_overrides, body.max_pages):
                    sync_queue.put(event)
            finally:
                sync_queue.put(None)

        threading.Thread(target=producer, daemon=True).start()

        while True:
            event = await asyncio.to_thread(sync_queue.get)
            if event is None:
                break
            yield _sse_line(event)
            yield _SSE_FLUSH

    return _sse_response(generate())


# --- Background jobs -----------------------------------------------------------
# The clone runs detached from any request; the page attaches to it via SSE and
# can re-attach after a refresh (GET /clone/jobs/active -> /jobs/{id}/events).


def _job_or_404(job_id: str, user: User, service: CloneService) -> CloneJob:
    job = service.get_job(job_id, user.id)
    if job is None:
        raise HTTPException(status_code=404, detail="Clone job not found or expired")
    return job


@router.post("/jobs")
async def start_clone_job(
    body: CloneBatchRequest,
    user: User = Depends(require_tool_access("clone")),
    service: CloneService = Depends(get_clone_service),
):
    """Start a clone in the background and return its job id immediately."""
    try:
        job = service.start_job(user.id, body.urls, body.path_overrides, body.max_pages)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    return {"ok": True, **job.summary()}


@router.get("/jobs/active")
async def get_active_clone_job(
    user: User = Depends(require_tool_access("clone")),
    service: CloneService = Depends(get_clone_service),
):
    """The user's newest running or recently finished job (null if none)."""
    job = service.latest_job(user.id)
    return {"job": job.summary() if job else None}


@router.delete("/jobs/{job_id}")
async def dismiss_clone_job(
    job_id: str,
    user: User = Depends(require_tool_access("clone")),
    service: CloneService = Depends(get_clone_service),
):
    """Stop showing a job on page load. Does not cancel a running clone."""
    if not service.dismiss_job(job_id, user.id):
        raise HTTPException(status_code=404, detail="Clone job not found or expired")
    return {"ok": True}


@router.get("/jobs/{job_id}/events")
async def stream_clone_job(
    job_id: str,
    user: User = Depends(require_tool_access("clone")),
    service: CloneService = Depends(get_clone_service),
):
    """SSE: replay of the job so far, then live events until it finishes."""
    job = _job_or_404(job_id, user, service)

    async def generate():
        yield ": connected\n\n"
        yield _SSE_FLUSH
        events = service.job_events(job)
        done = object()
        try:
            while True:
                event = await asyncio.to_thread(next, events, done)
                if event is done:
                    break
                if event is None:  # heartbeat keeps proxies from closing the stream
                    yield ": ping\n\n"
                    continue
                yield _sse_line(event)
                yield _SSE_FLUSH
        finally:
            # On client disconnect a worker thread may still be inside next();
            # closing then raises. The iterator ends on its own after its wait.
            try:
                events.close()
            except ValueError:
                pass

    return _sse_response(generate())


async def _zip_response(service: CloneService, hostnames: list[str]) -> Response:
    try:
        payload, filename = await asyncio.to_thread(service.build_zip, hostnames)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return Response(
        content=payload,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/download")
async def download_clone_site(
    hostname: str = Query(..., min_length=1),
    _user: User = Depends(require_tool_access("clone")),
    service: CloneService = Depends(get_clone_service),
):
    """Download a cloned site folder as a ZIP archive."""
    return await _zip_response(service, [hostname])


@router.post("/download")
async def download_clone_batch(
    body: CloneDownloadRequest,
    _user: User = Depends(require_tool_access("clone")),
    service: CloneService = Depends(get_clone_service),
):
    """Download multiple cloned site folders in one ZIP archive."""
    return await _zip_response(service, body.hostnames)


# --- Preview -----------------------------------------------------------------
# URL shape: /clone/preview/<hostname>/<path>, e.g. /clone/preview/example.com/index.html
# nginx publishes it to browsers as /preview/<hostname>/<path>.


@router.get("/preview/{hostname}", include_in_schema=False)
async def clone_preview_root_redirect(hostname: str):
    # Relative redirect keeps any proxy prefix (e.g. /api) intact.
    return RedirectResponse(url=f"{hostname}/index.html", status_code=307)


@router.get("/preview/{hostname}/{file_path:path}", include_in_schema=False)
async def serve_clone_preview(
    hostname: str,
    file_path: str = "",
    frame_token: str | None = None,
    user: User | None = Depends(get_optional_user),
    service: CloneService = Depends(get_clone_service),
    subscriptions: SubscriptionService = Depends(get_subscription_service),
):
    """Serve a file from a cloned site folder for in-browser preview."""
    try:
        root = await asyncio.to_thread(service.site_dir, hostname)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return serve_site_file(
        root, file_path, user, subscriptions, tool_id="clone", frame_token=frame_token
    )
