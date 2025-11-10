"""
Authentication middleware for Zapier Triggers API.

Provides API key and HMAC signature verification for securing API endpoints.
"""

import hmac
import hashlib
from typing import Optional

from fastapi import Header, HTTPException, Request, status
from fastapi.security import APIKeyHeader

from src.core.config import settings


# Security scheme for API key
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def verify_api_key(x_api_key: Optional[str] = Header(None, alias="X-API-Key")) -> str:
    """
    Verify the API key provided in the X-API-Key header.

    The API key is compared against the API_KEY environment variable or
    secrets manager. This provides basic authentication for API access.

    Args:
        x_api_key: API key provided in the X-API-Key header

    Returns:
        str: The verified API key

    Raises:
        HTTPException: 401 if API key is missing or invalid

    Example:
        ```python
        @app.get("/protected", dependencies=[Depends(verify_api_key)])
        async def protected_route():
            return {"message": "Access granted"}
        ```
    """
    if not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing API key. Please provide X-API-Key header.",
            headers={"WWW-Authenticate": "ApiKey"},
        )

    # Get expected API key from settings
    expected_api_key = settings.API_KEY

    if not expected_api_key:
        # Configuration error - API key not set in environment
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="API authentication is not properly configured",
        )

    # Use constant-time comparison to prevent timing attacks
    if not hmac.compare_digest(x_api_key, expected_api_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
            headers={"WWW-Authenticate": "ApiKey"},
        )

    return x_api_key


async def verify_hmac_signature(
    request: Request,
    x_signature: Optional[str] = Header(None, alias="X-Signature")
) -> str:
    """
    Verify HMAC-SHA256 signature of the request body.

    The signature is calculated as:
        HMAC-SHA256(shared_secret, request_body)

    The signature should be provided as a hexadecimal string in the X-Signature header.

    Signature Format:
        - Algorithm: HMAC-SHA256
        - Input: Raw request body (bytes)
        - Secret: HMAC_SECRET environment variable
        - Output: Hex-encoded digest (e.g., "a1b2c3d4...")

    Example calculation (Python):
        ```python
        import hmac
        import hashlib

        secret = "your-shared-secret"
        body = b'{"event": "user.created"}'
        signature = hmac.new(
            secret.encode(),
            body,
            hashlib.sha256
        ).hexdigest()
        # Send signature in X-Signature header
        ```

    Args:
        request: FastAPI request object containing the body
        x_signature: HMAC signature provided in the X-Signature header

    Returns:
        str: The verified signature

    Raises:
        HTTPException: 401 if signature is missing, 403 if signature is invalid

    Example:
        ```python
        @app.post("/webhook", dependencies=[Depends(verify_hmac_signature)])
        async def webhook(data: dict):
            return {"message": "Signature verified"}
        ```
    """
    if not x_signature:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing HMAC signature. Please provide X-Signature header.",
            headers={"WWW-Authenticate": "HMAC-SHA256"},
        )

    # Get shared secret from settings
    shared_secret = settings.HMAC_SECRET

    if not shared_secret:
        # Configuration error - HMAC secret not set
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="HMAC authentication is not properly configured",
        )

    # Read the request body
    body = await request.body()

    # Calculate expected signature
    expected_signature = hmac.new(
        shared_secret.encode("utf-8"),
        body,
        hashlib.sha256
    ).hexdigest()

    # Use constant-time comparison to prevent timing attacks
    if not hmac.compare_digest(x_signature.lower(), expected_signature.lower()):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid HMAC signature. Request body may have been tampered with.",
            headers={"WWW-Authenticate": "HMAC-SHA256"},
        )

    return x_signature


async def require_auth(
    request: Request,
    api_key: str = Header(..., alias="X-API-Key"),
    signature: str = Header(..., alias="X-Signature"),
) -> dict[str, str]:
    """
    Combined authentication dependency that requires both API key and HMAC signature.

    This provides defense-in-depth by requiring:
    1. API key for basic authentication (proves identity)
    2. HMAC signature for request integrity (proves authenticity and prevents tampering)

    Both authentication methods must pass for the request to be authorized.

    Args:
        request: FastAPI request object
        api_key: API key from X-API-Key header
        signature: HMAC signature from X-Signature header

    Returns:
        dict: Dictionary containing verified credentials
            - "api_key": The verified API key
            - "signature": The verified signature

    Raises:
        HTTPException: 401 for missing/invalid credentials, 403 for invalid signature

    Example:
        ```python
        @app.post("/events", dependencies=[Depends(require_auth)])
        async def create_event(event: Event):
            return {"status": "accepted"}

        # Or access the auth info
        @app.post("/events")
        async def create_event(event: Event, auth: dict = Depends(require_auth)):
            print(f"Authenticated with key: {auth['api_key'][:8]}...")
            return {"status": "accepted"}
        ```
    """
    # Verify API key first
    verified_key = await verify_api_key(api_key)

    # Then verify HMAC signature
    verified_signature = await verify_hmac_signature(request, signature)

    return {
        "api_key": verified_key,
        "signature": verified_signature,
    }
