"""
Zapier Triggers API Python Client.

Official Python client library for the Zapier Triggers API.
Provides easy-to-use methods for sending events, retrieving inbox events,
and acknowledging event delivery.

Example:
    >>> from zapier_triggers import ZapierTriggersClient
    >>> client = ZapierTriggersClient(api_key="your-api-key")
    >>> event_id = client.send_event(
    ...     connection_id="conn_abc123",
    ...     event_type="user.created",
    ...     data={"user_id": "12345"}
    ... )
"""

__version__ = "1.0.0"

from .client import ZapierTriggersClient
from .exceptions import (
    AuthenticationError,
    IdempotencyError,
    NetworkError,
    NotFoundError,
    RateLimitError,
    ServerError,
    ValidationError,
    ZapierTriggersError,
)
from .models import (
    AcknowledgeResponse,
    EventDetails,
    EventStatus,
    InboxEvent,
    InboxResponse,
    SendEventResponse,
)

__all__ = [
    # Client
    "ZapierTriggersClient",
    # Exceptions
    "ZapierTriggersError",
    "AuthenticationError",
    "ValidationError",
    "RateLimitError",
    "NotFoundError",
    "ServerError",
    "NetworkError",
    "IdempotencyError",
    # Models
    "SendEventResponse",
    "InboxEvent",
    "InboxResponse",
    "AcknowledgeResponse",
    "EventDetails",
    "EventStatus",
]
