import asyncio
from collections.abc import Coroutine
from datetime import UTC, datetime
from logging import getLogger
from typing import Any

from pydantic import BaseModel

from imagen.common.clients.gemini_image.batch_generator import BatchImageGenerator
from imagen.common.clients.gemini_image.image_generator import ImageGenerator
from imagen.common.clients.gemini_image.settings import GeminiSettings
from imagen.common.repositories.batch_job import BatchJob, BatchJobRepo
from imagen.common.repositories.image import ImageRepo
from imagen.generation.prompt import Attributes, render_prompt
from imagen.generation.settings import GenerationSettings

logger = getLogger(__name__)


class GenerationRequest(BaseModel):
    accepted: int
    skipped: int


class Generator:
    """Renders prompts, then hands them to Gemini without blocking the caller.

    In interactive mode images land within seconds, bounded by `concurrency`.
    In batch mode the prompts are submitted as batch jobs and written by the
    poller once Gemini completes them.
    """

    def __init__(
        self,
        images: ImageRepo,
        jobs: BatchJobRepo,
        settings: GenerationSettings,
        gemini: GeminiSettings,
    ) -> None:
        self._images = images
        self._jobs = jobs
        self._settings = settings
        self._image_generator = ImageGenerator(gemini, settings.system_prompt)
        self._batch_generator = BatchImageGenerator(gemini, settings.system_prompt)
        self._semaphore = asyncio.Semaphore(settings.concurrency)
        self._tasks: set[asyncio.Task[None]] = set()

    @property
    def mode(self) -> str:
        return self._settings.mode

    def submit(
        self,
        group: str,
        prompt_template: str,
        objects: dict[str, Attributes],
        replace: bool,
    ) -> GenerationRequest:
        pending = set() if replace else self._pending_object_ids(group)
        prompts: dict[str, str] = {}
        skipped = 0
        for object_id, attributes in objects.items():
            if not replace and (
                object_id in pending or self._images.exists(group, object_id)
            ):
                skipped += 1
                continue
            prompts[object_id] = render_prompt(prompt_template, object_id, attributes)

        logger.info(
            f"Group {group}: accepted {len(prompts)} objects, skipped {skipped} "
            f"(mode={self._settings.mode})"
        )
        if prompts:
            self._spawn(self._generate(group, prompts))
        return GenerationRequest(accepted=len(prompts), skipped=skipped)

    def _pending_object_ids(self, group: str) -> set[str]:
        return {
            object_id
            for job in self._jobs.list()
            if job.group == group
            for object_id in job.object_ids
        }

    def _spawn(self, coroutine: Coroutine[Any, Any, None]) -> None:
        task = asyncio.create_task(coroutine)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _generate(self, group: str, prompts: dict[str, str]) -> None:
        if self._settings.mode == "batch":
            await self._generate_batch(group, prompts)
        else:
            await self._generate_interactive(group, prompts)

    async def _generate_interactive(self, group: str, prompts: dict[str, str]) -> None:
        await asyncio.gather(
            *[
                self._generate_one(group, object_id, prompt)
                for object_id, prompt in prompts.items()
            ]
        )
        logger.info(f"Group {group}: interactive generation done for {len(prompts)}")

    async def _generate_one(self, group: str, object_id: str, prompt: str) -> None:
        async with self._semaphore:
            try:
                image = await self._image_generator.generate(prompt)
                await asyncio.to_thread(self._images.save, group, object_id, image)
            except Exception as e:
                logger.error(f"Failed to generate image {group}/{object_id}: {e}")

    async def _generate_batch(self, group: str, prompts: dict[str, str]) -> None:
        object_ids = list(prompts)
        batch_size = max(1, self._settings.batch_size)
        for start in range(0, len(object_ids), batch_size):
            chunk = object_ids[start : start + batch_size]
            display_name = f"{group}-{start // batch_size}"
            try:
                job_name = await self._batch_generator.submit(
                    [prompts[object_id] for object_id in chunk], display_name
                )
            except Exception as e:
                logger.error(f"Failed to submit batch job for group {group}: {e}")
                continue
            self._jobs.save(
                BatchJob(
                    job_name=job_name,
                    group=group,
                    object_ids=chunk,
                    created_at=datetime.now(UTC),
                )
            )

    async def shutdown(self) -> None:
        tasks = list(self._tasks)
        if not tasks:
            return
        logger.warning(f"Cancelling {len(tasks)} generation tasks still in flight")
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
