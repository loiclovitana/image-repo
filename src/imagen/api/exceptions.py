from logging import getLogger

from fastapi import FastAPI
from fastapi.requests import Request
from fastapi.responses import JSONResponse

from imagen.generation.prompt import PromptError

logger = getLogger(__name__)


def qualified_name(exc: Exception) -> str:
    return f"{type(exc).__module__}.{type(exc).__name__}"


def register_exception_handlers(api: FastAPI) -> None:
    @api.exception_handler(PromptError)
    async def prompt_error_handler(_request: Request, exc: PromptError) -> JSONResponse:
        return JSONResponse(
            status_code=400,
            content={
                "error": qualified_name(exc),
                "objectId": exc.object_id,
                "message": exc.cause,
            },
        )

    @api.exception_handler(Exception)
    async def exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        name = qualified_name(exc)
        logger.error(f"Unexpected {name} while handling API request: {exc}")
        return JSONResponse(
            status_code=500,
            content={"error": name, "text": str(exc)},
        )
