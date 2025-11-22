# Zapier Triggers API - Python Client

Official Python client library for the Zapier Triggers API. Send events to Zapier and trigger workflows with a simple, production-ready client.

## Installation

Install using pip:

```bash
pip install zapier-triggers
```

Or install from source:

```bash
git clone https://github.com/zapier/zapier-triggers-api.git
cd zapier-triggers-api/client/python
pip install -e .
```

## Quick Start

```python
from zapier_triggers import ZapierTriggersClient

# Initialize the client
client = ZapierTriggersClient(
    api_key="your-api-key-here",
    base_url="https://api.zapier.com/v1/triggers"
)

# Send an event
event_id = client.send_event(
    connection_id="conn_abc123",
    event_type="user.created",
    data={
        "user_id": "12345",
        "email": "user@example.com",
        "name": "John Doe"
    }
)

print(f"Event sent successfully: {event_id}")
```

## Features

- **Simple API**: Easy-to-use methods for common operations
- **Automatic Retries**: Built-in exponential backoff for failed requests
- **HMAC Signatures**: Optional HMAC-SHA256 request signing
- **Type Safety**: Full Pydantic model support with type hints
- **Iterator Support**: Efficient pagination for large result sets
- **Error Handling**: Comprehensive exception classes
- **Production Ready**: Robust error handling and retry logic

## Usage Examples

### Sending Events

Send a single event to trigger a Zap:

```python
from zapier_triggers import ZapierTriggersClient

client = ZapierTriggersClient(api_key="your-api-key")

# Send event with idempotency key
event_id = client.send_event(
    connection_id="conn_shopify_store_123",
    event_type="order.created",
    data={
        "order_id": "ORD-12345",
        "customer_email": "customer@example.com",
        "total": 99.99,
        "items": [
            {"sku": "WIDGET-1", "quantity": 2, "price": 49.99}
        ]
    },
    idempotency_key="order-12345-created"  # Prevents duplicates
)

print(f"Event ID: {event_id}")
```

### Retrieving Inbox Events

Get pending events for a connection:

```python
# Get all pending events (automatic pagination)
for event in client.get_inbox("conn_abc123", status="pending"):
    print(f"Event ID: {event.event_id}")
    print(f"Data: {event.event_data}")
    print(f"Created: {event.created_at}")
    print("---")

# Get delivered events with custom limit
for event in client.get_inbox("conn_abc123", status="delivered", limit=50):
    print(f"Delivered event: {event.event_id}")
```

### Acknowledging Events

Mark events as delivered after processing:

```python
# Acknowledge a single event
success = client.acknowledge_event(
    event_id="evt_xyz789",
    connection_id="conn_abc123"
)

if success:
    print("Event acknowledged successfully")

# Acknowledge multiple events at once
event_ids = ["evt_123", "evt_456", "evt_789"]
result = client.acknowledge_events(event_ids)

print(f"Acknowledged: {result.acknowledged}")
print(f"Failed: {len(result.failed)}")
if result.failed:
    print(f"Failed IDs: {result.failed}")
```

### Getting Event Details

Retrieve detailed information about a specific event:

```python
event = client.get_event_details("evt_xyz789")

print(f"Event ID: {event.event_id}")
print(f"Connection: {event.connection_id}")
print(f"Status: {event.status}")
print(f"Data: {event.event_data}")
print(f"Created: {event.created_at}")
print(f"Updated: {event.updated_at}")
```

### Using HMAC Signatures

For enhanced security, enable HMAC signature verification:

```python
client = ZapierTriggersClient(
    api_key="your-api-key",
    hmac_secret="your-hmac-secret"  # Enable HMAC signatures
)

# All requests will now include X-Signature header
event_id = client.send_event(
    connection_id="conn_abc123",
    event_type="user.updated",
    data={"user_id": "12345", "status": "active"}
)
```

### Context Manager Support

Use the client as a context manager for automatic cleanup:

```python
with ZapierTriggersClient(api_key="your-api-key") as client:
    event_id = client.send_event(
        connection_id="conn_abc123",
        event_type="test.event",
        data={"message": "Hello Zapier!"}
    )
    print(f"Event sent: {event_id}")
# Client connection automatically closed
```

### Error Handling

Handle specific error types gracefully:

```python
from zapier_triggers import (
    ZapierTriggersClient,
    AuthenticationError,
    ValidationError,
    RateLimitError,
    NotFoundError,
    ServerError,
    NetworkError
)

client = ZapierTriggersClient(api_key="your-api-key")

try:
    event_id = client.send_event(
        connection_id="conn_abc123",
        event_type="user.created",
        data={"user_id": "12345"}
    )
except AuthenticationError as e:
    print(f"Authentication failed: {e.message}")
    print(f"Status code: {e.status_code}")
except ValidationError as e:
    print(f"Validation error: {e.message}")
    print(f"Details: {e.response_data}")
except RateLimitError as e:
    print(f"Rate limit exceeded. Retry after {e.retry_after} seconds")
    time.sleep(e.retry_after)
    # Retry the request
except NotFoundError as e:
    print(f"Resource not found: {e.message}")
except ServerError as e:
    print(f"Server error: {e.message}")
    # Implement retry logic
except NetworkError as e:
    print(f"Network error: {e.message}")
    # Check connection and retry
```

### Batch Processing

Process events in batches for efficiency:

