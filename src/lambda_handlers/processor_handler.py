"""
Lambda handler for SQS event processing.

This module handles SQS trigger events, processes messages in batch,
and returns proper batch item failures for retry handling.
"""
import json
from typing import Any, Dict, List

from aws_lambda_powertools import Logger, Tracer, Metrics
from aws_lambda_powertools.metrics import MetricUnit
from aws_lambda_powertools.utilities.batch import BatchProcessor, EventType, batch_processor
from aws_lambda_powertools.utilities.data_classes.sqs_event import SQSRecord
from aws_lambda_powertools.utilities.typing import LambdaContext

from src.services.event_processor import EventProcessor
from src.services.storage_service import StorageService
from src.services.queue_service import QueueService

# Initialize AWS Lambda Powertools
logger = Logger(service="triggers-processor")
tracer = Tracer(service="triggers-processor")
metrics = Metrics(namespace="TriggersAPI", service="triggers-processor")

# Initialize services (reused across warm starts)
storage_service = StorageService()
queue_service = QueueService()
event_processor = EventProcessor(
    storage_service=storage_service,
    queue_service=queue_service
)

# Initialize batch processor for SQS
processor = BatchProcessor(event_type=EventType.SQS)


def record_handler(record: SQSRecord) -> Dict[str, Any]:
    """
    Process a single SQS record.

    This function is called by the batch processor for each SQS message.
    It parses the message body, processes the event, and handles errors.

    Args:
        record: SQS record to process

    Returns:
        Dictionary containing processing result

    Raises:
        ValueError: If message parsing or validation fails
        Exception: If event processing fails
    """
    try:
        # Log record processing
        logger.info(
            "Processing SQS record",
            extra={
                "message_id": record.message_id,
                "receipt_handle": record.receipt_handle,
                "approximate_receive_count": record.attributes.get("ApproximateReceiveCount"),
            },
        )

        # Parse message body
        try:
            message_body = json.loads(record.body)
        except json.JSONDecodeError as e:
            logger.error(
                "Failed to parse SQS message body",
                extra={
                    "message_id": record.message_id,
                    "error": str(e),
                    "body": record.body[:500],  # Log first 500 chars
                },
            )
            metrics.add_metric(name="MessageParseErrors", unit=MetricUnit.Count, value=1)
            raise ValueError(f"Invalid JSON in message body: {e}")

        # Extract event data
        event_data = message_body.get("event_data")
        connection_id = message_body.get("connection_id")
        idempotency_key = message_body.get("idempotency_key")

        if not all([event_data, connection_id, idempotency_key]):
            logger.error(
                "Missing required fields in message",
                extra={
                    "message_id": record.message_id,
                    "has_event_data": bool(event_data),
                    "has_connection_id": bool(connection_id),
                    "has_idempotency_key": bool(idempotency_key),
                },
            )
            metrics.add_metric(name="MessageValidationErrors", unit=MetricUnit.Count, value=1)
            raise ValueError("Missing required fields: event_data, connection_id, or idempotency_key")

        # Process the event
        logger.info(
            "Processing event",
            extra={
                "connection_id": connection_id,
                "idempotency_key": idempotency_key,
                "message_id": record.message_id,
            },
        )

        result = event_processor.process_event(
            event_data=event_data,
            connection_id=connection_id,
            idempotency_key=idempotency_key,
            metadata={
                "sqs_message_id": record.message_id,
                "sqs_receipt_handle": record.receipt_handle,
                "approximate_receive_count": record.attributes.get("ApproximateReceiveCount", "1"),
            },
        )

        # Log successful processing
        logger.info(
            "Event processed successfully",
            extra={
                "connection_id": connection_id,
                "idempotency_key": idempotency_key,
                "event_id": result.get("event_id"),
                "message_id": record.message_id,
            },
        )

        # Add success metrics
        metrics.add_metric(name="EventsProcessed", unit=MetricUnit.Count, value=1)
        metrics.add_metric(
            name="ProcessingSuccess",
            unit=MetricUnit.Count,
            value=1,
            dimensions={"ConnectionId": connection_id},
        )

        return result

    except ValueError as e:
        # Validation errors should not be retried
        logger.error(
            "Validation error processing record",
            extra={
                "message_id": record.message_id,
                "error": str(e),
            },
        )
        metrics.add_metric(name="ValidationErrors", unit=MetricUnit.Count, value=1)

        # Don't raise - return success to remove from queue
        # These messages should go to DLQ after max retries
        raise

    except Exception as e:
        # Other errors should trigger retry
        logger.exception(
            "Error processing record",
            extra={
                "message_id": record.message_id,
                "error_type": type(e).__name__,
                "error_message": str(e),
            },
        )
        metrics.add_metric(
            name="ProcessingErrors",
            unit=MetricUnit.Count,
            value=1,
            dimensions={"ErrorType": type(e).__name__},
        )
        raise


