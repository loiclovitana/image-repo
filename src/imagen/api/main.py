from logging import getLogger

import uvicorn

from imagen.api.logging import setup_logging
from imagen.api.settings import settings

logger = getLogger(__name__)


def api_entrypoint() -> None:
    """Entry point for running the image service using uvicorn."""
    setup_logging()
    server_settings = settings.server

    if server_settings.auth.token is None:
        logger.warning(
            "No authentication token is set. POST /images/generate will reject every request!"
        )

    if settings.gemini.api_key is None:
        logger.warning("No Gemini API key is set. Image generation will fail!")

    if server_settings.workers > 1:
        logger.warning(
            f"{server_settings.workers} workers configured. Generation runs in the "
            "worker that received the request, and each worker polls batch jobs."
        )

    uvicorn.run(
        "imagen.api.app:create",
        host=server_settings.host,
        port=server_settings.port,
        reload=server_settings.reload,
        reload_dirs=["src/imagen"] if server_settings.reload else None,
        root_path=server_settings.root_path,
        workers=server_settings.workers,
        timeout_keep_alive=server_settings.timeout_keep_alive,
        factory=True,
    )
