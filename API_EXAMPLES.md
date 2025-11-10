# API Examples

Comprehensive examples for using the Zapier Triggers API, including authentication, event ingestion, error handling, and idempotency.

## Table of Contents

- [Authentication Examples](#authentication-examples)
- [Event Ingestion](#event-ingestion)
- [Event Retrieval](#event-retrieval)
- [Error Handling](#error-handling)
- [Idempotency](#idempotency)
- [Webhook Setup](#webhook-setup)
- [Code Samples](#code-samples)
- [Common Patterns](#common-patterns)

## Authentication Examples

### Python: HMAC Signature Generation

```python
import hmac
import hashlib
import json
import requests
from datetime import datetime

class TriggersAPIClient:
    """Client for Zapier Triggers API with authentication."""

    def __init__(self, api_key: str, hmac_secret: str, base_url: str):
        self.api_key = api_key
        self.hmac_secret = hmac_secret
        self.base_url = base_url

    def _generate_signature(self, body: str) -> str:
        """Generate HMAC-SHA256 signature for request body."""
        return hmac.new(
            self.hmac_secret.encode('utf-8'),
            body.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()

    def _get_headers(self, body: str, idempotency_key: str = None) -> dict:
        """Generate request headers with authentication."""
        headers = {
            'Authorization': f'Bearer {self.api_key}',
            'X-Signature': self._generate_signature(body),
            'Content-Type': 'application/json'
        }

        if idempotency_key:
            headers['Idempotency-Key'] = idempotency_key

        return headers

    def send_event(self, event_data: dict, idempotency_key: str = None) -> dict:
        """Send an event to the Triggers API."""
        body = json.dumps(event_data, separators=(',', ':'))
        headers = self._get_headers(body, idempotency_key)

        response = requests.post(
            f'{self.base_url}/events',
            headers=headers,
            data=body
        )
        response.raise_for_status()
        return response.json()

    def get_event(self, event_id: str) -> dict:
        """Retrieve event details by ID."""
        response = requests.get(
            f'{self.base_url}/events/{event_id}',
            headers={
                'Authorization': f'Bearer {self.api_key}',
                'Content-Type': 'application/json'
            }
        )
        response.raise_for_status()
        return response.json()

# Usage
client = TriggersAPIClient(
    api_key='your-api-key-here',
    hmac_secret='your-hmac-secret-here',
    base_url='https://api.zapier.com/v1/triggers'
)

event_data = {
    "connection_id": "conn_abc123",
    "event_type": "user.created",
    "data": {
        "user_id": "12345",
        "email": "john@example.com",
        "name": "John Doe"
    }
}

result = client.send_event(event_data)
print(f"Event ID: {result['event_id']}")
```

### JavaScript/Node.js: HMAC Signature Generation

```javascript
const crypto = require('crypto');
const axios = require('axios');

class TriggersAPIClient {
  constructor(apiKey, hmacSecret, baseUrl) {
    this.apiKey = apiKey;
    this.hmacSecret = hmacSecret;
    this.baseUrl = baseUrl;
  }

  generateSignature(body) {
    return crypto
      .createHmac('sha256', this.hmacSecret)
      .update(body)
      .digest('hex');
  }

  getHeaders(body, idempotencyKey = null) {
    const headers = {
      'Authorization': `Bearer ${this.apiKey}`,
      'X-Signature': this.generateSignature(body),
      'Content-Type': 'application/json'
    };

    if (idempotencyKey) {
      headers['Idempotency-Key'] = idempotencyKey;
    }

    return headers;
  }

  async sendEvent(eventData, idempotencyKey = null) {
    const body = JSON.stringify(eventData);
    const headers = this.getHeaders(body, idempotencyKey);

    try {
      const response = await axios.post(
        `${this.baseUrl}/events`,
        body,
        { headers }
      );
      return response.data;
    } catch (error) {
      console.error('Error sending event:', error.response?.data);
      throw error;
    }
  }

  async getEvent(eventId) {
    try {
      const response = await axios.get(
        `${this.baseUrl}/events/${eventId}`,
        {
          headers: {
            'Authorization': `Bearer ${this.apiKey}`,
            'Content-Type': 'application/json'
          }
        }
      );
      return response.data;
    } catch (error) {
      console.error('Error retrieving event:', error.response?.data);
      throw error;
    }
  }
}

// Usage
const client = new TriggersAPIClient(
  'your-api-key-here',
  'your-hmac-secret-here',
  'https://api.zapier.com/v1/triggers'
);

const eventData = {
  connection_id: 'conn_abc123',
  event_type: 'user.created',
  data: {
    user_id: '12345',
    email: 'john@example.com',
    name: 'John Doe'
  }
};

client.sendEvent(eventData)
  .then(result => {
    console.log('Event ID:', result.event_id);
  })
  .catch(error => {
    console.error('Failed to send event:', error);
  });
```

## Event Ingestion

### Basic Event Ingestion

```bash
curl -X POST https://api.zapier.com/v1/triggers/events \
  -H "Authorization: Bearer your-api-key-here" \
  -H "X-Signature: <hmac-signature>" \
  -H "Content-Type: application/json" \
  -d '{
    "connection_id": "conn_abc123",
    "event_type": "user.created",
    "data": {
      "user_id": "12345",
      "email": "john@example.com",
      "name": "John Doe",
      "created_at": "2025-11-10T12:00:00Z"
    }
  }'
```

**Response (202 Accepted):**
```json
{
  "event_id": "evt_1234567890abcdef",
  "status": "accepted",
  "message": "Event accepted and queued for processing",
  "timestamp": "2025-11-10T12:00:01.234Z"
}
```

### Event Ingestion with Idempotency

```bash
curl -X POST https://api.zapier.com/v1/triggers/events \
  -H "Authorization: Bearer your-api-key-here" \
  -H "X-Signature: <hmac-signature>" \
  -H "Idempotency-Key: user-created-12345-20251110" \
  -H "Content-Type: application/json" \
  -d '{
    "connection_id": "conn_abc123",
    "event_type": "user.created",
    "data": {
      "user_id": "12345",
      "email": "john@example.com"
    }
  }'
```

### Python: Batch Event Ingestion

```python
import time
from typing import List, Dict

def send_events_batch(
    client: TriggersAPIClient,
    events: List[Dict],
    batch_size: int = 10,
    delay_ms: int = 100
) -> List[Dict]:
    """Send multiple events with rate limiting."""
    results = []

    for i in range(0, len(events), batch_size):
        batch = events[i:i + batch_size]

        for event in batch:
            try:
                # Generate unique idempotency key
                idempotency_key = f"{event['event_type']}-{event['data'].get('id')}-{int(time.time())}"

                result = client.send_event(event, idempotency_key)
                results.append({
                    'success': True,
                    'event_id': result['event_id'],
                    'original_data': event
                })

            except Exception as e:
                results.append({
                    'success': False,
                    'error': str(e),
                    'original_data': event
                })

        # Rate limiting delay between batches
        if i + batch_size < len(events):
            time.sleep(delay_ms / 1000)

    return results

# Example usage
events = [
    {
        "connection_id": "conn_abc123",
        "event_type": "order.created",
        "data": {"order_id": f"ord_{i}", "total": 99.99}
    }
    for i in range(100)
]

results = send_events_batch(client, events)
successful = sum(1 for r in results if r['success'])
print(f"Successfully sent {successful}/{len(events)} events")
```

### JavaScript: Event with Custom Timestamp

```javascript
async function sendEventWithTimestamp(client, eventData) {
  const eventWithTimestamp = {
    ...eventData,
    timestamp: new Date().toISOString()
  };

  try {
    const result = await client.sendEvent(eventWithTimestamp);
    console.log('Event sent:', result);
    return result;
  } catch (error) {
    console.error('Failed to send event:', error);
    throw error;
  }
}

// Usage
const orderEvent = {
  connection_id: 'conn_abc123',
  event_type: 'order.completed',
  data: {
    order_id: 'ord_999',
    total: 149.99,
    currency: 'USD',
    items: [
      { sku: 'ITEM-001', quantity: 2, price: 74.99 }
    ],
    customer: {
      id: 'cust_123',
      email: 'customer@example.com'
    }
  }
};

sendEventWithTimestamp(client, orderEvent);
```

## Event Retrieval

### Get Event Status

```bash
curl -X GET https://api.zapier.com/v1/triggers/events/evt_1234567890abcdef \
  -H "Authorization: Bearer your-api-key-here" \
  -H "Content-Type: application/json"
```

**Response (200 OK):**
```json
{
  "event_id": "evt_1234567890abcdef",
  "connection_id": "conn_abc123",
  "event_type": "user.created",
  "status": "delivered",
  "data": {
    "user_id": "12345",
    "email": "john@example.com",
    "name": "John Doe"
  },
  "created_at": "2025-11-10T12:00:00.000Z",
  "updated_at": "2025-11-10T12:00:05.123Z",
  "payload_hash": "a1b2c3d4e5f6789012345678901234567890"
}
```

### Python: Poll Event Status

```python
import time

def wait_for_event_delivery(
    client: TriggersAPIClient,
    event_id: str,
    timeout_seconds: int = 60,
    poll_interval: int = 2
) -> dict:
    """Poll event status until delivered or timeout."""
    start_time = time.time()

    while time.time() - start_time < timeout_seconds:
        event = client.get_event(event_id)

        if event['status'] == 'delivered':
            print(f"Event {event_id} delivered successfully")
            return event
        elif event['status'] == 'dead':
            raise Exception(f"Event {event_id} delivery failed")

        time.sleep(poll_interval)

    raise TimeoutError(f"Event {event_id} delivery timeout after {timeout_seconds}s")

# Usage
result = client.send_event(event_data)
event_id = result['event_id']

try:
    delivered_event = wait_for_event_delivery(client, event_id)
    print(f"Event delivered at {delivered_event['updated_at']}")
except Exception as e:
    print(f"Event delivery failed: {e}")
```

## Error Handling

### Python: Comprehensive Error Handling

```python
import requests
from typing import Optional

class APIError(Exception):
    """Base exception for API errors."""
    def __init__(self, status_code: int, error: str, message: str, details: Optional[dict] = None):
        self.status_code = status_code
        self.error = error
        self.message = message
        self.details = details
        super().__init__(f"{status_code} {error}: {message}")

def send_event_with_error_handling(
    client: TriggersAPIClient,
    event_data: dict
) -> dict:
    """Send event with comprehensive error handling."""
    try:
        return client.send_event(event_data)

    except requests.exceptions.HTTPError as e:
        response = e.response

        try:
            error_data = response.json()
        except:
            error_data = {}

        status_code = response.status_code
        error_type = error_data.get('error', 'unknown_error')
        message = error_data.get('message', str(e))
        details = error_data.get('details')

        # Handle specific error types
        if status_code == 400:
            print(f"Bad Request: {message}")
            if details:
                print(f"Details: {details}")

        elif status_code == 401:
            print("Authentication failed. Check your API key.")

        elif status_code == 403:
            print("HMAC signature verification failed. Check your HMAC secret.")

        elif status_code == 422:
            print(f"Validation error: {message}")
            if details:
                print(f"Validation details: {details}")

        elif status_code == 429:
            print("Rate limit exceeded. Please slow down requests.")
            retry_after = response.headers.get('Retry-After')
            if retry_after:
                print(f"Retry after: {retry_after} seconds")

        elif status_code >= 500:
            print(f"Server error: {message}")
            print("Please retry the request.")

        raise APIError(status_code, error_type, message, details)

    except requests.exceptions.ConnectionError:
        print("Connection error. Check your network connection.")
        raise

    except requests.exceptions.Timeout:
        print("Request timeout. The server took too long to respond.")
        raise

    except Exception as e:
        print(f"Unexpected error: {e}")
        raise

# Usage
try:
    result = send_event_with_error_handling(client, event_data)
    print(f"Success! Event ID: {result['event_id']}")
except APIError as e:
    print(f"API Error: {e}")
except Exception as e:
    print(f"Failed: {e}")
```

### JavaScript: Error Handling with Retry

```javascript
async function sendEventWithRetry(
  client,
  eventData,
  maxRetries = 3,
  retryDelay = 1000
) {
  let lastError;

  for (let attempt = 0; attempt < maxRetries; attempt++) {
    try {
      const result = await client.sendEvent(eventData);
      return result;
    } catch (error) {
      lastError = error;
      const response = error.response;

      if (!response) {
        console.error('Network error:', error.message);
        await sleep(retryDelay * Math.pow(2, attempt)); // Exponential backoff
        continue;
      }

      const status = response.status;

      // Don't retry client errors (except 429)
      if (status >= 400 && status < 500 && status !== 429) {
        console.error('Client error:', response.data);
        throw error;
      }

      // Retry server errors and rate limits
      if (status >= 500 || status === 429) {
        const retryAfter = response.headers['retry-after'];
        const delay = retryAfter
          ? parseInt(retryAfter) * 1000
          : retryDelay * Math.pow(2, attempt);

        console.log(`Retrying in ${delay}ms (attempt ${attempt + 1}/${maxRetries})`);
        await sleep(delay);
        continue;
      }

      throw error;
    }
  }

  throw lastError;
}

function sleep(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

// Usage
try {
  const result = await sendEventWithRetry(client, eventData);
  console.log('Event sent:', result.event_id);
} catch (error) {
  console.error('Failed after retries:', error);
}
```

### Common Error Responses

#### 400 Bad Request
```json
{
  "error": "bad_request",
  "message": "Invalid request payload",
  "details": {
    "field": "connection_id",
    "issue": "Field is required"
  }
}
```

#### 401 Unauthorized
```json
{
  "error": "unauthorized",
  "message": "Invalid API key",
  "details": null
}
```

#### 403 Forbidden
```json
{
  "error": "forbidden",
  "message": "Invalid HMAC signature. Request body may have been tampered with.",
  "details": null
}
```

#### 422 Validation Error
```json
{
  "error": "validation_error",
  "message": "Request validation failed",
  "details": [
    {
      "loc": ["body", "data"],
      "msg": "field required",
      "type": "value_error.missing"
    }
  ]
}
```

#### 429 Rate Limit Exceeded
```json
{
  "error": "rate_limit_exceeded",
  "message": "Too many requests. Please slow down.",
  "details": {
    "limit": 1000,
    "window": "1m",
    "retry_after": 30
  }
}
```

## Idempotency

### Generate Idempotency Keys

```python
import hashlib
import json
from datetime import datetime

def generate_idempotency_key(event_type: str, unique_id: str, timestamp: datetime = None) -> str:
    """Generate a unique idempotency key."""
    if timestamp is None:
        timestamp = datetime.utcnow()

    # Format: {event_type}-{unique_id}-{date}
    date_str = timestamp.strftime('%Y%m%d')
    return f"{event_type}-{unique_id}-{date_str}"

def generate_content_based_key(event_data: dict) -> str:
    """Generate idempotency key based on event content."""
    # Sort keys for consistent hashing
    content = json.dumps(event_data, sort_keys=True)
    hash_digest = hashlib.sha256(content.encode()).hexdigest()[:16]
    return f"content-{hash_digest}"

# Usage examples
key1 = generate_idempotency_key("user.created", "user-123")
# Returns: "user.created-user-123-20251110"

key2 = generate_content_based_key({
    "user_id": "123",
    "email": "user@example.com"
})
# Returns: "content-a1b2c3d4e5f67890"
```

### JavaScript: Idempotency Key Management

```javascript
const crypto = require('crypto');

function generateIdempotencyKey(eventType, uniqueId, timestamp = new Date()) {
  const dateStr = timestamp.toISOString().split('T')[0].replace(/-/g, '');
  return `${eventType}-${uniqueId}-${dateStr}`;
}

function generateContentBasedKey(eventData) {
  const content = JSON.stringify(eventData, Object.keys(eventData).sort());
  const hash = crypto.createHash('sha256').update(content).digest('hex').substring(0, 16);
  return `content-${hash}`;
}

// Store sent events to prevent duplicates
class IdempotencyCache {
  constructor() {
    this.cache = new Map();
    this.ttl = 86400000; // 24 hours
  }

  has(key) {
    const entry = this.cache.get(key);
    if (!entry) return false;

    if (Date.now() - entry.timestamp > this.ttl) {
      this.cache.delete(key);
      return false;
    }

    return true;
  }

  get(key) {
    const entry = this.cache.get(key);
    return entry ? entry.value : null;
  }

  set(key, value) {
    this.cache.set(key, {
      value,
      timestamp: Date.now()
    });
  }
}

// Usage
const cache = new IdempotencyCache();

async function sendEventIdempotent(client, eventData, uniqueId) {
  const key = generateIdempotencyKey(eventData.event_type, uniqueId);

  // Check cache first
  if (cache.has(key)) {
    console.log('Event already sent, returning cached result');
    return cache.get(key);
  }

  // Send event with idempotency key
  const result = await client.sendEvent(eventData, key);
  cache.set(key, result);

  return result;
}
```

## Webhook Setup

### Python: Webhook Receiver Example

```python
from fastapi import FastAPI, Request, Header, HTTPException
import hmac
import hashlib

app = FastAPI()

WEBHOOK_SECRET = "your-webhook-secret"

def verify_webhook_signature(body: bytes, signature: str) -> bool:
    """Verify webhook signature from Zapier."""
    expected_signature = hmac.new(
        WEBHOOK_SECRET.encode('utf-8'),
        body,
        hashlib.sha256
    ).hexdigest()

    return hmac.compare_digest(signature, expected_signature)

@app.post("/webhooks/zapier")
async def receive_event(
    request: Request,
    x_signature: str = Header(..., alias="X-Signature")
):
    """Receive event from Zapier Triggers API."""
    body = await request.body()

    # Verify signature
    if not verify_webhook_signature(body, x_signature):
        raise HTTPException(status_code=403, detail="Invalid signature")

    # Process event
    event_data = await request.json()

    print(f"Received event: {event_data['event_type']}")
    print(f"Event ID: {event_data['event_id']}")
    print(f"Data: {event_data['data']}")

    # Your business logic here
    # ...

    return {"status": "received"}
```

### Express.js: Webhook Receiver Example

```javascript
const express = require('express');
const crypto = require('crypto');

const app = express();
const WEBHOOK_SECRET = 'your-webhook-secret';

// Parse raw body for signature verification
app.use(express.raw({ type: 'application/json' }));

function verifyWebhookSignature(body, signature) {
  const expectedSignature = crypto
    .createHmac('sha256', WEBHOOK_SECRET)
    .update(body)
    .digest('hex');

  return crypto.timingSafeEqual(
    Buffer.from(signature),
    Buffer.from(expectedSignature)
  );
}

app.post('/webhooks/zapier', (req, res) => {
  const signature = req.headers['x-signature'];

  if (!signature) {
    return res.status(401).json({ error: 'Missing signature' });
  }

  // Verify signature
  if (!verifyWebhookSignature(req.body, signature)) {
    return res.status(403).json({ error: 'Invalid signature' });
  }

  // Parse event data
  const eventData = JSON.parse(req.body.toString());

  console.log('Received event:', eventData.event_type);
  console.log('Event ID:', eventData.event_id);
  console.log('Data:', eventData.data);

  // Your business logic here
  // ...

  res.json({ status: 'received' });
});

app.listen(3000, () => {
  console.log('Webhook receiver listening on port 3000');
});
```

## Common Patterns

### Retry Pattern with Exponential Backoff

```python
import time
import random

def exponential_backoff_retry(
    func,
    max_retries: int = 5,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    jitter: bool = True
):
    """Retry function with exponential backoff."""
    for attempt in range(max_retries):
        try:
            return func()
        except Exception as e:
            if attempt == max_retries - 1:
                raise

            # Calculate delay: base_delay * 2^attempt
            delay = min(base_delay * (2 ** attempt), max_delay)

            # Add jitter to prevent thundering herd
            if jitter:
                delay = delay * (0.5 + random.random())

            print(f"Retry {attempt + 1}/{max_retries} after {delay:.2f}s")
            time.sleep(delay)

# Usage
result = exponential_backoff_retry(
    lambda: client.send_event(event_data)
)
```

### Circuit Breaker Pattern

```javascript
class CircuitBreaker {
  constructor(threshold = 5, timeout = 60000) {
    this.failureThreshold = threshold;
    this.timeout = timeout;
    this.failures = 0;
    this.nextAttempt = Date.now();
    this.state = 'CLOSED'; // CLOSED, OPEN, HALF_OPEN
  }

  async execute(fn) {
    if (this.state === 'OPEN') {
      if (Date.now() < this.nextAttempt) {
        throw new Error('Circuit breaker is OPEN');
      }
      this.state = 'HALF_OPEN';
    }

    try {
      const result = await fn();
      this.onSuccess();
      return result;
    } catch (error) {
      this.onFailure();
      throw error;
    }
  }

  onSuccess() {
    this.failures = 0;
    this.state = 'CLOSED';
  }

  onFailure() {
    this.failures++;
    if (this.failures >= this.failureThreshold) {
      this.state = 'OPEN';
      this.nextAttempt = Date.now() + this.timeout;
    }
  }
}

// Usage
const breaker = new CircuitBreaker(5, 60000);

async function sendEventWithCircuitBreaker(client, eventData) {
  return breaker.execute(async () => {
    return await client.sendEvent(eventData);
  });
}
```

### Bulk Event Processing

```python
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict

def process_events_parallel(
    client: TriggersAPIClient,
    events: List[Dict],
    max_workers: int = 10
) -> List[Dict]:
    """Process multiple events in parallel."""
    results = []

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        # Submit all events
        future_to_event = {
            executor.submit(client.send_event, event): event
            for event in events
        }

        # Collect results as they complete
        for future in as_completed(future_to_event):
            event = future_to_event[future]
            try:
                result = future.result()
                results.append({
                    'success': True,
                    'event_id': result['event_id'],
                    'original': event
                })
            except Exception as e:
                results.append({
                    'success': False,
                    'error': str(e),
                    'original': event
                })

    return results

# Usage
events = [
    {
        "connection_id": "conn_abc123",
        "event_type": "sale.completed",
        "data": {"sale_id": i}
    }
    for i in range(100)
]

results = process_events_parallel(client, events, max_workers=20)
print(f"Processed {len([r for r in results if r['success']])}/{len(events)} events")
```

## Health Check

```bash
curl https://api.zapier.com/v1/triggers/health
```

**Response:**
```json
{
  "status": "healthy",
  "timestamp": "2025-11-10T12:00:00.000Z",
  "service": "triggers-api",
  "version": "1.0.0"
}
```

## Rate Limiting

The API implements rate limiting per API key. When you exceed the rate limit, you'll receive:

```json
{
  "error": "rate_limit_exceeded",
  "message": "Too many requests. Please slow down.",
  "details": {
    "limit": 1000,
    "window": "1m",
    "retry_after": 30
  }
}
```

**Headers in rate-limited response:**
```
X-RateLimit-Limit: 1000
X-RateLimit-Remaining: 0
X-RateLimit-Reset: 1699632000
Retry-After: 30
```

## Best Practices

1. **Always use idempotency keys** for critical events
2. **Implement retry logic** with exponential backoff
3. **Verify HMAC signatures** for webhook receivers
4. **Handle all error responses** appropriately
5. **Monitor event status** for mission-critical events
6. **Use batch processing** for high-volume scenarios
7. **Implement circuit breakers** for resilience
8. **Cache responses** when appropriate
9. **Log all API interactions** for debugging
10. **Set reasonable timeouts** on HTTP requests
