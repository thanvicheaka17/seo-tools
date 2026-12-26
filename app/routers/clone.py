import asyncio
import json
import mimetypes
import os
import queue
import threading

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, RedirectResponse, Response, StreamingResponse
from sqlalchemy.orm import Session

from app.dependencies.auth import get_optional_user
from app.dependencies.subscription import require_tool_access
from app.services import clone_jobs
from app.services.subscription_service import user_can_access_tool
from database import get_db
from app.services.clone_service import (
    _CONTENT_TYPE_EXTS,
    _sniff_ext,
    _group_seeds_by_host,
    build_clone_zip,
    clean_url,
    resolve_clone_output_dir,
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


# --- Background jobs -----------------------------------------------------------
# The clone runs detached from any request; the page attaches to it via SSE and
# can re-attach after a refresh (GET /clone/jobs/active -> /jobs/{id}/events).


def _job_or_404(job_id: str, user: User) -> clone_jobs.CloneJob:
    job = clone_jobs.get_job(job_id, user.id)
    if job is None:
        raise HTTPException(status_code=404, detail="Clone job not found or expired")
    return job


@router.post("/jobs")
async def start_clone_job(
    body: CloneBatchRequest,
    user: User = Depends(require_tool_access("clone")),
):
    """Start a clone in the background and return its job id immediately."""
    seeds = list(dict.fromkeys(clean_url(u) for u in body.urls))
    hostnames = [host for host, _ in _group_seeds_by_host(seeds)]
    if not hostnames:
        raise HTTPException(status_code=400, detail="No valid URLs with a hostname")
    try:
        job = clone_jobs.start_job(
            user.id, body.urls, body.path_overrides, body.max_pages, hostnames
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    return {"ok": True, **job.summary()}


@router.get("/jobs/active")
async def get_active_clone_job(user: User = Depends(require_tool_access("clone"))):
    """The user's newest running or recently finished job (null if none)."""
    job = clone_jobs.latest_job(user.id)
    return {"job": job.summary() if job else None}


@router.delete("/jobs/{job_id}")
async def dismiss_clone_job(job_id: str, user: User = Depends(require_tool_access("clone"))):
    """Stop showing a job on page load. Does not cancel a running clone."""
    if not clone_jobs.dismiss_job(job_id, user.id):
        raise HTTPException(status_code=404, detail="Clone job not found or expired")
    return {"ok": True}


@router.get("/jobs/{job_id}/events")
async def stream_clone_job(job_id: str, user: User = Depends(require_tool_access("clone"))):
    """SSE: replay of the job so far, then live events until it finishes."""
    job = _job_or_404(job_id, user)

    async def generate():
        yield ": connected\n\n"
        yield _SSE_FLUSH
        events = clone_jobs.iter_job_events(job)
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


# --- Preview -----------------------------------------------------------------
# URL shape: /clone/preview/<hostname>/<path>, e.g. /clone/preview/example.com/index.html
# nginx publishes it to browsers as /preview/<hostname>/<path>.
#
# Cloned pages run third-party JavaScript, so every response is sandboxed (CSP
# ``sandbox`` without allow-same-origin): the page gets an opaque origin and
# cannot call this API with the user's session.
#
# Side effect: requests made *by* the sandboxed page (CSS, JS, images) carry no
# SameSite=Lax session cookie. Top-level navigations (opening the tab, clicking
# a link in the page) still do. So HTML pages require a logged-in user with
# clone access; static assets (copies of files that were public on the source
# site) are served without a session.

_PREVIEW_HEADERS = {
    "Content-Security-Policy": (
        "sandbox allow-scripts allow-forms allow-popups allow-modals"
    ),
    "Cache-Control": "private, max-age=300",
    "Referrer-Policy": "no-referrer",
    # Sandboxed pages have a "null" origin; fonts and module scripts need CORS.
    "Access-Control-Allow-Origin": "*",
}

# The sandbox makes localStorage, sessionStorage and document.cookie throw
# SecurityError. Many sites touch them during start-up and a single uncaught
# throw leaves a JS-rendered page blank, so swap in in-memory stand-ins before
# any site script runs.
_STORAGE_SHIM = b"""<script>(function(){function m(){var d={};return{getItem:function(k){return Object.prototype.hasOwnProperty.call(d,k)?d[k]:null},setItem:function(k,v){d[k]=String(v)},removeItem:function(k){delete d[k]},clear:function(){d={}},key:function(i){return Object.keys(d)[i]||null},get length(){return Object.keys(d).length}}}["localStorage","sessionStorage"].forEach(function(n){try{window[n].length}catch(e){try{Object.defineProperty(window,n,{value:m(),configurable:true})}catch(_){}}});try{document.cookie}catch(e){var c="";try{Object.defineProperty(document,"cookie",{get:function(){return c},set:function(v){c=v},configurable:true})}catch(_){}}})();</script>"""

_EXT_CONTENT_TYPES = {ext: ct for ct, ext in reversed(list(_CONTENT_TYPE_EXTS.items()))}


def _inject_shim(html: bytes) -> bytes:
    lower = html[:4096].lower()
    idx = lower.find(b"<head")
    if idx != -1:
        end = html.find(b">", idx)
        if end != -1:
            return html[: end + 1] + _STORAGE_SHIM + html[end + 1 :]
    return _STORAGE_SHIM + html


def _resolve_site_root(hostname: str) -> str:
    try:
        return os.path.realpath(resolve_clone_output_dir(hostname))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/preview/{hostname}", include_in_schema=False)
async def clone_preview_root_redirect(hostname: str):
    # Relative redirect keeps any proxy prefix (e.g. /api) intact.
    return RedirectResponse(url=f"{hostname}/index.html", status_code=307)


@router.get("/preview/{hostname}/{file_path:path}", include_in_schema=False)
async def serve_clone_preview(
    hostname: str,
    file_path: str = "",
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Serve a file from a cloned site folder for in-browser preview."""
    root = await asyncio.to_thread(_resolve_site_root, hostname)

    rel = file_path.replace("\\", "/").lstrip("/")
    if not rel or rel.endswith("/"):
        rel += "index.html"

    target = os.path.realpath(os.path.join(root, rel))
    if target != root and not target.startswith(root + os.sep):
        raise HTTPException(status_code=404, detail="Not found")
    if os.path.isdir(target):
        target = os.path.join(target, "index.html")
    if not os.path.isfile(target):
        raise HTTPException(status_code=404, detail="Not found in clone")

    media_type, _ = mimetypes.guess_type(target)
    if media_type == "text/html" or media_type is None:
        with open(target, "rb") as fh:
            body = fh.read()
        # Older clones saved extension-less assets (images, fonts) as
        # ``.../index.html``; serve them as what they really are.
        sniffed = _sniff_ext(body)
        if sniffed:
            return Response(
                body,
                media_type=_EXT_CONTENT_TYPES.get(sniffed, "application/octet-stream"),
                headers=_PREVIEW_HEADERS,
            )
        if media_type == "text/html":
            if user is None:
                raise HTTPException(status_code=401, detail="Log in to preview clones")
            if not user_can_access_tool(db, user, "clone"):
                raise HTTPException(
                    status_code=403,
                    detail="Your plan does not include access to this tool. Upgrade to Pro to unlock all tools.",
                )
            return Response(
                _inject_shim(body),
                media_type="text/html; charset=utf-8",
                headers=_PREVIEW_HEADERS,
            )

    return FileResponse(
        target,
        media_type=media_type or "application/octet-stream",
        headers=_PREVIEW_HEADERS,
    )
