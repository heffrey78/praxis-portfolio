from fastapi import HTTPException, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.status import HTTP_403_FORBIDDEN

from src.config import settings

security = HTTPBearer()


# Default security instance
DEFAULT_SECURITY = security


# TODO: This is a placeholder authentication mechanism using a simple API key comparison.
# A more robust authentication system should be implemented
async def get_api_key(
    credentials: HTTPAuthorizationCredentials = Security(DEFAULT_SECURITY),  # noqa: B008
) -> None:
    # Allow any API key in development or test environment
    if (
        settings.ENVIRONMENT in ["development", "test"]
        or credentials.credentials == settings.API_KEY
    ):
        return credentials.credentials
    raise HTTPException(
        status_code=HTTP_403_FORBIDDEN, detail="Could not validate credentials"
    )
