"""
Custom exceptions for the Zapier Triggers API client.

This module defines exception classes for handling various error scenarios
when interacting with the Zapier Triggers API.
"""


class ZapierTriggersError(Exception):
    """Base exception for all Zapier Triggers API errors."""

    def __init__(self, message: str, status_code: int = None, response_data: dict = None):
        """
        Initialize the exception.

        Args:
            message: Human-readable error message
            status_code: HTTP status code from the API response
            response_data: Full response data from the API
        """
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.response_data = response_data or {}


class AuthenticationError(ZapierTriggersError):
    """
    Raised when authentication fails.

    This typically occurs when the API key is invalid or missing.
    """
    pass


class ValidationError(ZapierTriggersError):
    """
    Raised when request validation fails.

    This occurs when the request data doesn't meet API requirements.
    """
    pass


class RateLimitError(ZapierTriggersError):
    """
    Raised when rate limit is exceeded.

    The client should implement backoff and retry logic when this occurs.
    """

    def __init__(self, message: str, retry_after: int = None, **kwargs):
        """
        Initialize the rate limit exception.

        Args:
            message: Human-readable error message
            retry_after: Number of seconds to wait before retrying
            **kwargs: Additional arguments passed to parent class
        """
        super().__init__(message, **kwargs)
        self.retry_after = retry_after


class NotFoundError(ZapierTriggersError):
    """
    Raised when a requested resource is not found.

    This typically occurs when querying for a non-existent event.
    """
    pass


class ServerError(ZapierTriggersError):
    """
    Raised when the API returns a server error (5xx).

    The client should implement retry logic for these errors.
    """
    pass


class NetworkError(ZapierTriggersError):
    """
    Raised when a network error occurs.

    This includes connection timeouts, DNS failures, etc.
    """
    pass


class IdempotencyError(ZapierTriggersError):
    """
    Raised when an idempotency key conflict occurs.

    This happens when the same idempotency key is used for different request data.
    """
    pass
