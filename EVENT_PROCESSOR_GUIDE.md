# Event Processor Service - Implementation Guide

## Overview

The Event Processor Service is the core component responsible for consuming events from SQS and processing them through the Zapier Triggers API pipeline. This guide provides a comprehensive overview of the implementation.

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      SQS FIFO Queue                             │
│  MessageGroupId: connection_id                                  │
│  MessageDeduplicationId: idempotency_key                        │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         │ Lambda Event Source Mapping
                         │ (Batch processing enabled)
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                   Lambda: SQS Consumer                          │
│  Handler: src/lambda_handlers/sqs_consumer.py                   │
│  - Receives batch of messages                                   │
│  - Uses AWS Lambda Powertools batch processor                   │
│  - Returns partial batch failures to SQS                        │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         │ For each message
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│              EventProcessor.process_event()                     │
│  Module: src/services/event_processor.py                        │
│                                                                 │
│  STEP 1: Parse & Validate                                       │
│  ├─ Extract message body                                        │
│  ├─ Parse JSON payload                                          │
│  ├─ Validate required fields                                    │
│  └─ Generate idempotency key if missing                         │
│                                                                 │
│  STEP 2: Persist to DynamoDB                                    │
│  ├─ Create Event object with PENDING status                     │
│  ├─ Conditional write (prevents duplicates)                     │
│  ├─ Compute payload hash (SHA-256)                              │
│  └─ Store retry count from SQS receive count                    │
│                                                                 │
│  STEP 3: Fan-out to EventBridge                                 │
│  ├─ Prepare EventBridge entry                                   │
│  ├─ Publish to event bus (simulated for now)                    │
│  └─ Log event details                                           │
│                                                                 │
│  STEP 4: Update Status                                          │
│  ├─ Update event status to DELIVERED                            │
│  └─ Record completion timestamp                                 │
│                                                                 │
│  ERROR HANDLING:                                                │
│  ├─ ValidationError → Mark as DEAD, move to DLQ                 │
│  ├─ ProcessingError → Retry if under max retries                │
│  └─ Max retries exceeded → Mark as DEAD, move to DLQ            │
└────────────────────────┬────────────────────────────────────────┘
                         │
         ┌───────────────┴───────────────┐
         │                               │
         ▼                               ▼
┌──────────────────┐          ┌──────────────────────┐
│   DynamoDB       │          │   EventBridge        │
│   events table   │          │   (Simulated)        │
│                  │          │                      │
│  PK: conn_id     │          │  Source:             │
│  SK: event_id    │          │    zapier.triggers   │
│                  │          │  DetailType:         │
│  Attributes:     │          │    TriggerEvent      │
│  - status        │          │                      │
│  - payload       │          │  Downstream:         │
│  - retry_count   │          │  - Zap runners       │
│  - timestamps    │          │  - Webhooks          │
└──────────────────┘          │  - Fan-out handlers  │
                              └──────────────────────┘
```

## File Structure

```
src/
├── models/
│   ├── __init__.py
│   └── event.py                    # Event data model
│
├── services/
│   ├── __init__.py
│   ├── storage_service.py          # DynamoDB operations
│   ├── event_processor.py          # SQS message processing
│   └── README.md                   # Service documentation
│
└── lambda_handlers/
    └── sqs_consumer.py             # Lambda entry point

tests/
└── test_event_processor.py         # Comprehensive test suite
```

## Key Components

### 1. Event Model (`src/models/event.py`)

The `Event` class represents a trigger event with full lifecycle support:

```python
class Event(BaseModel):
    connection_id: str              # Partition key
    event_id: str                   # Sort key
    idempotency_key: str           # Deduplication
    status: EventStatus            # pending|delivered|dead
    payload: dict                  # Actual event data
    payload_hash: str              # SHA-256 integrity check
    created_at: datetime           # Creation timestamp
    updated_at: datetime           # Last modification
    retry_count: int               # Number of attempts
    max_retries: int               # Threshold for DLQ
    error_message: Optional[str]   # Last error if any
```

**Key Methods:**
- `to_dynamodb_item()` - Converts to DynamoDB format
- `from_dynamodb_item()` - Creates from DynamoDB record
- `compute_payload_hash()` - Generates SHA-256 hash

### 2. Storage Service (`src/services/storage_service.py`)

Handles all DynamoDB interactions with idempotency guarantees:

**Key Methods:**

```python
async def save_event(event: Event, allow_overwrite: bool = False) -> bool
    # Conditional write to prevent duplicates
    # Returns False if event already exists

async def get_event(connection_id: str, event_id: str) -> Optional[Event]
    # Retrieve single event by composite key

async def update_event_status(
    connection_id: str,
    event_id: str,
    status: EventStatus,
    error_message: Optional[str] = None,
    increment_retry: bool = False
) -> bool
    # Update status with optional retry increment

