"""Background clone jobs that outlive the HTTP request that started them.

A job runs ``run_clone_parallel_by_domain_events`` on its own thread and keeps
every event it emits. Any number of clients can attach to a job, at any time:
they get a compacted replay of what already happened, then live events until
the batch finishes. Refreshing the page therefore only drops the *viewer*,
never the clone.

State is in process memory: it is lost if the API process restarts, and it
assumes a single API process (uvicorn without ``--workers``). Move it to
Redis/DB plus a task queue if the API is ever scaled out.
"""

from __future__ import annotations

import threading
import time
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field

from app.services.clone_service import run_clone_parallel_by_domain_events

# Finished jobs stay attachable this long (so a refresh after completion still
# shows the results), then are dropped.
FINISHED_JOB_TTL_SECONDS = 60 * 60
# Cap on concurrently running jobs per user, to stop accidental duplicates.
MAX_RUNNING_JOBS_PER_USER = 3


@dataclass
class CloneJob:
    id: str
    user_id: int
    hostnames: list[str]
    created_at: float  # epoch seconds
    events: list[dict] = field(default_factory=list)
    done: bool = False
    finished_at: float | None = None
    dismissed: bool = False
    cond: threading.Condition = field(default_factory=threading.Condition)

    def summary(self) -> dict:
        return {
            "jobId": self.id,
            "hostnames": self.hostnames,
            "createdAt": int(self.created_at * 1000),
            "finishedAt": int(self.finished_at * 1000) if self.finished_at else None,
            "done": self.done,
        }


_jobs: dict[str, CloneJob] = {}
_jobs_lock = threading.Lock()


def _purge_expired() -> None:
    now = time.time()
    with _jobs_lock:
        for job_id in [
            jid
            for jid, job in _jobs.items()
            if job.done and job.finished_at and now - job.finished_at > FINISHED_JOB_TTL_SECONDS
        ]:
            del _jobs[job_id]


def _append(job: CloneJob, event: dict) -> None:
    event = {**event, "ts": int(time.time() * 1000)}
    with job.cond:
        job.events.append(event)
        job.cond.notify_all()


def _run(job: CloneJob, urls: list[str], path_overrides, max_pages: int) -> None:
    try:
        for event in run_clone_parallel_by_domain_events(urls, path_overrides, max_pages):
            _append(job, event)
    except Exception as exc:  # surface to viewers instead of dying silently
        _append(job, {"type": "error", "detail": str(exc)})
    finally:
        with job.cond:
            job.done = True
            job.finished_at = time.time()
            job.cond.notify_all()


def start_job(
    user_id: int,
    urls: list[str],
    path_overrides: dict[str, str] | None,
    max_pages: int,
    hostnames: list[str],
) -> CloneJob:
    _purge_expired()
    with _jobs_lock:
        running = sum(1 for j in _jobs.values() if j.user_id == user_id and not j.done)
        if running >= MAX_RUNNING_JOBS_PER_USER:
            raise RuntimeError(
                f"You already have {running} clone jobs running - wait for one to finish."
            )
        job = CloneJob(
            id=uuid.uuid4().hex,
            user_id=user_id,
            hostnames=hostnames,
            created_at=time.time(),
        )
        _jobs[job.id] = job

    threading.Thread(
        target=_run,
        args=(job, urls, path_overrides, max_pages),
        name=f"clone-job-{job.id[:8]}",
        daemon=True,
    ).start()
    return job


def get_job(job_id: str, user_id: int) -> CloneJob | None:
    _purge_expired()
    with _jobs_lock:
        job = _jobs.get(job_id)
    if job is None or job.user_id != user_id:
        return None
    return job


def latest_job(user_id: int) -> CloneJob | None:
    """The user's newest job that has not been dismissed (running or recently finished)."""
    _purge_expired()
    with _jobs_lock:
        mine = [j for j in _jobs.values() if j.user_id == user_id and not j.dismissed]
    return max(mine, key=lambda j: j.created_at, default=None)


def dismiss_job(job_id: str, user_id: int) -> bool:
    """Hide a job from ``latest_job`` (the clone itself keeps running if unfinished)."""
    job = get_job(job_id, user_id)
    if job is None:
        return False
    job.dismissed = True
    return True


def _compact(events: list[dict]) -> list[dict]:
    """Replay view: only the newest ``site_progress`` per site still matters."""
    last_progress: dict[str, int] = {}
    for i, event in enumerate(events):
        if event.get("type") == "site_progress":
            last_progress[event.get("hostname", "")] = i
    keep = set(last_progress.values())
    return [
        e for i, e in enumerate(events) if e.get("type") != "site_progress" or i in keep
    ]


def iter_job_events(job: CloneJob, *, heartbeat: float = 15.0) -> Iterator[dict | None]:
    """Yield past events (compacted), then live ones until the job is done.

    Yields ``None`` as a heartbeat when nothing happened for ``heartbeat``
    seconds, so the caller can keep the connection alive. Blocking: run it on a
    worker thread.
    """
    with job.cond:
        snapshot = list(job.events)
    yield from _compact(snapshot)
    cursor = len(snapshot)

    while True:
        with job.cond:
            if cursor >= len(job.events) and not job.done:
                job.cond.wait(timeout=heartbeat)
            new = job.events[cursor:]
            cursor += len(new)
            finished = job.done and cursor >= len(job.events)
        if new:
            yield from new
        elif not finished:
            yield None
        if finished:
            return