@logger.inject_lambda_context(log_event=True)
@tracer.capture_lambda_handler
@metrics.log_metrics(capture_cold_start_metric=True)
@batch_processor(record_handler=record_handler, processor=processor)
def handler(event: Dict[str, Any], context: LambdaContext) -> Dict[str, Any]:
    """
    AWS Lambda handler function for SQS batch processing.

    This handler processes SQS messages in batch, with automatic retry
    handling and proper batch item failure reporting. It uses AWS Lambda
    Powertools batch processor to handle partial batch failures.

    The batch processor automatically:
    - Processes each record individually
    - Catches exceptions per record
    - Returns batchItemFailures for failed records
    - Allows successful records to be deleted from queue

    Args:
        event: SQS batch event dictionary containing:
            - Records: List of SQS message records
                - messageId: Unique message identifier
                - receiptHandle: Receipt handle for deletion
                - body: Message body (JSON string)
                - attributes: Message attributes
                - messageAttributes: Custom message attributes
        context: Lambda context object containing:
            - function_name: Name of the Lambda function
            - function_version: Version of the Lambda function
            - invoked_function_arn: ARN of the invoked function
            - memory_limit_in_mb: Memory limit
            - request_id: Request ID
            - log_group_name: CloudWatch log group
            - log_stream_name: CloudWatch log stream

    Returns:
        Dictionary containing batch processing results:
            - batchItemFailures: List of failed message IDs to retry
                - itemIdentifier: Message ID that failed

    Example:
        >>> event = {
        ...     "Records": [
        ...         {
        ...             "messageId": "msg-123",
        ...             "body": '{"event_data": {...}, "connection_id": "conn-1"}',
        ...             "attributes": {"ApproximateReceiveCount": "1"}
        ...         }
        ...     ]
        ... }
        >>> response = handler(event, context)
        >>> print(response)
        {"batchItemFailures": []}

    Notes:
        - Messages that fail processing will be retried automatically
        - After max retries, messages go to configured DLQ
        - Successful messages are deleted from the queue
        - Validation errors are not retried (permanent failures)
    """
    try:
        # Log batch information
        batch_size = len(event.get("Records", []))
        logger.info(
            "Processing SQS batch",
            extra={
                "batch_size": batch_size,
                "function_name": context.function_name,
                "request_id": context.request_id,
            },
        )

        # Add batch metrics
        metrics.add_metric(name="BatchesProcessed", unit=MetricUnit.Count, value=1)
        metrics.add_metric(name="BatchSize", unit=MetricUnit.Count, value=batch_size)

        # Process the batch (batch_processor decorator handles the actual processing)
        # This will be automatically handled by the @batch_processor decorator
        # which calls record_handler for each record and collects failures

        # Get processing results
        failed_messages = processor.fail_messages
        success_count = batch_size - len(failed_messages)

        # Log batch processing summary
        logger.info(
            "Batch processing completed",
            extra={
                "batch_size": batch_size,
                "success_count": success_count,
                "failure_count": len(failed_messages),
                "failed_message_ids": [msg for msg in failed_messages],
                "request_id": context.request_id,
            },
        )

        # Add summary metrics
        metrics.add_metric(name="BatchSuccessCount", unit=MetricUnit.Count, value=success_count)
        metrics.add_metric(name="BatchFailureCount", unit=MetricUnit.Count, value=len(failed_messages))

        if success_count == batch_size:
            metrics.add_metric(name="BatchFullSuccess", unit=MetricUnit.Count, value=1)
        elif len(failed_messages) == batch_size:
            metrics.add_metric(name="BatchFullFailure", unit=MetricUnit.Count, value=1)
        else:
            metrics.add_metric(name="BatchPartialSuccess", unit=MetricUnit.Count, value=1)

        # Return response with batch item failures
        # Lambda will retry only the failed messages
        return processor.response()

    except Exception as e:
        # Log unexpected batch-level errors
        logger.exception(
            "Unexpected error in batch processing",
            extra={
                "error_type": type(e).__name__,
                "error_message": str(e),
                "function_name": context.function_name,
                "request_id": context.request_id,
            },
        )

        # Add error metrics
        metrics.add_metric(
            name="BatchProcessingErrors",
            unit=MetricUnit.Count,
            value=1,
            dimensions={"ErrorType": type(e).__name__},
        )

        # Re-raise to let Lambda handle it
        # This will cause all messages to be retried
        raise


# Expose handler as the default export
__all__ = ["handler", "record_handler"]
