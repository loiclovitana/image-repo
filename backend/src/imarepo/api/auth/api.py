import hmac
from logging import getLogger
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from imarepo.api.settings import settings

logger = getLogger(__name__)

bearer_token_header = HTTPBearer(auto_error=False)


def bearer_token_verify(
    bearer_token: Annotated[
        HTTPAuthorizationCredentials | None, Depends(bearer_token_header)
    ] = None,
) -> None:
    """Verify the service token from the Authorization: Bearer header."""
    expected_token = settings.server.auth.token
    if expected_token is None:
        logger.error("No authentication token configured, rejecting request")
        raise HTTPException(status_code=401, detail="Authentication is not configured")

    if bearer_token is None:
        raise HTTPException(status_code=401, detail="Missing authentication token")

    if not hmac.compare_digest(
        bearer_token.credentials, expected_token.get_secret_value()
    ):
        raise HTTPException(status_code=401, detail="Invalid authentication token")


BearerTokenCheck = Annotated[None, Depends(bearer_token_verify)]
