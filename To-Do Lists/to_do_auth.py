"""Protect the to-do API with a shared API-key header."""

import os
import secrets

from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader


API_KEY_ENVIRONMENT_VARIABLE = "SAMOYED_TO_DO_API_KEY"
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_api_key(provided_key: str | None = Security(api_key_header)) -> None:
    """Require the configured API key for every to-do endpoint."""
    expected_key = os.environ.get(API_KEY_ENVIRONMENT_VARIABLE)
    if expected_key is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The to-do API key has not been configured",
        )
    if provided_key is None or not secrets.compare_digest(provided_key, expected_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )
