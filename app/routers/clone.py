import asyncio
import json
import queue
import threading

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response, StreamingResponse

from app.dependencies.subscription import require_tool_access
from app.services.clone_service import (
    build_clone_zip,
    run_clone_parallel_by_domain,
    run_clone_parallel_by_domain_events,
)
from models import User
from schemas.clone import CloneBatchRequest, CloneBatchResponse, CloneDownloadRequest

router = APIRouter(prefix="/clone", tags=["WebsiteClone"])


def _sse_line(data: dict) -> str:
    return f"data: {json.dumps(data, default=str)}\n\n"


# Padding comment forces nginx / proxies to flush each SSE chunk immediately.
_SSE_FLUSH = ":" + (" " * 2048) + "\n\n"


@router.post("/batch", response_model=CloneBatchResponse)
async def clone_batch(
    body: CloneBatchRequest,
    _user: User = Depends(require_tool_access("clone")),
):
    """Clone websites into static mirrors. Multiple domains run in parallel."""
    try:
        result = await asyncio.to_thread(
            run_clone_parallel_by_domain,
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
):
    """Stream per-site clone progress as Server-Sent Events."""

    async def generate():
        sync_queue: queue.Queue = queue.Queue()

        yield ": connected\n\n"
        yield _SSE_FLUSH

        def producer() -> None:
            try:
                for event in run_clone_parallel_by_domain_events(
                    body.urls,
                    body.path_overrides,
                    body.max_pages,
                ):
                    sync_queue.put(event)
            except ValueError as exc:
                sync_queue.put({"type": "error", "detail": str(exc)})
            except Exception as exc:
                sync_queue.put({"type": "error", "detail": str(exc)})
            finally:
                sync_queue.put(None)

        threading.Thread(target=producer, daemon=True).start()

        while True:
            event = await asyncio.to_thread(sync_queue.get)
            if event is None:
                break
            yield _sse_line(event)
            yield _SSE_FLUSH

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/download")
async def download_clone_site(
    hostname: str = Query(..., min_length=1),
    _user: User = Depends(require_tool_access("clone")),
):
    """Download a cloned site folder as a ZIP archive."""
    try:
        payload, filename = await asyncio.to_thread(build_clone_zip, [hostname])
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return Response(
        content=payload,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/download")
async def download_clone_batch(
    body: CloneDownloadRequest,
    _user: User = Depends(require_tool_access("clone")),
):
    """Download multiple cloned site folders in one ZIP archive."""
    try:
        payload, filename = await asyncio.to_thread(build_clone_zip, body.hostnames)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return Response(
        content=payload,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
