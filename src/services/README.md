# Services Module

This module contains the core business logic services for the Zapier Triggers API.

## Overview

### StorageService
Manages event persistence in DynamoDB with support for:
- Idempotent writes using conditional expressions
- Event retrieval and querying
- Status updates with retry tracking
- List operations with filtering

**Key Features:**
- Prevents duplicate events through conditional writes
- Tracks event lifecycle (pending -> delivered -> dead)
- Maintains retry counts and error messages
- Supports querying events by connection and status

### EventProcessor
Processes events from SQS queue with comprehensive error handling:
- Parses and validates SQS messages
- Persists events to DynamoDB
- Fans out to EventBridge for downstream processing
- Handles retries and DLQ routing
- Tracks metrics and structured logging

**Processing Flow:**
1. Parse SQS message body and extract event data
2. Validate event structure and required fields
3. Persist to DynamoDB with PENDING status
4. Fan-out to EventBridge (placeholder/simulation)
5. Update status to DELIVERED on success
6. Handle failures with retry logic or DLQ routing

## Usage Examples

### Basic Event Processing

```python
from services import StorageService, EventProcessor

# Initialize services
storage = StorageService(table_name="events")
processor = EventProcessor(storage)

# Process a single SQS message
sqs_message = {
    "messageId": "msg-123",
    "body": json.dumps({
        "connection_id": "conn-456",
        "event_id": "evt-789",
        "idempotency_key": "conn-456:evt-789",
        "payload": {"data": "example"}
    }),
    "attributes": {
        "ApproximateReceiveCount": "1"
    }
}

await processor.process_event(sqs_message)
```

### Batch Processing

```python
# Process multiple messages with partial batch response
messages = [msg1, msg2, msg3]
result = await processor.process_batch(messages)

print(f"Successful: {len(result['successful'])}")
print(f"Failed: {len(result['failed'])}")
```

### Direct Storage Operations

```python
from models import Event, EventStatus

# Create and save an event
event = Event(
    connection_id="conn-123",
    event_id="evt-456",
    idempotency_key="unique-key",
    payload={"action": "user.created", "user_id": "789"}
)

await storage.save_event(event)

# Retrieve an event
retrieved = await storage.get_event("conn-123", "evt-456")

# Update event status
await storage.update_event_status(
    connection_id="conn-123",
    event_id="evt-456",
    status=EventStatus.DELIVERED
)

# List events for a connection
events = await storage.list_events_by_connection(
    connection_id="conn-123",
    status=EventStatus.PENDING
)
```

## Error Handling

### Validation Errors
Non-retryable errors that immediately mark events as dead:
- Missing required fields
- Invalid JSON format
- Invalid data types

### Processing Errors
Retryable errors that respect max retry count:
- DynamoDB throttling
- EventBridge failures
- Temporary service issues

### Retry Logic
- Events are retried up to MAX_RETRIES (default: 5)
- Retry count is tracked in DynamoDB
- After max retries, events move to DEAD status
- SQS DLQ receives failed messages for investigation

## Environment Variables

```bash
# Storage Service
EVENTS_TABLE_NAME=events              # DynamoDB table name

# Event Processor
EVENT_BUS_NAME=zapier-triggers        # EventBridge event bus
DLQ_URL=https://sqs...                # SQS Dead Letter Queue URL
MAX_RETRIES=5                         # Maximum retry attempts
```

## Metrics and Logging

### Metrics (CloudWatch)
- `EventPersisted`: Successfully saved to DynamoDB
- `EventProcessedSuccessfully`: Complete processing success
- `EventValidationFailed`: Validation errors
- `EventProcessingFailed`: Processing errors
- `EventMovedToDLQ`: Moved to dead letter queue
- `EventBridgeFanout`: Published to EventBridge
- `BatchProcessed`: Batch processing completed

### Structured Logging
All logs include contextual information:
- `connection_id`: Connection identifier
- `event_id`: Event identifier
- `message_id`: SQS message ID
- `receive_count`: Delivery attempt count
- `error`: Error details when applicable

## Testing

### Unit Tests
```python
import pytest
from services import EventProcessor, StorageService
from models import Event, EventStatus

@pytest.mark.asyncio
async def test_process_event_success():
    storage = StorageService("test-table")
    processor = EventProcessor(storage)

    message = {
        "messageId": "test-123",
        "body": json.dumps({
            "connection_id": "test-conn",
            "event_id": "test-evt",
            "payload": {"test": "data"}
        })
    }

    await processor.process_event(message)

    # Verify event was saved
    event = await storage.get_event("test-conn", "test-evt")
    assert event.status == EventStatus.DELIVERED
```

### Integration Tests with LocalStack
```python
import boto3
from moto import mock_dynamodb, mock_sqs

@mock_dynamodb
@mock_sqs
@pytest.mark.asyncio
async def test_end_to_end_processing():
    # Setup mock DynamoDB and SQS
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    table = dynamodb.create_table(...)

    # Test complete flow
    storage = StorageService(table_name=table.name)
    processor = EventProcessor(storage)

    # Process message and verify results
    await processor.process_event(sqs_message)
```

## Architecture Integration

### SQS Integration
- Consumes from FIFO queue with message group ID
- Uses message deduplication ID for idempotency
- Supports partial batch responses
- Automatic DLQ routing on max retries

### DynamoDB Schema
```
Primary Key:
  - PK: connection_id (Partition Key)
  - SK: event_id (Sort Key)

Attributes:
  - idempotency_key (String)
  - status (String: pending|delivered|dead)
  - payload (Map)
  - payload_hash (String)
  - created_at (String, ISO format)
  - updated_at (String, ISO format)
  - retry_count (Number)
  - max_retries (Number)
  - error_message (String, optional)
```

### EventBridge Schema
```json
{
  "Source": "zapier.triggers.api",
  "DetailType": "TriggerEvent",
  "Detail": {
    "connection_id": "string",
    "event_id": "string",
    "idempotency_key": "string",
    "payload": {},
    "payload_hash": "string",
    "created_at": "ISO8601",
    "status": "pending|delivered|dead"
  }
}
```

## Performance Considerations

### Throughput
- Batch processing for higher throughput
- Parallel processing within batches
- DynamoDB auto-scaling for variable load

### Latency
- Async operations throughout
- Minimal blocking calls
- Fast-fail validation

### Cost Optimization
- Batch writes when possible
- DynamoDB on-demand pricing for variable workload
- EventBridge pay-per-event model

## Security

### IAM Permissions Required
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "dynamodb:PutItem",
        "dynamodb:GetItem",
        "dynamodb:UpdateItem",
        "dynamodb:Query"
      ],
      "Resource": "arn:aws:dynamodb:*:*:table/events"
    },
    {
      "Effect": "Allow",
      "Action": [
        "events:PutEvents"
      ],
      "Resource": "arn:aws:events:*:*:event-bus/zapier-triggers"
    },
    {
      "Effect": "Allow",
      "Action": [
        "sqs:SendMessage"
      ],
      "Resource": "arn:aws:sqs:*:*:triggers-dlq"
    }
  ]
}
```

## Troubleshooting

### High DLQ Depth
- Check CloudWatch logs for error patterns
- Review events in DLQ for common issues
- Verify downstream service availability

### Processing Delays
- Monitor SQS queue depth and age
- Check Lambda concurrency limits
- Review DynamoDB throttling metrics

### Duplicate Events
- Verify idempotency key generation
- Check for replay attacks
- Review SQS deduplication settings
