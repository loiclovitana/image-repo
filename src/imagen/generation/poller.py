import asyncio
from logging import getLogger

from imagen.common.clients.gemini_image.batch_generator import (
    SUCCEEDED_STATE,
    BatchImageGenerator,
)
from imagen.common.repositories.batch_job import BatchJob, BatchJobRepo
from imagen.common.repositories.image import ImageRepo

logger = getLogger(__name__)


class BatchPoller:
    """Writes images of batch jobs that Gemini has completed.

    Jobs are read from disk on every pass, so jobs submitted before a restart
    are picked up again.
    """

    def __init__(
        self,
        generator: BatchImageGenerator,
        images: ImageRepo,
        jobs: BatchJobRepo,
        interval_seconds: float,
    ) -> None:
        self._generator = generator
        self._images = images
        self._jobs = jobs
        self._interval_seconds = interval_seconds

    async def run(self) -> None:
        while True:
            try:
                await self.poll_once()
            except Exception as e:
                logger.error(f"Batch polling pass failed: {e}")
            await asyncio.sleep(self._interval_seconds)

    async def poll_once(self) -> None:
        for job in self._jobs.list():
            await self._poll_job(job)

    async def _poll_job(self, job: BatchJob) -> None:
        try:
            result = await self._generator.result(job.job_name)
        except Exception as e:
            logger.error(f"Failed to read batch job {job.job_name}: {e}")
            return

        if not result.finished:
            logger.debug(f"Batch job {job.job_name} is {result.state}")
            return

        if result.state != SUCCEEDED_STATE:
            logger.error(f"Batch job {job.job_name} finished as {result.state}")
            self._jobs.delete(job.job_name)
            return

        if len(result.responses) != len(job.object_ids):
            logger.error(
                f"Batch job {job.job_name} returned {len(result.responses)} responses "
                f"for {len(job.object_ids)} objects"
            )

        saved = 0
        for object_id, response in zip(job.object_ids, result.responses, strict=False):
            if response.image is None:
                logger.error(f"No image for {job.group}/{object_id}: {response.error}")
                continue
            try:
                await asyncio.to_thread(
                    self._images.save, job.group, object_id, response.image
                )
                saved += 1
            except Exception as e:
                logger.error(f"Failed to save image {job.group}/{object_id}: {e}")

        logger.info(f"Batch job {job.job_name} completed, saved {saved} images")
        self._jobs.delete(job.job_name)
