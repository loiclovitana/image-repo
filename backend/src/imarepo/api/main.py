from logging import getLogger

import uvicorn

from imarepo.api.logging import setup_logging
from imarepo.api.settings import settings

logger = getLogger(__name__)


def api_entrypoint() -> None:
    """Entry point for running the image service using uvicorn."""
    setup_logging()
    server_settings = settings.server

    if server_settings.auth.token is None:
        logger.warning(
            "No authentication token is set. Image uploads will reject every request!"
        )

    uvicorn.run(
        "imarepo.api.app:create",
        host=server_settings.host,
        port=server_settings.port,
        reload=server_settings.reload,
        reload_dirs=["src/imarepo"] if server_settings.reload else None,
        root_path=server_settings.root_path,
        workers=server_settings.workers,
        timeout_keep_alive=server_settings.timeout_keep_alive,
        factory=True,
    )
