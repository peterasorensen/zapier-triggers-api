"""
DynamoDB storage service for event persistence.

This module provides the StorageService class for managing event storage
in DynamoDB with support for idempotent writes, queries, and updates.
"""

import os
import json
import base64
from typing import Optional
from datetime import datetime
import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError
from aws_lambda_powertools import Logger, Tracer

from src.models import Event, EventStatus

# Initialize AWS Lambda Powertools
logger = Logger(child=True, service="storage-service")
tracer = Tracer(service="storage-service")


class StorageServiceError(Exception):
    """Base exception for storage service errors."""
    pass


class DuplicateEventError(StorageServiceError):
    """Raised when attempting to create a duplicate event."""
    pass


class EventNotFoundError(StorageServiceError):
    """Raised when an event is not found."""
    pass


class StorageService:
    """
    Service for managing event persistence in DynamoDB.

    This service handles all CRUD operations for events, including
    idempotent writes, pagination, and status updates.

    Attributes:
        table_name: Name of the DynamoDB table
        table: DynamoDB table resource
    """

    def __init__(self, table_name: Optional[str] = None):
        """
        Initialize the StorageService.

        Args:
            table_name: Name of the DynamoDB table. If not provided,
                       reads from DYNAMODB_TABLE_NAME environment variable.

        Raises:
            ValueError: If table_name is not provided and not set in environment
        """
        self.table_name = table_name or os.environ.get("DYNAMODB_TABLE_NAME")
        if not self.table_name:
            raise ValueError(
                "table_name must be provided or DYNAMODB_TABLE_NAME environment "
                "variable must be set"
            )

        # Initialize DynamoDB resource
        self.dynamodb = boto3.resource("dynamodb")
        self.table = self.dynamodb.Table(self.table_name)

        logger.info(
            "StorageService initialized",
            extra={"table_name": self.table_name}
        )

    @tracer.capture_method
    async def create_event(self, event: Event) -> Event:
        """
        Store a new event in DynamoDB with idempotency check.

        Uses conditional write to prevent duplicate events based on
        the primary key (connection_id + event_id).

        Args:
            event: Event object to store

        Returns:
            The created Event object

        Raises:
            DuplicateEventError: If an event with the same key already exists
            StorageServiceError: For other storage-related errors
        """
        try:
            # Ensure timestamps are set
            if not event.created_at:
                event.created_at = datetime.utcnow()
            if not event.updated_at:
                event.updated_at = datetime.utcnow()

            # Ensure payload hash is computed
            if not event.payload_hash:
                event.payload_hash = event.compute_payload_hash()

            # Convert to DynamoDB item
            item = event.to_dynamodb_item()

            # Perform conditional write (prevent duplicates)
            self.table.put_item(
                Item=item,
                ConditionExpression="attribute_not_exists(connection_id) AND attribute_not_exists(event_id)"
            )

            logger.info(
                "Event created successfully",
                extra={
                    "connection_id": event.connection_id,
                    "event_id": event.event_id,
                    "idempotency_key": event.idempotency_key,
                }
            )

            return event

        except ClientError as e:
            if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
                logger.warning(
                    "Duplicate event detected",
                    extra={
                        "connection_id": event.connection_id,
                        "event_id": event.event_id,
                        "idempotency_key": event.idempotency_key,
                    }
                )
                raise DuplicateEventError(
                    f"Event with connection_id={event.connection_id} and "
                    f"event_id={event.event_id} already exists"
                )
            else:
                logger.error(
                    "Failed to create event",
                    extra={
                        "connection_id": event.connection_id,
                        "event_id": event.event_id,
                        "error": str(e),
                    }
                )
                raise StorageServiceError(f"Failed to create event: {str(e)}")

    @tracer.capture_method
    async def get_event(
        self,
        connection_id: str,
        event_id: str
    ) -> Optional[Event]:
        """
        Retrieve a single event by its primary key.

        Args:
            connection_id: Connection/app identifier (partition key)
            event_id: Event identifier (sort key)

        Returns:
            Event object if found, None otherwise

        Raises:
            StorageServiceError: For storage-related errors
        """
        try:
            response = self.table.get_item(
                Key={
                    "connection_id": connection_id,
                    "event_id": event_id,
                }
            )

            item = response.get("Item")
            if not item:
                logger.info(
                    "Event not found",
                    extra={
                        "connection_id": connection_id,
                        "event_id": event_id,
                    }
                )
                return None

            # Convert DynamoDB item to Event
            event = Event.from_dynamodb_item(item)

            logger.info(
                "Event retrieved successfully",
                extra={
                    "connection_id": connection_id,
                    "event_id": event_id,
                    "status": event.status.value,
                }
            )

            return event

        except ClientError as e:
            logger.error(
                "Failed to retrieve event",
                extra={
                    "connection_id": connection_id,
                    "event_id": event_id,
                    "error": str(e),
                }
            )
            raise StorageServiceError(f"Failed to retrieve event: {str(e)}")

    @tracer.capture_method
    async def list_events(
        self,
        connection_id: str,
        status: Optional[str] = None,
        limit: int = 50,
        cursor: Optional[str] = None
    ) -> tuple[list[Event], Optional[str]]:
        """
        Query events for a connection with optional filtering and pagination.

        Args:
            connection_id: Connection/app identifier to query
            status: Optional status filter (pending, delivered, dead)
            limit: Maximum number of events to return (default: 50, max: 100)
            cursor: Pagination cursor (encoded last evaluated key)

        Returns:
            Tuple of (list of Event objects, next cursor or None)

        Raises:
            ValueError: If limit exceeds maximum allowed or status is invalid
            StorageServiceError: For storage-related errors
        """
        # Validate and cap limit
        if limit > 100:
            raise ValueError("Limit cannot exceed 100")

        try:
            # Build query parameters
            query_params = {
                "KeyConditionExpression": Key("connection_id").eq(connection_id),
                "Limit": limit,
                "ScanIndexForward": False,  # Sort by event_id descending (newest first)
            }

            # Add status filter if provided
            if status:
                # Validate status
                try:
                    EventStatus(status)
                except ValueError:
                    raise ValueError(
                        f"Invalid status: {status}. Must be one of: "
                        f"{', '.join([s.value for s in EventStatus])}"
                    )

                query_params["FilterExpression"] = Key("status").eq(status)

            # Add pagination cursor if provided
            if cursor:
                try:
                    # Decode base64-encoded cursor
                    decoded_cursor = json.loads(base64.b64decode(cursor))
                    query_params["ExclusiveStartKey"] = decoded_cursor
                except Exception as e:
                    logger.warning(
                        "Invalid pagination cursor",
                        extra={"cursor": cursor, "error": str(e)}
                    )
                    raise ValueError(f"Invalid pagination cursor: {str(e)}")

            # Execute query
            response = self.table.query(**query_params)

            # Convert items to Events
            events = [
                Event.from_dynamodb_item(item)
                for item in response.get("Items", [])
            ]

            # Prepare next cursor if there are more results
            next_cursor = None
            if "LastEvaluatedKey" in response:
                encoded_key = base64.b64encode(
                    json.dumps(response["LastEvaluatedKey"]).encode()
                ).decode()
                next_cursor = encoded_key

            logger.info(
                "Events listed successfully",
                extra={
                    "connection_id": connection_id,
                    "status_filter": status,
                    "count": len(events),
                    "has_more": next_cursor is not None,
                }
            )

            return events, next_cursor

        except ValueError:
            # Re-raise validation errors
            raise
        except ClientError as e:
            logger.error(
                "Failed to list events",
                extra={
                    "connection_id": connection_id,
                    "status_filter": status,
                    "error": str(e),
                }
            )
            raise StorageServiceError(f"Failed to list events: {str(e)}")

    @tracer.capture_method
    async def update_event_status(
        self,
        connection_id: str,
        event_id: str,
        status: str,
        error_message: Optional[str] = None,
        increment_retry: bool = False
    ) -> Event:
        """
        Update the status of an event with optional retry tracking.

        Args:
            connection_id: Connection/app identifier
            event_id: Event identifier
            status: New status value
            error_message: Optional error message to store
            increment_retry: Whether to increment retry_count and update retry fields

        Returns:
            Updated Event object

        Raises:
            ValueError: If status is invalid
            EventNotFoundError: If event doesn't exist
            StorageServiceError: For other storage-related errors
        """
        # Validate status
        try:
            event_status = EventStatus(status)
        except ValueError:
            raise ValueError(
                f"Invalid status: {status}. Must be one of: "
                f"{', '.join([s.value for s in EventStatus])}"
            )

        try:
            # Build update expression
            update_expression = "SET #status = :status, updated_at = :updated_at"
            expression_attribute_names = {"#status": "status"}
            expression_attribute_values = {
                ":status": event_status.value,
                ":updated_at": datetime.utcnow().isoformat(),
            }

            # Add error message if provided
            if error_message is not None:
                update_expression += ", error_message = :error_message"
                expression_attribute_values[":error_message"] = error_message

            # Handle retry tracking
            if increment_retry:
                update_expression += ", retry_count = retry_count + :inc, last_retry_at = :last_retry_at"
                expression_attribute_values[":inc"] = 1
                expression_attribute_values[":last_retry_at"] = datetime.utcnow().isoformat()

                # Append error to retry_errors list if error_message provided
                if error_message is not None:
                    update_expression += ", retry_errors = list_append(if_not_exists(retry_errors, :empty_list), :new_error)"
                    expression_attribute_values[":empty_list"] = []
                    expression_attribute_values[":new_error"] = [error_message]

            # Update with conditional check that event exists
            response = self.table.update_item(
                Key={
                    "connection_id": connection_id,
                    "event_id": event_id,
                },
                UpdateExpression=update_expression,
                ExpressionAttributeNames=expression_attribute_names,
                ExpressionAttributeValues=expression_attribute_values,
                ConditionExpression="attribute_exists(connection_id) AND attribute_exists(event_id)",
                ReturnValues="ALL_NEW"
            )

            # Convert updated item to Event
            updated_event = Event.from_dynamodb_item(response["Attributes"])

            logger.info(
                "Event status updated successfully",
                extra={
                    "connection_id": connection_id,
                    "event_id": event_id,
                    "new_status": status,
                    "has_error": error_message is not None,
                    "retry_incremented": increment_retry,
                    "retry_count": updated_event.retry_count if increment_retry else None,
                }
            )

            return updated_event

        except ClientError as e:
            if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
                logger.warning(
                    "Event not found for status update",
                    extra={
                        "connection_id": connection_id,
                        "event_id": event_id,
                    }
                )
                raise EventNotFoundError(
                    f"Event with connection_id={connection_id} and "
                    f"event_id={event_id} not found"
                )
            else:
                logger.error(
                    "Failed to update event status",
                    extra={
                        "connection_id": connection_id,
                        "event_id": event_id,
                        "new_status": status,
                        "error": str(e),
                    }
                )
                raise StorageServiceError(f"Failed to update event status: {str(e)}")

    @tracer.capture_method
    async def track_retry_attempt(
        self,
        connection_id: str,
        event_id: str,
        error_message: str,
        should_retry: bool = True
    ) -> Event:
        """
        Track a retry attempt for a failed event.

        This method increments the retry count, updates last_retry_at timestamp,
        and appends the error to the retry_errors list. It keeps the status as PENDING
        if should_retry is True, otherwise marks it as DEAD.

        Args:
            connection_id: Connection/app identifier
            event_id: Event identifier
            error_message: Error message from the failed attempt
            should_retry: Whether to keep retrying or mark as DEAD

        Returns:
            Updated Event object with retry tracking

        Raises:
            EventNotFoundError: If event doesn't exist
            StorageServiceError: For other storage-related errors
        """
        status = EventStatus.PENDING if should_retry else EventStatus.DEAD

        logger.info(
            "Tracking retry attempt",
            extra={
                "connection_id": connection_id,
                "event_id": event_id,
                "should_retry": should_retry,
                "new_status": status.value,
            }
        )

        return await self.update_event_status(
            connection_id=connection_id,
            event_id=event_id,
            status=status.value,
            error_message=error_message,
            increment_retry=True
        )

    @tracer.capture_method
    async def ack_event(
        self,
        connection_id: str,
        event_id: str
    ) -> Event:
        """
        Acknowledge an event by marking it as delivered.

        This is a convenience method that updates the event status to DELIVERED.

        Args:
            connection_id: Connection/app identifier
            event_id: Event identifier

        Returns:
            Updated Event object with DELIVERED status

        Raises:
            EventNotFoundError: If event doesn't exist
            StorageServiceError: For other storage-related errors
        """
        logger.info(
            "Acknowledging event",
            extra={
                "connection_id": connection_id,
                "event_id": event_id,
            }
        )

        return await self.update_event_status(
            connection_id=connection_id,
            event_id=event_id,
            status=EventStatus.DELIVERED.value
        )

    async def save_event(self, event: Event, allow_overwrite: bool = False) -> bool:
        """
        Save an event to DynamoDB.

        Args:
            event: Event object to save
            allow_overwrite: If True, allow overwriting existing events

        Returns:
            True if event was saved, False if duplicate detected

        Raises:
            StorageServiceError: For storage-related errors
        """
        try:
            await self.create_event(event)
            return True
        except DuplicateEventError:
            if allow_overwrite:
                # Update the existing event
                item = event.to_dynamodb_item()
                self.table.put_item(Item=item)
                logger.info(
                    "Event overwritten",
                    extra={
                        "connection_id": event.connection_id,
                        "event_id": event.event_id,
                    }
                )
                return True
            else:
                logger.warning(
                    "Duplicate event, not saving",
                    extra={
                        "connection_id": event.connection_id,
                        "event_id": event.event_id,
                    }
                )
                return False
