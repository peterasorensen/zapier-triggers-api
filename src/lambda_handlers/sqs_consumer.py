"""Lambda handler for consuming events from SQS queue."""

import asyncio
from typing import Any
from aws_lambda_powertools import Logger, Metrics, Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext
from aws_lambda_powertools.utilities.batch import (
    BatchProcessor,
    EventType,
    batch_processor,
)

from ..services.storage_service import StorageService
from ..services.event_processor import EventProcessor

logger = Logger(service="sqs_consumer")
tracer = Tracer(service="sqs_consumer")
metrics = Metrics(namespace="ZapierTriggersAPI", service="sqs_consumer")

# Initialize services
storage_service = StorageService()
event_processor = EventProcessor(storage_service)

# Initialize batch processor for SQS
processor = BatchProcessor(event_type=EventType.SQS)


def record_handler(record: dict) -> None:
    """
    Process a single SQS record.

    Args:
        record: SQS record dictionary

    Raises:
        Exception: If processing fails
    """
    # Run async processing in event loop
    asyncio.run(event_processor.process_event(record))


@logger.inject_lambda_context(log_event=True)
@tracer.capture_lambda_handler
@metrics.log_metrics(capture_cold_start_metric=True)
@batch_processor(record_handler=record_handler, processor=processor)
def lambda_handler(event: dict[str, Any], context: LambdaContext) -> dict[str, Any]:
    """
    Lambda handler for processing SQS events.

    This handler uses AWS Lambda Powertools batch processing to:
    - Process messages individually
    - Return partial batch failures to SQS
    - Automatically handle retries and DLQ routing

    Args:
        event: Lambda event containing SQS records
        context: Lambda context

    Returns:
        Batch processing response with failed message IDs
    """
    logger.info(
        "SQS Lambda handler invoked",
        extra={
            "record_count": len(event.get("Records", [])),
            "request_id": context.request_id,
        },
    )

    # The @batch_processor decorator handles the batch processing
    # and returns the appropriate response format
    return processor.response()


async def manual_batch_handler(event: dict[str, Any], context: LambdaContext) -> dict[str, Any]:
    """
    Alternative manual batch processing handler (not using Powertools decorator).

    Use this if you need more control over batch processing logic.

    Args:
        event: Lambda event containing SQS records
        context: Lambda context

    Returns:
        Dictionary with batch item failures for SQS partial batch response
    """
    records = event.get("Records", [])

    logger.info(
        "Manual batch handler invoked",
        extra={
            "record_count": len(records),
            "request_id": context.request_id,
        },
    )

    # Process batch
    result = await event_processor.process_batch(records)

    # Build SQS partial batch failure response
    batch_item_failures = [
        {"itemIdentifier": msg_id} for msg_id in result["failed"]
    ]

    logger.info(
        "Batch processing completed",
        extra={
            "successful": len(result["successful"]),
            "failed": len(result["failed"]),
        },
    )

    # Return partial batch failure response
    # SQS will retry only the failed messages
    return {"batchItemFailures": batch_item_failures}