async def list_events_by_connection(
    connection_id: str,
    status: Optional[EventStatus] = None
) -> list[Event]
    # Query all events for a connection, optionally filtered
```

### 3. Event Processor (`src/services/event_processor.py`)

Core processing logic with comprehensive error handling:

**Main Methods:**

```python
async def process_event(message: dict) -> None
    # Complete processing pipeline for single message
    # Raises EventValidationError or EventProcessingError

async def process_batch(messages: list[dict]) -> dict
    # Batch processing with partial failure support
    # Returns {'successful': [...], 'failed': [...]}
```

**Internal Methods:**
- `_parse_sqs_message()` - Extract and validate message structure
- `_validate_event_data()` - Business logic validation
- `_persist_event()` - Save to DynamoDB with idempotency
- `_fanout_to_eventbridge()` - Publish to event bus
- `_handle_failed_event()` - Retry logic and DLQ routing

### 4. Lambda Handler (`src/lambda_handlers/sqs_consumer.py`)

Lambda entry point using AWS Powertools:

```python
@logger.inject_lambda_context(log_event=True)
@tracer.capture_lambda_handler
@metrics.log_metrics(capture_cold_start_metric=True)
@batch_processor(record_handler=record_handler, processor=processor)
def lambda_handler(event: dict, context: LambdaContext) -> dict:
    # Automatic batch processing with partial failure support
    return processor.response()
```

## Processing Flow Details

### Success Path

1. **Message Arrival**: SQS delivers message to Lambda
2. **Parsing**: Extract connection_id, event_id, payload from message body
3. **Validation**: Verify required fields and data types
4. **Persistence**: Conditional write to DynamoDB (status: PENDING)
5. **Fan-out**: Publish to EventBridge for downstream processing
6. **Completion**: Update status to DELIVERED
7. **Acknowledgment**: Lambda deletes message from SQS

### Validation Error Path

1. Message fails validation (missing fields, invalid format)
2. Event marked as DEAD in DynamoDB (if event object exists)
3. Error logged with ValidationError metric
4. Exception raised → SQS moves to DLQ
5. No retry attempted (non-retryable error)

### Processing Error Path (Retriable)

1. Processing fails (DynamoDB throttling, EventBridge timeout)
2. Check receive count against max_retries
3. If under limit:
   - Update retry_count in DynamoDB
   - Keep status as PENDING
   - Exception raised → SQS redelivers message
4. If limit exceeded:
   - Update status to DEAD
   - Record error message
   - Exception raised → SQS moves to DLQ

### Duplicate Event Path

1. Message received with existing idempotency_key
2. Conditional write fails in DynamoDB
3. Existing event retrieved and returned
4. Processing skipped (already handled)
5. Message acknowledged successfully
6. No duplicate processing occurs

## Error Handling & Retries

### Retry Configuration

```python
MAX_RETRIES = 5  # Environment variable
```

### Error Types

| Error Type | Retryable | DLQ After | Status |
|------------|-----------|-----------|--------|
| EventValidationError | No | Immediate | DEAD |
| EventProcessingError | Yes | MAX_RETRIES | DEAD |
| DynamoDB ConditionalCheckFailed | No | N/A | Duplicate |
| DynamoDB Throttling | Yes | MAX_RETRIES | PENDING |
| EventBridge Failure | Yes | MAX_RETRIES | PENDING |

### SQS Configuration

```yaml
VisibilityTimeout: 300          # 5 minutes
MessageRetentionPeriod: 1209600 # 14 days
MaxReceiveCount: 5              # DLQ threshold
FifoQueue: true                 # Ordering guarantee
ContentBasedDeduplication: false # Use explicit dedup ID
```

## Observability

### Structured Logging

All log entries include:
- `service`: "event_processor"
- `connection_id`: Connection identifier
- `event_id`: Event identifier
- `message_id`: SQS message ID
- `receive_count`: Delivery attempt number
- `error`: Error details when applicable

### CloudWatch Metrics

**Success Metrics:**
- `EventPersisted` - Saved to DynamoDB
- `EventProcessedSuccessfully` - Complete success
- `EventBridgeFanout` - Published to EventBridge
- `BatchSuccessful` - Successful batch count

**Error Metrics:**
- `EventValidationFailed` - Validation errors
- `EventProcessingFailed` - Processing errors
- `EventPersistenceFailed` - DynamoDB failures
- `EventBridgeFanoutFailed` - EventBridge failures
- `EventMovedToDLQ` - Max retries exceeded
- `BatchFailed` - Failed batch count

**Operational Metrics:**
- `BatchProcessed` - Total batches
- `EventRetried` - Retry attempts

### X-Ray Tracing

All service methods decorated with `@tracer.capture_method` for distributed tracing.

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
      "Action": ["events:PutEvents"],
      "Resource": "arn:aws:events:*:*:event-bus/zapier-triggers"
    },
    {
      "Effect": "Allow",
      "Action": [
        "sqs:ReceiveMessage",
        "sqs:DeleteMessage",
        "sqs:GetQueueAttributes"
      ],
      "Resource": "arn:aws:sqs:*:*:triggers-queue.fifo"
    },
    {
      "Effect": "Allow",
      "Action": ["sqs:SendMessage"],
      "Resource": "arn:aws:sqs:*:*:triggers-dlq"
    }
  ]
}
```

