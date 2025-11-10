"""
Core module for Zapier Triggers API.

This module contains core functionality including configuration,
custom exceptions, and shared utilities.
"""

from src.core.config import Settings, settings
from src.core.exceptions import (
    AuthenticationError,
    AuthorizationError,
    DuplicateEventError,
    EventNotFoundError,
    ExternalServiceError,
    RateLimitExceededError,
    ResourceNotFoundError,
    ServiceUnavailableError,
    ValidationError,
    ZapierTriggersAPIError,
)

__all__ = [
    # Configuration
    "Settings",
    "settings",
    # Exceptions
    "ZapierTriggersAPIError",
    "EventNotFoundError",
    "DuplicateEventError",
    "AuthenticationError",
    "AuthorizationError",
    "ValidationError",
    "ResourceNotFoundError",
    "ServiceUnavailableError",
    "RateLimitExceededError",
    "ExternalServiceError",
]
