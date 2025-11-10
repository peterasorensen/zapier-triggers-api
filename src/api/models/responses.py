"""
Response models for the Triggers API.

This module defines Pydantic models for API responses, including
success responses, paginated lists, and error responses.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, ConfigDict

from .events import Event


class EventCreateResponse(BaseModel):
    """
    Response model for successful event creation (HTTP 202 Accepted).

    This response indicates that the event has been accepted for
    asynchronous processing and delivery.

    Attributes:
        event_id: UUID of the created event
        status: Initial status of the event (always "pending")
        received_at: Timestamp when the event was received by the API
    """
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "event_id": "123e4567-e89b-12d3-a456-426614174000",
                "status": "pending",
                "received_at": "2025-11-10T12:00:00Z"
            }
        }
    )

    event_id: UUID = Field(
        ...,
        description="UUID of the created event"
    )
    status: str = Field(
        default="pending",
        description="Initial status of the event"
    )
    received_at: datetime = Field(
        ...,
        description="Timestamp when the event was received"
    )

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        """
        Ensure status is always 'pending' for newly created events.

        Args:
            v: The status value

        Returns:
            The validated status

        Raises:
            ValueError: If status is not 'pending'
        """
        if v != "pending":
            raise ValueError("Status for newly created events must be 'pending'")
        return v


class EventListResponse(BaseModel):
    """
    Response model for paginated event lists (GET /events).

    Uses cursor-based pagination for efficient iteration through
    large result sets.

    Attributes:
        events: List of events in the current page
        cursor: Opaque cursor for fetching the next page
        has_more: Whether more results are available
        total_count: Optional total count of matching events
    """
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "events": [
                    {
                        "id": "123e4567-e89b-12d3-a456-426614174000",
                        "connection_id": "123e4567-e89b-12d3-a456-426614174001",
                        "status": "pending",
                        "payload": {"user_id": "12345"},
                        "created_at": "2025-11-10T12:00:00Z",
                        "updated_at": "2025-11-10T12:00:00Z",
                        "payload_hash": "a1b2c3d4",
                        "retry_count": 0
                    }
                ],
                "cursor": "eyJpZCI6IjEyM2U0NTY3LWU4OWItMTJkMy1hNDU2LTQyNjYxNDE3NDAwMCJ9",
                "has_more": True,
                "total_count": 150
            }
        }
    )

    events: List[Event] = Field(
        ...,
        description="List of events in the current page"
    )
    cursor: Optional[str] = Field(
        default=None,
        description="Opaque cursor for fetching the next page"
    )
    has_more: bool = Field(
        ...,
        description="Whether more results are available"
    )
    total_count: Optional[int] = Field(
        default=None,
        ge=0,
        description="Total count of matching events (optional)"
    )

    @field_validator("events")
    @classmethod
    def validate_events_list(cls, v: List[Event]) -> List[Event]:
        """
        Validate events list.

        Args:
            v: The events list

        Returns:
            The validated events list
        """
        if not isinstance(v, list):
            raise ValueError("Events must be a list")
        return v

    @field_validator("cursor")
    @classmethod
    def validate_cursor(cls, v: Optional[str]) -> Optional[str]:
        """
        Validate cursor format if provided.

        Args:
            v: The cursor string

        Returns:
            The validated cursor
        """
        if v is not None and not isinstance(v, str):
            raise ValueError("Cursor must be a string")
        if v is not None and len(v) == 0:
            raise ValueError("Cursor cannot be empty string")
        return v


class EventAckResponse(BaseModel):
    """
    Response model for event acknowledgment (POST /events/{id}/ack).

    This response confirms that an event has been acknowledged
    by the webhook receiver.

    Attributes:
        event_id: UUID of the acknowledged event
        status: Updated status of the event (typically "delivered")
        acknowledged_at: Timestamp when acknowledgment was received
        message: Optional success message
    """
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "event_id": "123e4567-e89b-12d3-a456-426614174000",
                "status": "delivered",
                "acknowledged_at": "2025-11-10T12:01:00Z",
                "message": "Event acknowledged successfully"
            }
        }
    )

    event_id: UUID = Field(
        ...,
        description="UUID of the acknowledged event"
    )
    status: str = Field(
        ...,
        description="Updated status of the event"
    )
    acknowledged_at: datetime = Field(
        ...,
        description="Timestamp when acknowledgment was received"
    )
    message: Optional[str] = Field(
        default=None,
        description="Optional success message"
    )


class HealthResponse(BaseModel):
    """
    Response model for health check endpoint (GET /health).

    Provides information about the service status and dependencies.

    Attributes:
        status: Overall health status ("healthy", "degraded", "unhealthy")
        timestamp: Timestamp of the health check
        version: API version
        services: Status of individual service dependencies
        uptime_seconds: Service uptime in seconds
    """
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "healthy",
                "timestamp": "2025-11-10T12:00:00Z",
                "version": "1.0.0",
                "services": {
                    "database": "healthy",
                    "redis": "healthy",
                    "worker": "healthy"
                },
                "uptime_seconds": 86400
            }
        }
    )

    status: str = Field(
        ...,
        description="Overall health status"
    )
    timestamp: datetime = Field(
        ...,
        description="Timestamp of the health check"
    )
    version: str = Field(
        ...,
        description="API version"
    )
    services: Dict[str, str] = Field(
        default_factory=dict,
        description="Status of individual service dependencies"
    )
    uptime_seconds: Optional[int] = Field(
        default=None,
        ge=0,
        description="Service uptime in seconds"
    )

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        """
        Validate health status value.

        Args:
            v: The status value

        Returns:
            The validated status

        Raises:
            ValueError: If status is not a valid value
        """
        valid_statuses = ["healthy", "degraded", "unhealthy"]
        if v not in valid_statuses:
            raise ValueError(f"Status must be one of: {', '.join(valid_statuses)}")
        return v


class ErrorResponse(BaseModel):
    """
    Standard error response format for API errors.

    Provides consistent error reporting across all endpoints.

    Attributes:
        error: Error type/code (e.g., "validation_error", "not_found")
        message: Human-readable error message
        details: Optional additional details about the error
        request_id: Optional request ID for tracking
        timestamp: Timestamp when the error occurred
    """
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "error": "validation_error",
                "message": "Invalid request payload",
                "details": {
                    "field": "payload",
                    "issue": "Payload cannot be empty"
                },
                "request_id": "req_123e4567",
                "timestamp": "2025-11-10T12:00:00Z"
            }
        }
    )

    error: str = Field(
        ...,
        description="Error type/code",
        min_length=1
    )
    message: str = Field(
        ...,
        description="Human-readable error message",
        min_length=1
    )
    details: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Additional details about the error"
    )
    request_id: Optional[str] = Field(
        default=None,
        description="Request ID for tracking"
    )
    timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp when the error occurred"
    )

    @field_validator("error")
    @classmethod
    def validate_error_code(cls, v: str) -> str:
        """
        Validate error code format.

        Args:
            v: The error code

        Returns:
            The validated error code

        Raises:
            ValueError: If error code is invalid
        """
        if not v or not v.strip():
            raise ValueError("Error code cannot be empty")
        # Convert to snake_case if not already
        return v.lower().replace(" ", "_").replace("-", "_")

    @field_validator("message")
    @classmethod
    def validate_message(cls, v: str) -> str:
        """
        Validate error message is not empty.

        Args:
            v: The error message

        Returns:
            The validated message

        Raises:
            ValueError: If message is empty
        """
        if not v or not v.strip():
            raise ValueError("Error message cannot be empty")
        return v.strip()


class MetricsResponse(BaseModel):
    """
    Response model for metrics endpoint (GET /metrics).

    Provides statistics about event processing and delivery.

    Attributes:
        total_events: Total number of events processed
        events_by_status: Count of events grouped by status
        avg_delivery_time_ms: Average delivery time in milliseconds
        success_rate: Percentage of successfully delivered events
        timestamp: Timestamp of the metrics snapshot
        period: Time period covered by the metrics
    """
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "total_events": 10000,
                "events_by_status": {
                    "pending": 150,
                    "delivered": 9500,
                    "dead": 350
                },
                "avg_delivery_time_ms": 245.5,
                "success_rate": 95.0,
                "timestamp": "2025-11-10T12:00:00Z",
                "period": "last_24h"
            }
        }
    )

    total_events: int = Field(
        ...,
        ge=0,
        description="Total number of events processed"
    )
    events_by_status: Dict[str, int] = Field(
        ...,
        description="Count of events grouped by status"
    )
    avg_delivery_time_ms: Optional[float] = Field(
        default=None,
        ge=0,
        description="Average delivery time in milliseconds"
    )
    success_rate: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=100.0,
        description="Percentage of successfully delivered events"
    )
    timestamp: datetime = Field(
        ...,
        description="Timestamp of the metrics snapshot"
    )
    period: Optional[str] = Field(
        default=None,
        description="Time period covered by the metrics"
    )

    @field_validator("events_by_status")
    @classmethod
    def validate_status_counts(cls, v: Dict[str, int]) -> Dict[str, int]:
        """
        Validate status counts are non-negative.

        Args:
            v: The status counts dictionary

        Returns:
            The validated status counts

        Raises:
            ValueError: If any count is negative
        """
        for status, count in v.items():
            if count < 0:
                raise ValueError(f"Count for status '{status}' cannot be negative")
        return v
