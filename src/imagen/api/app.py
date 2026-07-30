import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from logging import getLogger
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.responses import RedirectResponse

from imagen.api.endpoints import health, images
from imagen.api.exceptions import register_exception_handlers
from imagen.api.settings import settings
from imagen.common.clients.gemini_image.batch_generator import BatchImageGenerator
from imagen.common.repositories.batch_job import BatchJobRepo
from imagen.common.repositories.image import ImageRepo
from imagen.generation.generator import Generator
from imagen.generation.poller import BatchPoller

logger = getLogger(__name__)

STATIC_DIRECTORY = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    image_repo = ImageRepo(
        settings.images.directory_path,
        settings.images.main_size,
        settings.images.icon_size,
    )
    batch_job_repo = BatchJobRepo(settings.generation.state_directory_path)
    generator = Generator(
        image_repo, batch_job_repo, settings.generation, settings.gemini
    )

    app.state.images = image_repo
    app.state.generator = generator

    poller_task: asyncio.Task[None] | None = None
    if settings.generation.mode == "batch":
        poller = BatchPoller(
            BatchImageGenerator(settings.gemini, settings.generation.system_prompt),
            image_repo,
            batch_job_repo,
            settings.generation.poll_interval_seconds,
        )
        poller_task = asyncio.create_task(poller.run())
        logger.info(
            f"Batch poller started, interval "
            f"{settings.generation.poll_interval_seconds}s"
        )

    try:
        yield
    finally:
        if poller_task is not None:
            poller_task.cancel()
            with suppress(asyncio.CancelledError):
                await poller_task
        await generator.shutdown()


def create() -> FastAPI:
    app = FastAPI(lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.server.cors_origins,
        allow_headers=["Content-Type", "Authorization"],
        allow_methods=["GET", "POST"],
    )

    register_exception_handlers(app)

    app.include_router(health.router)
    app.include_router(images.router)

    @app.get("/", include_in_schema=False)
    async def ui() -> RedirectResponse:
        return RedirectResponse(url="ui/")

    app.mount("/ui", StaticFiles(directory=STATIC_DIRECTORY, html=True), name="ui")

    return app
