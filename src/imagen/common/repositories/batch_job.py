import re
from datetime import datetime
from logging import getLogger
from pathlib import Path

from pydantic import BaseModel, ValidationError

logger = getLogger(__name__)

_UNSAFE_CHARACTERS = re.compile(r"[^A-Za-z0-9._-]")


class BatchJob(BaseModel):
    job_name: str
    group: str
    object_ids: list[str]
    created_at: datetime


class BatchJobRepo:
    """Pending batch jobs, one json file each, so a restart resumes polling."""

    def __init__(self, directory_path: str) -> None:
        self._directory = Path(directory_path)

    def _path(self, job_name: str) -> Path:
        return self._directory / f"{_UNSAFE_CHARACTERS.sub('_', job_name)}.json"

    def save(self, job: BatchJob) -> None:
        self._directory.mkdir(parents=True, exist_ok=True)
        path = self._path(job.job_name)
        path.write_text(job.model_dump_json())
        logger.debug(f"Saved batch job state to {path}")

    def list(self) -> list[BatchJob]:
        if not self._directory.exists():
            return []
        jobs = []
        for path in sorted(self._directory.glob("*.json")):
            try:
                jobs.append(BatchJob.model_validate_json(path.read_text()))
            except (ValidationError, ValueError) as e:
                logger.error(f"Ignoring unreadable batch job state {path}: {e}")
        return jobs

    def delete(self, job_name: str) -> None:
        self._path(job_name).unlink(missing_ok=True)
        logger.debug(f"Deleted batch job state for {job_name}")
