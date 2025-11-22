"""
Data models for the Zapier Triggers API client.

This module defines Pydantic models for API requests and responses.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, ConfigDict


class EventStatus:
    """Event status constants."""
    PENDING = "pending"
    DELIVERED = "delivered"
    DEAD = "dead"


class SendEventRequest(BaseModel):
    """Request model for sending an event."""

    connection_id: str = Field(
        ...,
        description="Unique identifier for the connection/integration",
        min_length=1,
        max_length=255,
    )
    event_data: Dict[str, Any] = Field(
        ...,
        description="The event data payload",
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "connection_id": "conn_abc123",
                "event_data": {
                    "user_id": "12345",
                    "action": "user.created",
                    "email": "user@example.com",
                }
            }
        }
    )


class SendEventResponse(BaseModel):
    """Response model for sending an event."""

    status: str = Field(..., description="Status of the request")
    event_id: str = Field(..., description="Unique event identifier")
    message: str = Field(..., description="Response message")
    timestamp: str = Field(..., description="ISO 8601 timestamp")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "accepted",
                "event_id": "evt_xyz789",
                "message": "Event queued for processing",
                "timestamp": "2025-11-10T12:00:00Z",
            }
        }
    )


class InboxEvent(BaseModel):
    """Model for an event in the inbox."""

    event_id: str = Field(..., description="Unique event identifier")
    connection_id: str = Field(..., description="Connection identifier")
    status: str = Field(..., description="Event status")
    event_data: Dict[str, Any] = Field(..., description="Event payload data")
    created_at: str = Field(..., description="ISO 8601 creation timestamp")
    updated_at: str = Field(..., description="ISO 8601 last update timestamp")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "event_id": "evt_xyz789",
                "connection_id": "conn_abc123",
                "status": "pending",
                "event_data": {"user_id": "12345"},
                "created_at": "2025-11-10T12:00:00Z",
                "updated_at": "2025-11-10T12:00:00Z",
            }
        }
    )


class InboxResponse(BaseModel):
    """Response model for inbox listing."""

    events: List[InboxEvent] = Field(..., description="List of events in inbox")
    total: int = Field(..., description="Total number of events")
    limit: int = Field(..., description="Limit applied to the query")
    offset: int = Field(..., description="Offset applied to the query")
    has_more: bool = Field(..., description="Whether more events are available")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "events": [],
                "total": 150,
                "limit": 20,
                "offset": 0,
                "has_more": True,
            }
        }
    )


class AcknowledgeRequest(BaseModel):
    """Request model for acknowledging events."""

    event_ids: List[str] = Field(
        ...,
        description="List of event IDs to acknowledge",
        min_length=1,
        max_length=100,
    )


class AcknowledgeResponse(BaseModel):
    """Response model for event acknowledgment."""

    status: str = Field(..., description="Status of the acknowledgment")
    acknowledged: int = Field(..., description="Number of events acknowledged")
    failed: List[str] = Field(..., description="List of event IDs that failed")
    timestamp: str = Field(..., description="ISO 8601 timestamp")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "success",
                "acknowledged": 5,
                "failed": [],
                "timestamp": "2025-11-10T12:00:00Z",
            }
        }
    )


class EventDetails(BaseModel):
    """Detailed event information."""

    event_id: str = Field(..., description="Unique event identifier")
    connection_id: str = Field(..., description="Connection identifier")
    status: str = Field(..., description="Event status")
    event_data: Dict[str, Any] = Field(..., description="Event payload data")
    created_at: str = Field(..., description="ISO 8601 creation timestamp")
    updated_at: str = Field(..., description="ISO 8601 last update timestamp")
    idempotency_key: Optional[str] = Field(None, description="Idempotency key")
    payload_hash: Optional[str] = Field(None, description="Payload hash")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "event_id": "evt_xyz789",
                "connection_id": "conn_abc123",
                "status": "pending",
                "event_data": {"user_id": "12345"},
                "created_at": "2025-11-10T12:00:00Z",
                "updated_at": "2025-11-10T12:00:00Z",
                "idempotency_key": "key_123",
                "payload_hash": "hash_abc",
            }
        }
    )
