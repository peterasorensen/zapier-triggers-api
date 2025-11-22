"""Event model for storing and managing trigger events."""

from datetime import datetime
from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field
import hashlib
import json


class EventStatus(str, Enum):
    """Event processing status."""
    PENDING = "pending"
    DELIVERED = "delivered"
    DEAD = "dead"


class Event(BaseModel):
    """
    Event model representing a trigger event in the system.

    Attributes:
        connection_id: Unique identifier for the connection/app
        event_id: Unique identifier for the event
        idempotency_key: Key to ensure event idempotency
        status: Current processing status of the event
        payload: The actual event data
        payload_hash: SHA-256 hash of the payload for integrity
        created_at: Timestamp when event was created
        updated_at: Timestamp when event was last updated
        retry_count: Number of processing attempts
        max_retries: Maximum number of retry attempts
        last_retry_at: Timestamp of the last retry attempt
        retry_errors: List of error messages from failed attempts
        error_message: Last error message if any
    """
    connection_id: str = Field(..., description="Connection/app identifier")
    event_id: str = Field(..., description="Unique event identifier")
    idempotency_key: str = Field(..., description="Idempotency key for deduplication")
    status: EventStatus = Field(default=EventStatus.PENDING, description="Event status")
    payload: dict[str, Any] = Field(..., description="Event payload data")
    payload_hash: Optional[str] = Field(None, description="SHA-256 hash of payload")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="Creation timestamp")
    updated_at: datetime = Field(default_factory=datetime.utcnow, description="Last update timestamp")
    retry_count: int = Field(default=0, description="Number of retry attempts")
    max_retries: int = Field(default=5, description="Maximum retry attempts")
    last_retry_at: Optional[datetime] = Field(None, description="Timestamp of the last retry attempt")
    retry_errors: list[str] = Field(default_factory=list, description="List of error messages from failed attempts")
    error_message: Optional[str] = Field(None, description="Last error message if any")

    def compute_payload_hash(self) -> str:
        """Compute SHA-256 hash of the payload."""
        payload_str = json.dumps(self.payload, sort_keys=True)
        return hashlib.sha256(payload_str.encode()).hexdigest()

    def model_post_init(self, __context: Any) -> None:
        """Post-initialization hook to compute payload hash."""
        if not self.payload_hash:
            self.payload_hash = self.compute_payload_hash()

    def to_dynamodb_item(self) -> dict[str, Any]:
        """
        Convert event to DynamoDB item format.

        Returns:
            Dictionary formatted for DynamoDB put_item
        """
        item = {
            "connection_id": self.connection_id,
            "event_id": self.event_id,
            "idempotency_key": self.idempotency_key,
            "status": self.status.value,
            "payload": self.payload,
            "payload_hash": self.payload_hash,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "retry_count": self.retry_count,
            "max_retries": self.max_retries,
            "retry_errors": self.retry_errors,
        }

        # Add optional fields only if they have values
        if self.last_retry_at is not None:
            item["last_retry_at"] = self.last_retry_at.isoformat()
        if self.error_message is not None:
            item["error_message"] = self.error_message

        return item

    @classmethod
    def from_dynamodb_item(cls, item: dict[str, Any]) -> "Event":
        """
        Create Event instance from DynamoDB item.

        Args:
            item: DynamoDB item dictionary

        Returns:
            Event instance
        """
        return cls(
            connection_id=item["connection_id"],
            event_id=item["event_id"],
            idempotency_key=item["idempotency_key"],
            status=EventStatus(item["status"]),
            payload=item["payload"],
            payload_hash=item.get("payload_hash"),
            created_at=datetime.fromisoformat(item["created_at"]),
            updated_at=datetime.fromisoformat(item["updated_at"]),
            retry_count=item.get("retry_count", 0),
            max_retries=item.get("max_retries", 5),
            last_retry_at=datetime.fromisoformat(item["last_retry_at"]) if item.get("last_retry_at") else None,
            retry_errors=item.get("retry_errors", []),
            error_message=item.get("error_message"),
        )

    class Config:
        """Pydantic configuration."""
        use_enum_values = False
