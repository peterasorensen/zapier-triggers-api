"""
SQS Queue Service for event ingestion.

This module provides a service for sending events to AWS SQS FIFO queue
with proper idempotency, ordering, and error handling capabilities.
"""

import json
from typing import Any, Optional
from datetime import datetime

import boto3
from botocore.exceptions import ClientError, BotoCoreError
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext

from src.models.event import Event


logger = Logger(service="queue_service")
tracer = Tracer(service="queue_service")


class QueueServiceError(Exception):
    """Base exception for Queue Service errors."""
    pass


class QueueSendError(QueueServiceError):
    """Exception raised when sending a message to SQS fails."""
    pass


class QueueBatchError(QueueServiceError):
    """Exception raised when batch sending messages to SQS fails."""
    pass


class QueueService:
    """
    Service for managing event ingestion to AWS SQS FIFO queue.

    This service handles sending events to SQS with FIFO guarantees,
    idempotency support, and proper error handling. It follows SQS FIFO
    best practices including:
    - Message deduplication using idempotency keys
    - Message grouping by connection_id for ordered processing
    - Batch sending for efficiency
    - Comprehensive error handling and logging
    """

    def __init__(self, queue_url: str, region_name: str = "us-east-1"):
        """
        Initialize the Queue Service with SQS client.

        Args:
            queue_url: The URL of the SQS FIFO queue
            region_name: AWS region name (default: us-east-1)

        Raises:
            ValueError: If queue_url is empty or not a FIFO queue URL
        """
        if not queue_url:
            raise ValueError("Queue URL cannot be empty")

        if not queue_url.endswith(".fifo"):
            logger.warning(
                "Queue URL does not end with .fifo - ensure you're using a FIFO queue",
                extra={"queue_url": queue_url}
            )

        self.queue_url = queue_url
        self.region_name = region_name

        # Initialize boto3 SQS client
        self.sqs_client = boto3.client("sqs", region_name=region_name)

        logger.info(
            "QueueService initialized",
            extra={
                "queue_url": queue_url,
                "region": region_name
            }
        )

    @tracer.capture_method
    async def send_event(
        self,
        event: Event,
        idempotency_key: str,
        delay_seconds: int = 0
    ) -> dict[str, Any]:
        """
        Send a single event to the SQS FIFO queue.

        This method sends an event to SQS with proper FIFO attributes:
        - MessageGroupId: Set to connection_id for ordering
        - MessageDeduplicationId: Set to idempotency_key for deduplication
        - MessageBody: JSON serialized event data

        Args:
            event: The Event object to send
            idempotency_key: Unique key for idempotency (prevents duplicate processing)
            delay_seconds: Delay in seconds before the message becomes available (0-900)

        Returns:
            dict containing:
                - message_id: SQS message ID
                - sequence_number: FIFO sequence number
                - md5_of_message_body: MD5 hash of message body
                - timestamp: ISO timestamp when message was sent

        Raises:
            QueueSendError: If sending the message fails
            ValueError: If delay_seconds is out of range
        """
        if not 0 <= delay_seconds <= 900:
            raise ValueError("delay_seconds must be between 0 and 900")

        try:
            # Prepare message body - serialize event to JSON
            message_body = json.dumps({
                "connection_id": event.connection_id,
                "event_id": event.event_id,
                "idempotency_key": event.idempotency_key,
                "status": event.status.value,
                "payload": event.payload,
                "payload_hash": event.payload_hash,
                "created_at": event.created_at.isoformat(),
                "updated_at": event.updated_at.isoformat(),
                "retry_count": event.retry_count,
                "max_retries": event.max_retries,
                "error_message": event.error_message,
            })

            logger.info(
                "Sending event to SQS",
                extra={
                    "event_id": event.event_id,
                    "connection_id": event.connection_id,
                    "idempotency_key": idempotency_key,
                    "queue_url": self.queue_url
                }
            )

            # Send message to SQS FIFO queue
            response = self.sqs_client.send_message(
                QueueUrl=self.queue_url,
                MessageBody=message_body,
                MessageGroupId=event.connection_id,  # Groups messages by connection
                MessageDeduplicationId=idempotency_key,  # Ensures idempotency
                DelaySeconds=delay_seconds,
                MessageAttributes={
                    "connection_id": {
                        "StringValue": event.connection_id,
                        "DataType": "String"
                    },
                    "event_id": {
                        "StringValue": event.event_id,
                        "DataType": "String"
                    },
                    "idempotency_key": {
                        "StringValue": idempotency_key,
                        "DataType": "String"
                    },
                    "timestamp": {
                        "StringValue": datetime.utcnow().isoformat(),
                        "DataType": "String"
                    }
                }
            )

            result = {
                "message_id": response["MessageId"],
                "sequence_number": response.get("SequenceNumber"),
                "md5_of_message_body": response["MD5OfMessageBody"],
                "timestamp": datetime.utcnow().isoformat()
            }

            logger.info(
                "Successfully sent event to SQS",
                extra={
                    "event_id": event.event_id,
                    "message_id": result["message_id"],
                    "sequence_number": result["sequence_number"]
                }
            )

            return result

        except ClientError as e:
            error_code = e.response.get("Error", {}).get("Code", "Unknown")
            error_message = e.response.get("Error", {}).get("Message", str(e))

            logger.error(
                "Failed to send event to SQS - ClientError",
                extra={
                    "event_id": event.event_id,
                    "error_code": error_code,
                    "error_message": error_message,
                    "queue_url": self.queue_url
                },
                exc_info=True
            )

            raise QueueSendError(
                f"Failed to send event to SQS: {error_code} - {error_message}"
            ) from e

        except BotoCoreError as e:
            logger.error(
                "Failed to send event to SQS - BotoCoreError",
                extra={
                    "event_id": event.event_id,
                    "error": str(e),
                    "queue_url": self.queue_url
                },
                exc_info=True
            )

            raise QueueSendError(
                f"Failed to send event to SQS: {str(e)}"
            ) from e

        except Exception as e:
            logger.error(
                "Unexpected error sending event to SQS",
                extra={
                    "event_id": event.event_id,
                    "error": str(e),
                    "error_type": type(e).__name__,
                    "queue_url": self.queue_url
                },
                exc_info=True
            )

            raise QueueSendError(
                f"Unexpected error sending event to SQS: {str(e)}"
            ) from e

    @tracer.capture_method
    async def send_batch(
        self,
        events: list[Event],
        max_batch_size: int = 10
    ) -> dict[str, Any]:
        """
        Send multiple events to SQS in batches.

        This method efficiently sends multiple events using SQS batch operations.
        It automatically splits large lists into smaller batches (max 10 per batch
        as per SQS FIFO limits) and handles partial failures.

        Args:
            events: List of Event objects to send
            max_batch_size: Maximum number of messages per batch (1-10, default: 10)

        Returns:
            dict containing:
                - successful: List of successfully sent message IDs
                - failed: List of failed message details with error info
                - total: Total number of events processed
                - success_count: Number of successfully sent events
                - failure_count: Number of failed events

        Raises:
            QueueBatchError: If batch sending fails or has too many failures
            ValueError: If events list is empty or max_batch_size is invalid
        """
        if not events:
            raise ValueError("Events list cannot be empty")

        if not 1 <= max_batch_size <= 10:
            raise ValueError("max_batch_size must be between 1 and 10")

        logger.info(
            "Starting batch send to SQS",
            extra={
                "total_events": len(events),
                "max_batch_size": max_batch_size,
                "queue_url": self.queue_url
            }
        )

        successful = []
        failed = []

        # Process events in batches
        for i in range(0, len(events), max_batch_size):
            batch = events[i:i + max_batch_size]

            try:
                batch_result = await self._send_single_batch(batch)
                successful.extend(batch_result["successful"])
                failed.extend(batch_result["failed"])

            except Exception as e:
                logger.error(
                    "Failed to send batch",
                    extra={
                        "batch_start": i,
                        "batch_size": len(batch),
                        "error": str(e)
                    },
                    exc_info=True
                )

                # Mark all events in this batch as failed
                for event in batch:
                    failed.append({
                        "event_id": event.event_id,
                        "connection_id": event.connection_id,
                        "error": str(e),
                        "error_type": type(e).__name__
                    })

        result = {
            "successful": successful,
            "failed": failed,
            "total": len(events),
            "success_count": len(successful),
            "failure_count": len(failed)
        }

        logger.info(
            "Batch send completed",
            extra={
                "total": result["total"],
                "success_count": result["success_count"],
                "failure_count": result["failure_count"]
            }
        )

        # Raise exception if too many failures (>50%)
        if result["failure_count"] > len(events) / 2:
            raise QueueBatchError(
                f"Batch send failed: {result['failure_count']}/{result['total']} messages failed"
            )

        return result

    async def _send_single_batch(self, events: list[Event]) -> dict[str, Any]:
        """
        Send a single batch of events (internal helper method).

        Args:
            events: List of Event objects (max 10)

        Returns:
            dict with successful and failed message lists
        """
        if len(events) > 10:
            raise ValueError("Batch size cannot exceed 10 events")

        entries = []
        for idx, event in enumerate(events):
            message_body = json.dumps({
                "connection_id": event.connection_id,
                "event_id": event.event_id,
                "idempotency_key": event.idempotency_key,
                "status": event.status.value,
                "payload": event.payload,
                "payload_hash": event.payload_hash,
                "created_at": event.created_at.isoformat(),
                "updated_at": event.updated_at.isoformat(),
                "retry_count": event.retry_count,
                "max_retries": event.max_retries,
                "error_message": event.error_message,
            })

            entries.append({
                "Id": str(idx),  # Batch entry ID (must be unique within batch)
                "MessageBody": message_body,
                "MessageGroupId": event.connection_id,
                "MessageDeduplicationId": event.idempotency_key,
                "MessageAttributes": {
                    "connection_id": {
                        "StringValue": event.connection_id,
                        "DataType": "String"
                    },
                    "event_id": {
                        "StringValue": event.event_id,
                        "DataType": "String"
                    },
                    "idempotency_key": {
                        "StringValue": event.idempotency_key,
                        "DataType": "String"
                    },
                    "timestamp": {
                        "StringValue": datetime.utcnow().isoformat(),
                        "DataType": "String"
                    }
                }
            })

        try:
            response = self.sqs_client.send_message_batch(
                QueueUrl=self.queue_url,
                Entries=entries
            )

            successful = []
            failed = []

            # Process successful messages
            for success in response.get("Successful", []):
                idx = int(success["Id"])
                event = events[idx]
                successful.append({
                    "event_id": event.event_id,
                    "connection_id": event.connection_id,
                    "message_id": success["MessageId"],
                    "sequence_number": success.get("SequenceNumber"),
                    "md5_of_message_body": success["MD5OfMessageBody"]
                })

            # Process failed messages
            for failure in response.get("Failed", []):
                idx = int(failure["Id"])
                event = events[idx]
                failed.append({
                    "event_id": event.event_id,
                    "connection_id": event.connection_id,
                    "error_code": failure["Code"],
                    "error_message": failure["Message"],
                    "sender_fault": failure.get("SenderFault", False)
                })

                logger.warning(
                    "Event failed in batch",
                    extra={
                        "event_id": event.event_id,
                        "error_code": failure["Code"],
                        "error_message": failure["Message"]
                    }
                )

            return {
                "successful": successful,
                "failed": failed
            }

        except ClientError as e:
            error_code = e.response.get("Error", {}).get("Code", "Unknown")
            error_message = e.response.get("Error", {}).get("Message", str(e))

            logger.error(
                "Failed to send batch to SQS - ClientError",
                extra={
                    "batch_size": len(events),
                    "error_code": error_code,
                    "error_message": error_message
                },
                exc_info=True
            )

            raise QueueBatchError(
                f"Failed to send batch to SQS: {error_code} - {error_message}"
            ) from e

        except Exception as e:
            logger.error(
                "Unexpected error sending batch to SQS",
                extra={
                    "batch_size": len(events),
                    "error": str(e),
                    "error_type": type(e).__name__
                },
                exc_info=True
            )

            raise QueueBatchError(
                f"Unexpected error sending batch to SQS: {str(e)}"
            ) from e

    @tracer.capture_method
    async def get_queue_attributes(self) -> dict[str, Any]:
        """
        Get current queue attributes for monitoring and debugging.

        Returns:
            dict containing queue attributes like:
                - ApproximateNumberOfMessages
                - ApproximateNumberOfMessagesNotVisible
                - ApproximateNumberOfMessagesDelayed
                - CreatedTimestamp
                - LastModifiedTimestamp
                - FifoQueue
                - ContentBasedDeduplication

        Raises:
            QueueServiceError: If fetching attributes fails
        """
        try:
            response = self.sqs_client.get_queue_attributes(
                QueueUrl=self.queue_url,
                AttributeNames=["All"]
            )

            attributes = response.get("Attributes", {})

            logger.info(
                "Retrieved queue attributes",
                extra={
                    "queue_url": self.queue_url,
                    "message_count": attributes.get("ApproximateNumberOfMessages"),
                    "in_flight": attributes.get("ApproximateNumberOfMessagesNotVisible")
                }
            )

            return attributes

        except ClientError as e:
            error_code = e.response.get("Error", {}).get("Code", "Unknown")
            error_message = e.response.get("Error", {}).get("Message", str(e))

            logger.error(
                "Failed to get queue attributes",
                extra={
                    "error_code": error_code,
                    "error_message": error_message
                },
                exc_info=True
            )

            raise QueueServiceError(
                f"Failed to get queue attributes: {error_code} - {error_message}"
            ) from e

    def close(self) -> None:
        """
        Close the SQS client connection.

        This method should be called when the service is no longer needed
        to properly clean up resources.
        """
        if hasattr(self.sqs_client, "close"):
            self.sqs_client.close()
            logger.info("QueueService closed")
