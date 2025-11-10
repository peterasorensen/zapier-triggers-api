"""
Custom exception classes for Zapier Triggers API.

This module defines domain-specific exceptions that are used throughout
the application for error handling and reporting.
"""


class ZapierTriggersAPIError(Exception):
    """
    Base exception class for all Zapier Triggers API errors.

    All custom exceptions should inherit from this class to allow
    for centralized exception handling.
    """

    def __init__(self, message: str, status_code: int = 500) -> None:
        """
        Initialize the base exception.

        Args:
            message: Human-readable error message.
            status_code: HTTP status code associated with this error.
        """
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)


class EventNotFoundError(ZapierTriggersAPIError):
    """
    Exception raised when a requested event subscription is not found.

    This typically corresponds to a 404 HTTP status code.
    """

    def __init__(self, event_id: str) -> None:
        """
        Initialize the EventNotFoundError.

        Args:
            event_id: The ID of the event that was not found.
        """
        self.event_id = event_id
        message = f"Event subscription with ID '{event_id}' not found"
        super().__init__(message=message, status_code=404)


class DuplicateEventError(ZapierTriggersAPIError):
    """
    Exception raised when attempting to create a duplicate event subscription.

    This typically corresponds to a 409 HTTP status code (Conflict).
    """

    def __init__(self, event_id: str) -> None:
        """
        Initialize the DuplicateEventError.

        Args:
            event_id: The ID of the duplicate event.
        """
        self.event_id = event_id
        message = f"Event subscription with ID '{event_id}' already exists"
        super().__init__(message=message, status_code=409)


class AuthenticationError(ZapierTriggersAPIError):
    """
    Exception raised when authentication fails.

    This typically corresponds to a 401 HTTP status code (Unauthorized).
    """

    def __init__(self, message: str = "Authentication failed") -> None:
        """
        Initialize the AuthenticationError.

        Args:
            message: Custom error message. Defaults to "Authentication failed".
        """
        super().__init__(message=message, status_code=401)


class AuthorizationError(ZapierTriggersAPIError):
    """
    Exception raised when authorization fails.

    This typically corresponds to a 403 HTTP status code (Forbidden).
    """

    def __init__(self, message: str = "Insufficient permissions") -> None:
        """
        Initialize the AuthorizationError.

        Args:
            message: Custom error message. Defaults to "Insufficient permissions".
        """
        super().__init__(message=message, status_code=403)


class ValidationError(ZapierTriggersAPIError):
    """
    Exception raised when request validation fails.

    This typically corresponds to a 400 HTTP status code (Bad Request).
    """

    def __init__(self, message: str, field: str | None = None) -> None:
        """
        Initialize the ValidationError.

        Args:
            message: Description of the validation error.
            field: The field that failed validation (optional).
        """
        self.field = field
        if field:
            full_message = f"Validation error for field '{field}': {message}"
        else:
            full_message = f"Validation error: {message}"
        super().__init__(message=full_message, status_code=400)


class ResourceNotFoundError(ZapierTriggersAPIError):
    """
    Exception raised when a requested resource is not found.

    This is a more generic version of EventNotFoundError for other resources.
    This typically corresponds to a 404 HTTP status code.
    """

    def __init__(self, resource_type: str, resource_id: str) -> None:
        """
        Initialize the ResourceNotFoundError.

        Args:
            resource_type: The type of resource (e.g., "webhook", "subscription").
            resource_id: The ID of the resource that was not found.
        """
        self.resource_type = resource_type
        self.resource_id = resource_id
        message = f"{resource_type} with ID '{resource_id}' not found"
        super().__init__(message=message, status_code=404)


class ServiceUnavailableError(ZapierTriggersAPIError):
    """
    Exception raised when a required service is unavailable.

    This typically corresponds to a 503 HTTP status code (Service Unavailable).
    """

    def __init__(self, service_name: str, message: str | None = None) -> None:
        """
        Initialize the ServiceUnavailableError.

        Args:
            service_name: The name of the unavailable service.
            message: Optional custom error message.
        """
        self.service_name = service_name
        if message:
            full_message = f"Service '{service_name}' unavailable: {message}"
        else:
            full_message = f"Service '{service_name}' is currently unavailable"
        super().__init__(message=full_message, status_code=503)


class RateLimitExceededError(ZapierTriggersAPIError):
    """
    Exception raised when API rate limits are exceeded.

    This typically corresponds to a 429 HTTP status code (Too Many Requests).
    """

    def __init__(self, retry_after: int | None = None) -> None:
        """
        Initialize the RateLimitExceededError.

        Args:
            retry_after: Number of seconds to wait before retrying (optional).
        """
        self.retry_after = retry_after
        message = "Rate limit exceeded"
        if retry_after:
            message += f". Retry after {retry_after} seconds"
        super().__init__(message=message, status_code=429)


class ExternalServiceError(ZapierTriggersAPIError):
    """
    Exception raised when an external service (AWS, etc.) fails.

    This typically corresponds to a 502 HTTP status code (Bad Gateway).
    """

    def __init__(self, service_name: str, original_error: Exception) -> None:
        """
        Initialize the ExternalServiceError.

        Args:
            service_name: The name of the external service.
            original_error: The original exception from the external service.
        """
        self.service_name = service_name
        self.original_error = original_error
        message = f"External service '{service_name}' error: {str(original_error)}"
        super().__init__(message=message, status_code=502)
