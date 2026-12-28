"""Cloning websites, directly or as background jobs.

A background job outlives the HTTP request that started it: it runs on its own
thread and keeps every event it emits. Any number of clients can attach to it,
at any time. They get a compacted replay of what already happened, then live
events until the batch finishes. Refreshing the page therefore only drops the
*viewer*, never the clone.
"""

import threading
import time
import uuid
from collections.abc import Iterator
from pathlib import Path

from app.services.clone.crawler import (
    clean_url,
    group_seeds_by_host,
    run_clone_parallel_by_domain,
    run_clone_parallel_by_domain_events,
)
from app.services.clone.jobs import CloneJob, clone_jobs
from app.services.clone.storage import CloneStorage

# Cap on concurrently running jobs per user, to stop accidental duplicates.
MAX_RUNNING_JOBS_PER_USER = 3


def _compact(events: list[dict]) -> list[dict]:
    """Replay view: only the newest ``site_progress`` per site still matters."""
    last_progress: dict[str, int] = {}
    for i, event in enumerate(events):
        if event.get("type") == "site_progress":
            last_progress[event.get("hostname", "")] = i
    keep = set(last_progress.values())
    return [e for i, e in enumerate(events) if e.get("type") != "site_progress" or i in keep]


def _append_event(job: CloneJob, event: dict) -> None:
    event = {**event, "ts": int(time.time() * 1000)}
    with job.cond:
        job.events.append(event)
        job.cond.notify_all()


class CloneService:
    def __init__(self):
        self.storage = CloneStorage()
        self.jobs = clone_jobs

    def clone(self, urls: list[str], path_overrides: dict[str, str] | None, max_pages: int) -> dict:
        """Clone every site and return when all are finished."""
        return run_clone_parallel_by_domain(urls, path_overrides, max_pages)

    def clone_events(
        self, urls: list[str], path_overrides: dict[str, str] | None, max_pages: int
    ) -> Iterator[dict]:
        """Like ``clone``, but yields progress. Failures are yielded as an ``error`` event."""
        try:
            yield from run_clone_parallel_by_domain_events(urls, path_overrides, max_pages)
        except Exception as exc:
            yield {"type": "error", "detail": str(exc)}

    # --- Background jobs ---

    def start_job(
        self,
        user_id: int,
        urls: list[str],
        path_overrides: dict[str, str] | None,
        max_pages: int,
    ) -> CloneJob:
        """Raises ValueError without a valid URL, RuntimeError with too many running jobs."""
        seeds = list(dict.fromkeys(clean_url(url) for url in urls))
        hostnames = [host for host, _ in group_seeds_by_host(seeds)]
        if not hostnames:
            raise ValueError("No valid URLs with a hostname")

        job = CloneJob(
            id=uuid.uuid4().hex,
            user_id=user_id,
            hostnames=hostnames,
            created_at=time.time(),
        )
        if not self.jobs.add(job, MAX_RUNNING_JOBS_PER_USER):
            raise RuntimeError(
                f"You already have {MAX_RUNNING_JOBS_PER_USER} clone jobs running - "
                "wait for one to finish."
            )
        threading.Thread(
            target=self._run_job,
            args=(job, urls, path_overrides, max_pages),
            name=f"clone-job-{job.id[:8]}",
            daemon=True,
        ).start()
        return job

    def _run_job(self, job: CloneJob, urls: list[str], path_overrides, max_pages: int) -> None:
        try:
            for event in self.clone_events(urls, path_overrides, max_pages):
                _append_event(job, event)
        finally:
            with job.cond:
                job.done = True
                job.finished_at = time.time()
                job.cond.notify_all()

    def get_job(self, job_id: str, user_id: int) -> CloneJob | None:
        return self.jobs.get(job_id, user_id)

    def latest_job(self, user_id: int) -> CloneJob | None:
        return self.jobs.latest(user_id)

    def dismiss_job(self, job_id: str, user_id: int) -> bool:
        """Hide a job from ``latest_job`` (the clone itself keeps running if unfinished)."""
        job = self.jobs.get(job_id, user_id)
        if job is None:
            return False
        job.dismissed = True
        return True

    def job_events(self, job: CloneJob, *, heartbeat: float = 15.0) -> Iterator[dict | None]:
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

    # --- Finished sites ---

    def site_dir(self, hostname: str) -> Path:
        """Raises ValueError for a bad hostname, FileNotFoundError if it isn't cloned."""
        return self.storage.find(hostname)

    def build_zip(self, hostnames: list[str]) -> tuple[bytes, str]:
        return self.storage.build_zip(hostnames)