### Data Protection

- Payload hashing (SHA-256) for integrity verification
- Encrypted at rest (DynamoDB encryption)
- Encrypted in transit (TLS for all AWS services)
- No sensitive data logged

## Configuration

### Environment Variables

```bash
# Required
EVENTS_TABLE_NAME=events                    # DynamoDB table
EVENT_BUS_NAME=zapier-triggers             # EventBridge bus

# Optional
MAX_RETRIES=5                              # Retry threshold
DLQ_URL=https://sqs.us-east-1.amazonaws... # DLQ for manual inspection
POWERTOOLS_SERVICE_NAME=event_processor    # Service name for logs
POWERTOOLS_METRICS_NAMESPACE=ZapierTriggersAPI
LOG_LEVEL=INFO                             # Logging level
```

## Testing

### Running Tests

```bash
# Install dev dependencies
pip install -r requirements-dev.txt

# Run all tests
pytest tests/test_event_processor.py -v

# Run with coverage
pytest tests/test_event_processor.py --cov=src/services --cov-report=html

# Run specific test class
pytest tests/test_event_processor.py::TestEventProcessorFullFlow -v
```

### Test Coverage

The test suite includes:
- Message parsing validation
- Event data validation
- Persistence with idempotency
- EventBridge fan-out
- Complete end-to-end flow
- Batch processing
- Retry logic
- DLQ routing
- Metrics recording

## Deployment

### Lambda Configuration

```yaml
Runtime: python3.11
Handler: src.lambda_handlers.sqs_consumer.lambda_handler
Timeout: 300                    # 5 minutes
MemorySize: 512                 # MB
ReservedConcurrentExecutions: 10 # Throttle protection

Environment:
  EVENTS_TABLE_NAME: events
  EVENT_BUS_NAME: zapier-triggers
  MAX_RETRIES: 5
  POWERTOOLS_SERVICE_NAME: event_processor
  POWERTOOLS_METRICS_NAMESPACE: ZapierTriggersAPI
  LOG_LEVEL: INFO

EventSourceMapping:
  Type: SQS
  BatchSize: 10
  MaximumBatchingWindowInSeconds: 5
  FunctionResponseTypes:
    - ReportBatchItemFailures    # Enable partial batch responses
```

### Monitoring Alarms

```yaml
Alarms:
  - DLQDepthHigh:
      Metric: ApproximateNumberOfMessagesVisible
      Threshold: 10
      Period: 300

  - ProcessingErrorRate:
      Metric: EventProcessingFailed
      Threshold: 5%
      Period: 300

  - OldestMessageAge:
      Metric: ApproximateAgeOfOldestMessage
      Threshold: 3600  # 1 hour
      Period: 300
```

## Performance Considerations

### Throughput

- Batch size: 10 messages (configurable)
- Parallel processing within batch
- Partial batch failures for resilience
- Auto-scaling based on queue depth

### Latency

- P50: ~100ms per event
- P99: ~500ms per event
- Async operations throughout
- Minimal blocking calls

### Cost Optimization

- On-demand DynamoDB billing
- EventBridge pay-per-event
- Lambda duration optimization
- SQS long polling

## Troubleshooting

### High DLQ Depth

1. Check CloudWatch Logs for error patterns
2. Query DynamoDB for events with status=DEAD
3. Review EventValidationFailed metrics
4. Inspect DLQ messages for common issues

### Processing Delays

1. Monitor SQS ApproximateAgeOfOldestMessage
2. Check Lambda throttling metrics
3. Review DynamoDB throttling
4. Increase Lambda concurrency if needed

### Duplicate Events

1. Verify idempotency_key generation
2. Check for client-side retries
3. Review SQS deduplication settings
4. Query DynamoDB for duplicate entries

## Next Steps

1. **Enable EventBridge Integration**: Uncomment EventBridge publish code
2. **Add Dead Letter Processing**: Lambda to review and replay DLQ messages
3. **Implement Circuit Breaker**: Prevent cascade failures
4. **Add Rate Limiting**: Per-connection throttling
5. **Enhance Observability**: Custom CloudWatch dashboards
6. **Performance Tuning**: Optimize batch sizes and timeouts

## Support

For issues or questions:
- Review CloudWatch Logs: `/aws/lambda/sqs-consumer`
- Check X-Ray traces for distributed debugging
- Monitor CloudWatch metrics dashboard
- Inspect DLQ messages for patterns
