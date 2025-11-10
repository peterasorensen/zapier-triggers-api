"""
Authentication module for Zapier Triggers API.

This module provides authentication and security middleware for the API,
including API key verification and HMAC signature validation.

Exported Dependencies:
    - verify_api_key: Verifies API key from X-API-Key header
    - verify_hmac_signature: Verifies HMAC-SHA256 signature from X-Signature header
    - require_auth: Combined dependency requiring both API key and HMAC signature

Usage:
    from src.api.auth import verify_api_key, verify_hmac_signature, require_auth
    from fastapi import Depends

    # Use individual auth methods
    @app.get("/protected", dependencies=[Depends(verify_api_key)])
    async def api_key_protected():
        return {"message": "API key verified"}

    # Use combined auth (recommended for sensitive endpoints)
    @app.post("/events", dependencies=[Depends(require_auth)])
    async def create_event(event: dict):
        return {"status": "accepted"}
"""

from .middleware import (
    require_auth,
    verify_api_key,
    verify_hmac_signature,
)

__all__ = [
    "verify_api_key",
    "verify_hmac_signature",
    "require_auth",
]
