"""Event processor service for consuming and processing SQS messages."""

import json
import os
from typing import Any, Optional
from datetime import datetime
import uuid
import boto3
from botocore.exceptions import ClientError
from aws_lambda_powertools import Logger, Metrics, Tracer
from aws_lambda_powertools.metrics import MetricUnit

from ..models.event import Event, EventStatus
from .storage_service import StorageService

logger = Logger(service="event_processor")
tracer = Tracer(service="event_processor")
metrics = Metrics(namespace="ZapierTriggersAPI", service="event_processor")


class EventProcessingError(Exception):
    """Custom exception for event processing errors."""
    pass


class EventValidationError(Exception):
    """Custom exception for event validation errors."""
    pass


class EventProcessor:
    """
    Service for processing events from SQS queue.

    Responsibilities:
    - Parse and validate SQS messages
    - Persist events to DynamoDB
    - Fan-out events to EventBridge
    - Handle retries and DLQ routing
    - Track metrics and logs
    """

    def __init__(self, storage_service: StorageService):
        """
        Initialize the event processor.

        Args:
            storage_service: StorageService instance for DynamoDB operations
        """
        self.storage_service = storage_service
        self.eventbridge_client = boto3.client("events")
        self.sqs_client = boto3.client("sqs")
        self.event_bus_name = os.environ.get("EVENT_BUS_NAME", "zapier-triggers")
        self.dlq_url = os.environ.get("DLQ_URL")
        self.max_retries = int(os.environ.get("MAX_RETRIES", "5"))

        logger.info(
            "EventProcessor initialized",
            extra={
                "event_bus_name": self.event_bus_name,
                "max_retries": self.max_retries,
                "dlq_configured": bool(self.dlq_url),
            },
        )

    @tracer.capture_method
    def _parse_sqs_message(self, message: dict[str, Any]) -> dict[str, Any]:
        """
        Parse and extract event data from SQS message.

        Args:
            message: SQS message dictionary

        Returns:
            Parsed event data

        Raises:
            EventValidationError: If message format is invalid
        """
        try:
            # Extract message body
            body = message.get("body")
            if not body:
                raise EventValidationError("Message body is empty")

            # Parse JSON body
            event_data = json.loads(body) if isinstance(body, str) else body

            # Extract required fields
            required_fields = ["connection_id", "event_id", "payload"]
            missing_fields = [field for field in required_fields if field not in event_data]

            if missing_fields:
                raise EventValidationError(
                    f"Missing required fields: {', '.join(missing_fields)}"
                )

            # Extract SQS message attributes
            message_attributes = message.get("messageAttributes", {})
            receive_count = int(message.get("attributes", {}).get("ApproximateReceiveCount", "0"))

            # Add metadata
            event_data["sqs_message_id"] = message.get("messageId")
            event_data["receive_count"] = receive_count

            logger.info(
                "SQS message parsed successfully",
                extra={
                    "message_id": message.get("messageId"),
                    "connection_id": event_data.get("connection_id"),
                    "event_id": event_data.get("event_id"),
                    "receive_count": receive_count,
                },
            )

            return event_data

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON body: {str(e)}")
            raise EventValidationError(f"Invalid JSON in message body: {str(e)}")
        except Exception as e:
            logger.error(f"Failed to parse SQS message: {str(e)}")
            raise EventValidationError(f"Message parsing error: {str(e)}")

    @tracer.capture_method
    def _validate_event_data(self, event_data: dict[str, Any]) -> None:
        """
        Validate event data structure and contents.

        Args:
            event_data: Event data dictionary

        Raises:
            EventValidationError: If validation fails
        """
        try:
            # Validate connection_id
            if not isinstance(event_data.get("connection_id"), str) or not event_data["connection_id"]:
                raise EventValidationError("Invalid connection_id")

            # Validate event_id
            if not isinstance(event_data.get("event_id"), str) or not event_data["event_id"]:
                raise EventValidationError("Invalid event_id")

            # Validate payload
            if not isinstance(event_data.get("payload"), dict):
                raise EventValidationError("Payload must be a dictionary")

            # Validate or generate idempotency key
            if "idempotency_key" not in event_data or not event_data["idempotency_key"]:
                event_data["idempotency_key"] = f"{event_data['connection_id']}:{event_data['event_id']}"

            logger.debug(
                "Event data validated",
                extra={
                    "connection_id": event_data["connection_id"],
                    "event_id": event_data["event_id"],
                },
            )

        except EventValidationError:
            raise
        except Exception as e:
            raise EventValidationError(f"Validation error: {str(e)}")

    @tracer.capture_method
    async def _persist_event(self, event_data: dict[str, Any]) -> Event:
        """
        Persist event to DynamoDB with pending status.

        Args:
            event_data: Event data dictionary

        Returns:
            Created Event instance

        Raises:
            EventProcessingError: If persistence fails
        """
        try:
            # Create Event instance
            event = Event(
                connection_id=event_data["connection_id"],
                event_id=event_data["event_id"],
                idempotency_key=event_data["idempotency_key"],
                status=EventStatus.PENDING,
                payload=event_data["payload"],
                retry_count=event_data.get("receive_count", 0),
                max_retries=self.max_retries,
            )

            # Save to DynamoDB
            saved = await self.storage_service.save_event(event, allow_overwrite=False)

            if not saved:
                # Event already exists (duplicate/idempotent request)
                logger.warning(
                    "Duplicate event detected, skipping processing",
                    extra={
                        "connection_id": event.connection_id,
                        "event_id": event.event_id,
                    },
                )
                # Retrieve existing event
                existing_event = await self.storage_service.get_event(
                    event.connection_id, event.event_id
                )
                if existing_event:
                    return existing_event
                return event

            metrics.add_metric(name="EventPersisted", unit=MetricUnit.Count, value=1)

            logger.info(
                "Event persisted to DynamoDB",
                extra={
                    "connection_id": event.connection_id,
                    "event_id": event.event_id,
                    "status": event.status.value,
                },
            )

            return event

        except Exception as e:
            logger.error(
                f"Failed to persist event: {str(e)}",
                extra={
                    "connection_id": event_data.get("connection_id"),
                    "event_id": event_data.get("event_id"),
                    "error": str(e),
                },
            )
            metrics.add_metric(name="EventPersistenceFailed", unit=MetricUnit.Count, value=1)
            raise EventProcessingError(f"Failed to persist event: {str(e)}")

    @tracer.capture_method
    async def _fanout_to_eventbridge(self, event: Event) -> bool:
        """
        Fan-out event to EventBridge for downstream processing.

        Args:
            event: Event instance to publish

        Returns:
            True if successful, False otherwise

        Raises:
            EventProcessingError: If EventBridge publish fails
        """
        try:
            # Prepare EventBridge entry
            entry = {
                "Time": datetime.utcnow(),
                "Source": "zapier.triggers.api",
                "DetailType": "TriggerEvent",
                "Detail": json.dumps({
                    "connection_id": event.connection_id,
                    "event_id": event.event_id,
                    "idempotency_key": event.idempotency_key,
                    "payload": event.payload,
                    "payload_hash": event.payload_hash,
                    "created_at": event.created_at.isoformat(),
                    "status": event.status.value,
                }),
                "EventBusName": self.event_bus_name,
            }

            # For now, we'll log the event bridge action
            # In production, uncomment the actual EventBridge call
            logger.info(
                "Simulating EventBridge fan-out (placeholder)",
                extra={
                    "connection_id": event.connection_id,
                    "event_id": event.event_id,
                    "event_bus": self.event_bus_name,
                },
            )

            # Uncomment for actual EventBridge integration:
            # response = self.eventbridge_client.put_events(Entries=[entry])
            #
            # if response.get("FailedEntryCount", 0) > 0:
            #     failed_entries = response.get("Entries", [])
            #     logger.error(
            #         "EventBridge publish failed",
            #         extra={
            #             "connection_id": event.connection_id,
            #             "event_id": event.event_id,
            #             "failed_entries": failed_entries,
            #         },
            #     )
            #     raise EventProcessingError("EventBridge publish failed")

            metrics.add_metric(name="EventBridgeFanout", unit=MetricUnit.Count, value=1)

            logger.info(
                "Event published to EventBridge (simulated)",
                extra={
                    "connection_id": event.connection_id,
                    "event_id": event.event_id,
                },
            )

            return True

        except Exception as e:
            logger.error(
                f"Failed to fan-out to EventBridge: {str(e)}",
                extra={
                    "connection_id": event.connection_id,
                    "event_id": event.event_id,
                    "error": str(e),
                },
            )
            metrics.add_metric(name="EventBridgeFanoutFailed", unit=MetricUnit.Count, value=1)
            raise EventProcessingError(f"EventBridge fan-out failed: {str(e)}")

    @tracer.capture_method
    async def _handle_failed_event(
        self, event: Event, error_message: str, receive_count: int
    ) -> None:
        """
        Handle failed event processing based on retry count.

        Args:
            event: Failed Event instance
            error_message: Error description
            receive_count: Number of times message has been received
        """
        try:
            # Check if max retries exceeded
            if receive_count >= self.max_retries:
                logger.error(
                    "Max retries exceeded, marking event as dead",
                    extra={
                        "connection_id": event.connection_id,
                        "event_id": event.event_id,
                        "receive_count": receive_count,
                        "max_retries": self.max_retries,
                    },
                )

                # Update status to DEAD
                await self.storage_service.update_event_status(
                    connection_id=event.connection_id,
                    event_id=event.event_id,
                    status=EventStatus.DEAD,
                    error_message=error_message,
                    increment_retry=False,
                )

                metrics.add_metric(name="EventMovedToDLQ", unit=MetricUnit.Count, value=1)
            else:
                # Increment retry count
                logger.warning(
                    "Event processing failed, will retry",
                    extra={
                        "connection_id": event.connection_id,
                        "event_id": event.event_id,
                        "receive_count": receive_count,
                        "max_retries": self.max_retries,
                    },
                )

                await self.storage_service.update_event_status(
                    connection_id=event.connection_id,
                    event_id=event.event_id,
                    status=EventStatus.PENDING,
                    error_message=error_message,
                    increment_retry=True,
                )

                metrics.add_metric(name="EventRetried", unit=MetricUnit.Count, value=1)

        except Exception as e:
            logger.error(
                f"Failed to handle failed event: {str(e)}",
                extra={
                    "connection_id": event.connection_id,
                    "event_id": event.event_id,
                    "error": str(e),
                },
            )

    @tracer.capture_method
    async def process_event(self, message: dict[str, Any]) -> None:
        """
        Main processing logic for a single SQS message.

        Flow:
        1. Parse and validate SQS message
        2. Validate event data
        3. Persist to DynamoDB with PENDING status
        4. Fan-out to EventBridge
        5. Handle errors and retries

        Args:
            message: SQS message dictionary

        Raises:
            EventValidationError: If message/event validation fails
            EventProcessingError: If processing fails
        """
        event = None
        receive_count = 0

        try:
            # Parse SQS message
            event_data = self._parse_sqs_message(message)
            receive_count = event_data.get("receive_count", 0)

            # Validate event data
            self._validate_event_data(event_data)

            # Persist event to DynamoDB
            event = await self._persist_event(event_data)

            # Fan-out to EventBridge
            await self._fanout_to_eventbridge(event)

            # Update status to DELIVERED on success
            await self.storage_service.update_event_status(
                connection_id=event.connection_id,
                event_id=event.event_id,
                status=EventStatus.DELIVERED,
            )

            metrics.add_metric(name="EventProcessedSuccessfully", unit=MetricUnit.Count, value=1)

            logger.info(
                "Event processed successfully",
                extra={
                    "connection_id": event.connection_id,
                    "event_id": event.event_id,
                    "message_id": message.get("messageId"),
                },
            )

        except EventValidationError as e:
            # Validation errors are not retryable
            error_msg = f"Validation error: {str(e)}"
            logger.error(
                error_msg,
                extra={
                    "message_id": message.get("messageId"),
                    "error": str(e),
                },
            )
            metrics.add_metric(name="EventValidationFailed", unit=MetricUnit.Count, value=1)

            # If we have an event object, mark it as dead
            if event:
                await self.storage_service.update_event_status(
                    connection_id=event.connection_id,
                    event_id=event.event_id,
                    status=EventStatus.DEAD,
                    error_message=error_msg,
                )

            # Re-raise to signal SQS to move to DLQ
            raise

        except EventProcessingError as e:
            # Processing errors may be retryable
            error_msg = f"Processing error: {str(e)}"
            logger.error(
                error_msg,
                extra={
                    "message_id": message.get("messageId"),
                    "error": str(e),
                },
            )
            metrics.add_metric(name="EventProcessingFailed", unit=MetricUnit.Count, value=1)

            if event:
                await self._handle_failed_event(event, error_msg, receive_count)

            # Re-raise to signal SQS to retry or move to DLQ
            raise

        except Exception as e:
            # Unexpected errors
            error_msg = f"Unexpected error: {str(e)}"
            logger.error(
                error_msg,
                extra={
                    "message_id": message.get("messageId"),
                    "error": str(e),
                },
                exc_info=True,
            )
            metrics.add_metric(name="EventProcessingUnexpectedError", unit=MetricUnit.Count, value=1)

            if event:
                await self._handle_failed_event(event, error_msg, receive_count)

            # Re-raise to signal SQS to retry or move to DLQ
            raise

    @tracer.capture_method
    async def process_batch(self, messages: list[dict[str, Any]]) -> dict[str, list[str]]:
        """
        Process a batch of SQS messages with partial batch response support.

        Args:
            messages: List of SQS message dictionaries

        Returns:
            Dictionary with 'successful' and 'failed' message IDs for partial batch response
        """
        successful_message_ids = []
        failed_message_ids = []

        logger.info(f"Processing batch of {len(messages)} messages")

        for message in messages:
            message_id = message.get("messageId")

            try:
                await self.process_event(message)
                successful_message_ids.append(message_id)

            except (EventValidationError, EventProcessingError) as e:
                logger.error(
                    f"Failed to process message {message_id}: {str(e)}",
                    extra={"message_id": message_id, "error": str(e)},
                )
                failed_message_ids.append(message_id)

            except Exception as e:
                logger.error(
                    f"Unexpected error processing message {message_id}: {str(e)}",
                    extra={"message_id": message_id, "error": str(e)},
                    exc_info=True,
                )
                failed_message_ids.append(message_id)

        # Log batch processing summary
        logger.info(
            "Batch processing completed",
            extra={
                "total": len(messages),
                "successful": len(successful_message_ids),
                "failed": len(failed_message_ids),
            },
        )

        metrics.add_metric(name="BatchProcessed", unit=MetricUnit.Count, value=1)
        metrics.add_metric(name="BatchSuccessful", unit=MetricUnit.Count, value=len(successful_message_ids))
        metrics.add_metric(name="BatchFailed", unit=MetricUnit.Count, value=len(failed_message_ids))

        return {
            "successful": successful_message_ids,
            "failed": failed_message_ids,
        }
