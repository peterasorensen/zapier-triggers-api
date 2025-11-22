# Zapier Triggers API - Official Client Libraries

Official client libraries for the Zapier Triggers API in Python and JavaScript/TypeScript.

## Available Clients

### Python Client
[![PyPI version](https://badge.fury.io/py/zapier-triggers.svg)](https://badge.fury.io/py/zapier-triggers)

Production-ready Python client with full type hints, automatic retries, and Pydantic models.

**Installation:**
```bash
pip install zapier-triggers
```

**Quick Start:**
```python
from zapier_triggers import ZapierTriggersClient

client = ZapierTriggersClient(api_key="your-api-key")
event_id = client.send_event(
    connection_id="conn_abc123",
    event_type="user.created",
    data={"user_id": "12345", "email": "user@example.com"}
)
```

[View Python Documentation →](./python/README.md)

### JavaScript/TypeScript Client
[![npm version](https://badge.fury.io/js/zapier-triggers.svg)](https://badge.fury.io/js/zapier-triggers)

Production-ready JavaScript/TypeScript client with full type definitions, automatic retries, and modern async/await API.

**Installation:**
```bash
npm install zapier-triggers
```

**Quick Start:**
```typescript
import { ZapierTriggersClient } from 'zapier-triggers';

const client = new ZapierTriggersClient({ apiKey: 'your-api-key' });
const eventId = await client.sendEvent(
  'conn_abc123',
  'user.created',
  { userId: '12345', email: 'user@example.com' }
);
```

[View JavaScript Documentation →](./javascript/README.md)

## Features

Both client libraries provide:

- **Send Events**: Trigger Zapier workflows with custom event data
- **Get Inbox**: Retrieve pending events for processing
- **Acknowledge Events**: Mark events as delivered (single or batch)
- **Event Details**: Get detailed information about specific events
- **HMAC Signatures**: Optional request signing for enhanced security
- **Automatic Retries**: Built-in exponential backoff for failed requests
- **Error Handling**: Comprehensive error classes for different scenarios
- **Type Safety**: Full type definitions (Pydantic for Python, TypeScript for JS)
- **Production Ready**: Robust error handling, retry logic, and timeout management

## API Overview

### Common Operations

#### Send an Event
```python
# Python
event_id = client.send_event(
    connection_id="conn_abc123",
    event_type="order.created",
    data={"order_id": "12345", "total": 99.99},
    idempotency_key="order-12345"  # Optional
)
```

```javascript
// JavaScript
const eventId = await client.sendEvent(
  'conn_abc123',
  'order.created',
  { orderId: '12345', total: 99.99 },
  'order-12345'  // Optional idempotency key
);
```

#### Retrieve Inbox Events
```python
# Python - Iterator-based pagination
for event in client.get_inbox("conn_abc123", status="pending", limit=20):
    print(f"Event: {event.event_id}")
    process_event(event)
```

```javascript
// JavaScript - Array-based with automatic pagination
const events = await client.getInbox('conn_abc123', {
  status: 'pending',
  limit: 20
});
events.forEach(event => {
  console.log(`Event: ${event.eventId}`);
  processEvent(event);
});
```

#### Acknowledge Events
```python
# Python - Single event
client.acknowledge_event("evt_xyz789", "conn_abc123")

# Python - Multiple events
result = client.acknowledge_events(["evt_123", "evt_456"])
print(f"Acknowledged: {result.acknowledged}, Failed: {len(result.failed)}")
```

```javascript
// JavaScript - Single event
await client.acknowledgeEvent('evt_xyz789', 'conn_abc123');

// JavaScript - Multiple events
const result = await client.acknowledgeEvents(['evt_123', 'evt_456']);
console.log(`Acknowledged: ${result.acknowledged}, Failed: ${result.failed.length}`);
```

## Configuration

### Required
- `api_key` / `apiKey`: Your Zapier Triggers API key

### Optional
- `base_url` / `baseUrl`: API base URL (default: `https://api.zapier.com/v1/triggers`)
- `hmac_secret` / `hmacSecret`: HMAC secret for request signing
- `timeout`: Request timeout (30s Python, 30000ms JavaScript)
- `max_retries` / `maxRetries`: Maximum retry attempts (default: 3)

## Error Handling

Both clients provide similar error classes:

- `AuthenticationError`: Invalid API key (401)
- `ValidationError`: Invalid request data (400, 422)
- `RateLimitError`: Rate limit exceeded (429)
- `NotFoundError`: Resource not found (404)
- `ServerError`: Server errors (5xx)
- `NetworkError`: Connection/timeout errors
- `IdempotencyError`: Idempotency key conflict

### Python Example
```python
from zapier_triggers import ZapierTriggersClient, RateLimitError

try:
    event_id = client.send_event(...)
except RateLimitError as e:
    time.sleep(e.retry_after)
    # Retry
```

### JavaScript Example
```typescript
import { ZapierTriggersClient, RateLimitError } from 'zapier-triggers';

try {
  const eventId = await client.sendEvent(...);
} catch (error) {
  if (error instanceof RateLimitError) {
    await new Promise(r => setTimeout(r, error.retryAfter * 1000));
    // Retry
  }
}
```

## Examples

Both libraries include comprehensive example files:

- **Python**: [client/python/examples/basic_usage.py](./python/examples/basic_usage.py)
- **JavaScript**: [client/javascript/examples/basic-usage.js](./javascript/examples/basic-usage.js)

Run the examples:

```bash
# Python
export ZAPIER_API_KEY="your-api-key"
python client/python/examples/basic_usage.py

# JavaScript
export ZAPIER_API_KEY="your-api-key"
node client/javascript/examples/basic-usage.js
```

## Development

### Python Development

```bash
cd client/python

# Install in development mode
pip install -e ".[dev]"

# Run tests
pytest

# Format code
black zapier_triggers/
ruff check zapier_triggers/
mypy zapier_triggers/
```

### JavaScript Development

```bash
cd client/javascript

# Install dependencies
npm install

# Build
npm run build

# Run tests
npm test

# Format code
npm run lint
npm run format
```

## Requirements

### Python Client
- Python 3.8 or higher
- requests >= 2.31.0
- pydantic >= 2.0.0
- urllib3 >= 2.0.0

### JavaScript Client
- Node.js 14.0.0 or higher
- TypeScript 5.0+ (for TypeScript projects)

## Support

- **Documentation**: https://zapier.com/docs/triggers-api
- **Issues**: https://github.com/zapier/zapier-triggers-api/issues
- **Email**: support@zapier.com

## License

MIT License - see LICENSE file for details

## Contributing

Contributions are welcome! Please see our contributing guidelines for details.

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## Changelog

### Version 1.0.0 (2025-11-12)

- Initial release of official client libraries
- Python client with Pydantic models
- TypeScript/JavaScript client with full type definitions
- Automatic retry logic with exponential backoff
- HMAC signature support
- Comprehensive error handling
- Production-ready with extensive examples
