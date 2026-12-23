"""In-memory, sequential download jobs; called from the UI thread."""
from dataclasses import dataclass, field
from threading import Event
from typing import Any


@dataclass(eq=False)
class DownloadJob:
    url: str
    format: str
    options: dict[str, Any]
    playlist: bool
    state: str = 'queued'
    result: dict[str, Any] = field(default_factory=dict)
    cancel_event: Event = field(default_factory=Event)


class DownloadQueue:
    def __init__(self):
        self.jobs: list[DownloadJob] = []
        self.active: DownloadJob | None = None

    def has_pending_jobs(self):
        return self.active is not None or any(job.state == 'queued' for job in self.jobs)

    def add(self, url, format, options, playlist):
        job = DownloadJob(url, format, dict(options), playlist)
        self.jobs.append(job)
        return job

    def start_next(self):
        if self.active is not None:
            return None
        job = next((item for item in self.jobs if item.state == 'queued'), None)
        if job is not None:
            job.state = 'downloading'
            self.active = job
        return job

    def finish(self, job: DownloadJob, result):
        if job is not self.active:
            raise ValueError('Job is not active')
        job.result = result
        job.state = ('cancelled' if result.get('cancelled') else
                     'completed' if result.get('success') else 'failed')
        self.active = None

    def cancel(self, job):
        if job not in self.jobs or job.state not in ('queued', 'downloading'):
            return False
        job.cancel_event.set()
        if job.state == 'queued':
            job.state = 'cancelled'
        return True

    def retry(self, job):
        if job not in self.jobs or job.state != 'failed':
            return False
        job.state = 'queued'
        job.result = {}
        job.cancel_event.clear()
        # Retried jobs go to the end, after already queued work.
        self.jobs.remove(job)
        self.jobs.append(job)
        return True
