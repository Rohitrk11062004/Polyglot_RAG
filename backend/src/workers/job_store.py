from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from threading import Lock
from typing import Literal
from uuid import uuid4


@dataclass
class JobRecord:
    job_id: str
    status: Literal["queued", "running", "completed", "failed"]
    created_at: str
    updated_at: str
    payload: dict
    result: dict = field(default_factory=dict)
    error: str = ""


class JobStore:
    def __init__(self) -> None:
        self._jobs: dict[str, JobRecord] = {}
        self._lock = Lock()

    def create(self, payload: dict) -> JobRecord:
        now = datetime.now(UTC).isoformat()
        record = JobRecord(
            job_id=str(uuid4()),
            status="queued",
            created_at=now,
            updated_at=now,
            payload=payload,
        )
        with self._lock:
            self._jobs[record.job_id] = record
        return record

    def update(self, job_id: str, **kwargs) -> JobRecord | None:
        with self._lock:
            rec = self._jobs.get(job_id)
            if not rec:
                return None
            for k, v in kwargs.items():
                setattr(rec, k, v)
            rec.updated_at = datetime.now(UTC).isoformat()
            return rec

    def get(self, job_id: str) -> JobRecord | None:
        with self._lock:
            return self._jobs.get(job_id)


job_store = JobStore()

