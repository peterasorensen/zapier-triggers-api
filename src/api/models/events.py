"""
Event models for the Triggers API.

This module defines Pydantic models for event-related data structures,
including event creation, storage, and status tracking.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, ConfigDict


class EventStatus(str, Enum):
    """
    Enum representing the possible statuses of an event.

    Attributes:
        PENDING: Event has been received and is waiting to be delivered
        DELIVERED: Event has been successfully delivered to the webhook
        DEAD: Event delivery failed after all retry attempts
    """
    PENDING = "pending"
    DELIVERED = "delivered"
    DEAD = "dead"


class EventPayload(BaseModel):
    """
    Generic JSON payload model for event data.

    This model accepts any valid JSON structure, allowing flexibility
    for different event types and data formats.
    """
    model_config = ConfigDict(
        extra="allow",
        json_schema_extra={
            "example": {
                "user_id": "12345",
                "action": "user.created",
                "timestamp": "2025-11-10T12:00:00Z",
                "data": {
                    "email": "user@example.com",
                    "name": "John Doe"
                }
            }
        }
    )

    @field_validator("*")
    @classmethod
    def validate_json_serializable(cls, v: Any) -> Any:
        """
        Ensure all values are JSON serializable.

        Args:
            v: The value to validate

        Returns:
            The validated value

        Raises:
            ValueError: If the value is not JSON serializable
        """
        import json
        try:
            json.dumps(v)
            return v
        except (TypeError, ValueError) as e:
            raise ValueError(f"Value must be JSON serializable: {e}")


class EventCreate(BaseModel):
    """
    Request model for creating a new event via POST /events.

    Attributes:
        payload: The event data as a JSON object
        connection_id: UUID identifying the connection/webhook to deliver to
        metadata: Optional metadata about the event (tags, source info, etc.)
    """
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "payload": {
                    "user_id": "12345",
                    "action": "user.created",
                    "email": "user@example.com"
                },
                "connection_id": "123e4567-e89b-12d3-a456-426614174000",
                "metadata": {
                    "source": "api",
                    "environment": "production",
                    "tags": ["user", "signup"]
                }
            }
        }
    )

    payload: Dict[str, Any] = Field(
        ...,
        description="The event data as a JSON object",
        min_length=1
    )
    connection_id: UUID = Field(
        ...,
        description="UUID of the connection/webhook to deliver this event to"
    )
    metadata: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Optional metadata about the event (source, tags, etc.)"
    )

    @field_validator("payload")
    @classmethod
    def validate_payload_not_empty(cls, v: Dict[str, Any]) -> Dict[str, Any]:
        """
        Ensure payload is not empty.

        Args:
            v: The payload dictionary

        Returns:
            The validated payload

        Raises:
            ValueError: If the payload is empty
        """
        if not v:
            raise ValueError("Payload cannot be empty")
        return v

    @field_validator("metadata")
    @classmethod
    def validate_metadata(cls, v: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """
        Validate metadata if provided.

        Args:
            v: The metadata dictionary

        Returns:
            The validated metadata
        """
        if v is not None and not isinstance(v, dict):
            raise ValueError("Metadata must be a dictionary")
        return v


class Event(BaseModel):
    """
    Full event model representing a stored event in the database.

    This model includes all fields for an event, including system-generated
    fields like id, timestamps, and delivery status.

    Attributes:
        id: Unique identifier for the event
        connection_id: UUID of the connection/webhook this event belongs to
        status: Current delivery status of the event
        payload: The event data as a JSON object
        created_at: Timestamp when the event was created
        updated_at: Timestamp when the event was last updated
        idempotency_key: Optional key for idempotent event creation
        payload_hash: Hash of the payload for deduplication
        metadata: Optional metadata about the event
        retry_count: Number of delivery attempts made
        max_retries: Maximum number of retry attempts allowed
        last_retry_at: Timestamp of the last retry attempt
        retry_errors: List of error messages from failed attempts
        last_error: Last error message if delivery failed
        next_retry_at: Timestamp for the next retry attempt
    """
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": "123e4567-e89b-12d3-a456-426614174000",
                "connection_id": "123e4567-e89b-12d3-a456-426614174001",
                "status": "pending",
                "payload": {
                    "user_id": "12345",
                    "action": "user.created"
                },
                "created_at": "2025-11-10T12:00:00Z",
                "updated_at": "2025-11-10T12:00:00Z",
                "idempotency_key": "unique-key-123",
                "payload_hash": "a1b2c3d4e5f6",
                "metadata": {
                    "source": "api"
                },
                "retry_count": 0,
                "max_retries": 5,
                "last_retry_at": None,
                "retry_errors": [],
                "last_error": None,
                "next_retry_at": None
            }
        }
    )

    id: UUID = Field(
        ...,
        description="Unique identifier for the event"
    )
    connection_id: UUID = Field(
        ...,
        description="UUID of the connection/webhook this event belongs to"
    )
    status: EventStatus = Field(
        ...,
        description="Current delivery status of the event"
    )
    payload: Dict[str, Any] = Field(
        ...,
        description="The event data as a JSON object"
    )
    created_at: datetime = Field(
        ...,
        description="Timestamp when the event was created"
    )
    updated_at: datetime = Field(
        ...,
        description="Timestamp when the event was last updated"
    )
    idempotency_key: Optional[str] = Field(
        default=None,
        description="Optional key for idempotent event creation",
        max_length=255
    )
    payload_hash: str = Field(
        ...,
        description="Hash of the payload for deduplication",
        max_length=64
    )
    metadata: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Optional metadata about the event"
    )
    retry_count: int = Field(
        default=0,
        ge=0,
        description="Number of delivery attempts made"
    )
    max_retries: int = Field(
        default=5,
        ge=1,
        le=10,
        description="Maximum number of retry attempts allowed"
    )
    last_retry_at: Optional[datetime] = Field(
        default=None,
        description="Timestamp of the last retry attempt"
    )
    retry_errors: list[str] = Field(
        default_factory=list,
        description="List of error messages from failed attempts"
    )
    last_error: Optional[str] = Field(
        default=None,
        description="Last error message if delivery failed"
    )
    next_retry_at: Optional[datetime] = Field(
        default=None,
        description="Timestamp for the next retry attempt"
    )

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: EventStatus) -> EventStatus:
        """
        Validate event status.

        Args:
            v: The event status

        Returns:
            The validated status
        """
        if v not in EventStatus:
            raise ValueError(f"Invalid status: {v}")
        return v

    @field_validator("retry_count")
    @classmethod
    def validate_retry_count(cls, v: int) -> int:
        """
        Validate retry count is non-negative.

        Args:
            v: The retry count

        Returns:
            The validated retry count

        Raises:
            ValueError: If retry count is negative
        """
        if v < 0:
            raise ValueError("Retry count cannot be negative")
        return v

    @field_validator("max_retries")
    @classmethod
    def validate_max_retries(cls, v: int) -> int:
        """
        Validate max_retries is within allowed range.

        Args:
            v: The max retries value

        Returns:
            The validated max retries value

        Raises:
            ValueError: If max_retries is out of range
        """
        if v < 1:
            raise ValueError("max_retries must be at least 1")
        if v > 10:
            raise ValueError("max_retries cannot exceed 10")
        return v
