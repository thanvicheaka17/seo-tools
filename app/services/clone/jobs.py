"""Clone jobs, kept in memory."""

import threading
import time
from dataclasses import dataclass, field

# Finished jobs stay attachable this long (so a refresh after completion still
# shows the results), then are dropped.
FINISHED_JOB_TTL_SECONDS = 60 * 60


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


class CloneJobStore:
    """Jobs in process memory.

    They are lost if the API process restarts, and there must be a single API
    process (uvicorn without ``--workers``). To scale out, store them in
    Redis or the database here and add a task queue.
    """

    def __init__(self):
        self._jobs: dict[str, CloneJob] = {}
        self._lock = threading.Lock()

    def _purge_expired(self) -> None:
        """Call with the lock held."""
        now = time.time()
        self._jobs = {
            job_id: job
            for job_id, job in self._jobs.items()
            if not (job.finished_at and now - job.finished_at > FINISHED_JOB_TTL_SECONDS)
        }

    def add(self, job: CloneJob, max_running: int) -> bool:
        """False, without adding it, if the user already has `max_running` running jobs."""
        with self._lock:
            self._purge_expired()
            running = sum(
                1
                for other in self._jobs.values()
                if other.user_id == job.user_id and not other.done
            )
            if running >= max_running:
                return False
            self._jobs[job.id] = job
            return True

    def get(self, job_id: str, user_id: int) -> CloneJob | None:
        with self._lock:
            self._purge_expired()
            job = self._jobs.get(job_id)
        return job if job and job.user_id == user_id else None

    def latest(self, user_id: int) -> CloneJob | None:
        """The user's newest job that has not been dismissed (running or recently finished)."""
        with self._lock:
            self._purge_expired()
            jobs = [j for j in self._jobs.values() if j.user_id == user_id and not j.dismissed]
        return max(jobs, key=lambda job: job.created_at, default=None)


# Shared by every request.
clone_jobs = CloneJobStore()
