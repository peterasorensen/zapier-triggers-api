"""
Route modules for the Zapier Triggers API.

This package contains all API route handlers organized by resource:
- events: Event ingestion and retrieval endpoints
- inbox: Event listing and acknowledgment endpoints
- health: Health check endpoints

All routers can be imported from this module for easy registration with FastAPI.
"""
from fastapi import APIRouter

from .events import router as events_router
from .inbox import router as inbox_router
from .health import router as health_router

__all__ = [
    "events_router",
    "inbox_router",
    "health_router",
    "register_routers"
]


def register_routers(app_router: APIRouter) -> None:
    """
    Register all route modules with the main application router.

    This is a convenience function that registers all routers with their
    appropriate prefixes and tags. It can be used to centralize router
    registration in the main application.

    Args:
        app_router: The main FastAPI application router or app instance

    Example:
        ```python
        from fastapi import FastAPI
        from src.api.routes import register_routers

        app = FastAPI()
        register_routers(app)
        ```
    """
    # Health check endpoint (no prefix, available at root)
    app_router.include_router(health_router)

    # Events endpoints (with /events prefix)
    app_router.include_router(events_router)

    # Inbox endpoints (with /inbox prefix)
    app_router.include_router(inbox_router)
