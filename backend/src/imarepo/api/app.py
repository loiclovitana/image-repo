from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from logging import getLogger
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.responses import RedirectResponse

from imarepo.api.endpoints import health, images
from imarepo.api.exceptions import register_exception_handlers
from imarepo.api.settings import settings
from imarepo.common.repositories.image import ImageRepo

logger = getLogger(__name__)

STATIC_DIRECTORY = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.images = ImageRepo(
        settings.images.directory_path,
        settings.images.main_size,
        settings.images.icon_size,
    )
    yield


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