```python
import time

def process_inbox_events(connection_id: str, batch_size: int = 20):
    """Process inbox events in batches."""
    batch = []

    for event in client.get_inbox(connection_id, limit=batch_size):
        # Process the event
        process_event(event)
        batch.append(event.event_id)

        # Acknowledge in batches
        if len(batch) >= batch_size:
            result = client.acknowledge_events(batch)
            print(f"Acknowledged {result.acknowledged} events")
            batch = []

    # Acknowledge remaining events
    if batch:
        result = client.acknowledge_events(batch)
        print(f"Acknowledged {result.acknowledged} events")

def process_event(event):
    """Process a single event."""
    print(f"Processing event {event.event_id}: {event.event_data}")
    # Your processing logic here

# Run batch processing
process_inbox_events("conn_abc123", batch_size=50)
```

### Custom Configuration

Configure client behavior:

```python
client = ZapierTriggersClient(
    api_key="your-api-key",
    base_url="https://api.example.com",
    hmac_secret="your-hmac-secret",
    timeout=60,  # Request timeout in seconds
    max_retries=5  # Maximum retry attempts
)
```

## Configuration

### Required Parameters

- `api_key`: Your Zapier Triggers API key (required)

### Optional Parameters

- `base_url`: API base URL (default: `https://api.zapier.com/v1/triggers`)
- `hmac_secret`: HMAC secret for request signing (optional but recommended)
- `timeout`: Request timeout in seconds (default: 30)
- `max_retries`: Maximum retry attempts (default: 3)

## API Reference

### ZapierTriggersClient

Main client class for interacting with the API.

#### Methods

##### `send_event(connection_id, event_type, data, idempotency_key=None)`

Send an event to trigger a Zap.

**Parameters:**
- `connection_id` (str): Unique identifier for the connection
- `event_type` (str): Type of event being sent
- `data` (dict): Event data payload
- `idempotency_key` (str, optional): Key for idempotent requests

**Returns:** `str` - Event ID

**Raises:** `AuthenticationError`, `ValidationError`, `RateLimitError`, `ServerError`, `NetworkError`

##### `get_inbox(connection_id, status="pending", limit=20, cursor=None)`

Get inbox events with automatic pagination.

**Parameters:**
- `connection_id` (str): Connection ID to filter events
- `status` (str, optional): Filter by status (pending, delivered, dead, all)
- `limit` (int, optional): Number of events per page (max 100)
- `cursor` (str, optional): Pagination cursor

**Returns:** `Iterator[InboxEvent]` - Iterator of inbox events

**Raises:** `AuthenticationError`, `ValidationError`, `ServerError`, `NetworkError`

##### `acknowledge_event(event_id, connection_id)`

Acknowledge a single event as delivered.

**Parameters:**
- `event_id` (str): Event ID to acknowledge
- `connection_id` (str): Connection ID for the event

**Returns:** `bool` - True if acknowledged successfully

**Raises:** `NotFoundError`, `AuthenticationError`, `ServerError`, `NetworkError`

##### `acknowledge_events(event_ids)`

Acknowledge multiple events as delivered.

**Parameters:**
- `event_ids` (List[str]): List of event IDs to acknowledge (max 100)

**Returns:** `AcknowledgeResponse` - Acknowledgment results

**Raises:** `ValidationError`, `AuthenticationError`, `ServerError`, `NetworkError`

##### `get_event_details(event_id)`

Get detailed information about a specific event.

**Parameters:**
- `event_id` (str): Event ID to retrieve

**Returns:** `EventDetails` - Full event information

**Raises:** `NotFoundError`, `AuthenticationError`, `ServerError`, `NetworkError`

## Exception Classes

- `ZapierTriggersError`: Base exception class
- `AuthenticationError`: Authentication failed (401)
- `ValidationError`: Request validation failed (400, 422)
- `RateLimitError`: Rate limit exceeded (429)
- `NotFoundError`: Resource not found (404)
- `ServerError`: Server error (5xx)
- `NetworkError`: Network/connection error
- `IdempotencyError`: Idempotency key conflict

## Models

### InboxEvent

Represents an event in the inbox.

**Attributes:**
- `event_id` (str): Unique event identifier
- `connection_id` (str): Connection identifier
- `status` (str): Event status
- `event_data` (dict): Event payload data
- `created_at` (str): Creation timestamp
- `updated_at` (str): Last update timestamp

### EventDetails

Detailed event information.

**Attributes:**
- `event_id` (str): Unique event identifier
- `connection_id` (str): Connection identifier
- `status` (str): Event status
- `event_data` (dict): Event payload data
- `created_at` (str): Creation timestamp
- `updated_at` (str): Last update timestamp
- `idempotency_key` (str, optional): Idempotency key
- `payload_hash` (str, optional): Payload hash

### AcknowledgeResponse

Response from acknowledging events.

**Attributes:**
- `status` (str): Status of the acknowledgment
- `acknowledged` (int): Number of events acknowledged
- `failed` (List[str]): List of failed event IDs
- `timestamp` (str): Response timestamp

## Development

### Running Tests

```bash
# Install development dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Run with coverage
pytest --cov=zapier_triggers --cov-report=html
```

### Code Formatting

```bash
# Format code
black zapier_triggers/

# Lint code
ruff check zapier_triggers/

# Type check
mypy zapier_triggers/
```

## Requirements

- Python 3.8 or higher
- requests >= 2.31.0
- pydantic >= 2.0.0
- urllib3 >= 2.0.0

## License

MIT License - see LICENSE file for details

## Support

- Documentation: https://zapier.com/docs/triggers-api
- Issues: https://github.com/zapier/zapier-triggers-api/issues
- Email: support@zapier.com

## Contributing

Contributions are welcome! Please read our contributing guidelines before submitting pull requests.

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## Changelog

### Version 1.0.0

- Initial release
- Send events with automatic retry
- Retrieve inbox events with pagination
- Acknowledge events (single and batch)
- HMAC signature support
- Comprehensive error handling
- Full type hints and Pydantic models
