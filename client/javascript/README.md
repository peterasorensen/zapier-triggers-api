# Zapier Triggers API - JavaScript/TypeScript Client

Official JavaScript/TypeScript client library for the Zapier Triggers API. Send events to Zapier and trigger workflows with a simple, production-ready client.

## Installation

Install using npm:

```bash
npm install zapier-triggers
```

Or using yarn:

```bash
yarn add zapier-triggers
```

## Quick Start

### TypeScript

```typescript
import { ZapierTriggersClient } from 'zapier-triggers';

// Initialize the client
const client = new ZapierTriggersClient({
  apiKey: 'your-api-key-here',
  baseUrl: 'https://api.zapier.com/v1/triggers'
});

// Send an event
const eventId = await client.sendEvent(
  'conn_abc123',
  'user.created',
  {
    userId: '12345',
    email: 'user@example.com',
    name: 'John Doe'
  }
);

console.log(`Event sent successfully: ${eventId}`);
```

### JavaScript (CommonJS)

```javascript
const { ZapierTriggersClient } = require('zapier-triggers');

const client = new ZapierTriggersClient({
  apiKey: 'your-api-key-here'
});

async function sendEvent() {
  const eventId = await client.sendEvent(
    'conn_abc123',
    'user.created',
    { userId: '12345', email: 'user@example.com' }
  );
  console.log(`Event sent: ${eventId}`);
}

sendEvent();
```

## Features

- **Simple API**: Easy-to-use methods for common operations
- **TypeScript Support**: Full type definitions included
- **Automatic Retries**: Built-in exponential backoff for failed requests
- **HMAC Signatures**: Optional HMAC-SHA256 request signing
- **Error Handling**: Comprehensive error classes
- **Production Ready**: Robust error handling and retry logic

## Usage Examples

### Sending Events

Send a single event to trigger a Zap:

```typescript
const client = new ZapierTriggersClient({ apiKey: 'your-api-key' });

// Send event with idempotency key
const eventId = await client.sendEvent(
  'conn_shopify_store_123',
  'order.created',
  {
    orderId: 'ORD-12345',
    customerEmail: 'customer@example.com',
    total: 99.99,
    items: [
      { sku: 'WIDGET-1', quantity: 2, price: 49.99 }
    ]
  },
  'order-12345-created' // Idempotency key prevents duplicates
);

console.log(`Event ID: ${eventId}`);
```

### Retrieving Inbox Events

Get pending events for a connection:

```typescript
// Get all pending events
const events = await client.getInbox('conn_abc123', { status: 'pending' });

for (const event of events) {
  console.log(`Event ID: ${event.eventId}`);
  console.log(`Data: ${JSON.stringify(event.eventData)}`);
  console.log(`Created: ${event.createdAt}`);
  console.log('---');
}

// Get delivered events with custom limit
const deliveredEvents = await client.getInbox('conn_abc123', {
  status: 'delivered',
  limit: 50
});
```

### Acknowledging Events

Mark events as delivered after processing:

```typescript
// Acknowledge a single event
const success = await client.acknowledgeEvent(
  'evt_xyz789',
  'conn_abc123'
);

if (success) {
  console.log('Event acknowledged successfully');
}

// Acknowledge multiple events at once
const eventIds = ['evt_123', 'evt_456', 'evt_789'];
const result = await client.acknowledgeEvents(eventIds);

console.log(`Acknowledged: ${result.acknowledged}`);
console.log(`Failed: ${result.failed.length}`);
if (result.failed.length > 0) {
  console.log(`Failed IDs: ${result.failed}`);
}
```

### Getting Event Details

Retrieve detailed information about a specific event:

```typescript
const event = await client.getEventDetails('evt_xyz789');

console.log(`Event ID: ${event.eventId}`);
console.log(`Connection: ${event.connectionId}`);
console.log(`Status: ${event.status}`);
console.log(`Data: ${JSON.stringify(event.eventData)}`);
console.log(`Created: ${event.createdAt}`);
console.log(`Updated: ${event.updatedAt}`);
```

### Using HMAC Signatures

For enhanced security, enable HMAC signature verification:

```typescript
const client = new ZapierTriggersClient({
  apiKey: 'your-api-key',
  hmacSecret: 'your-hmac-secret' // Enable HMAC signatures
});

// All requests will now include X-Signature header
const eventId = await client.sendEvent(
  'conn_abc123',
  'user.updated',
  { userId: '12345', status: 'active' }
);
```

### Error Handling

Handle specific error types gracefully:

```typescript
import {
  ZapierTriggersClient,
  AuthenticationError,
  ValidationError,
  RateLimitError,
  NotFoundError,
  ServerError,
  NetworkError
} from 'zapier-triggers';

const client = new ZapierTriggersClient({ apiKey: 'your-api-key' });

try {
  const eventId = await client.sendEvent(
    'conn_abc123',
    'user.created',
    { userId: '12345' }
  );
} catch (error) {
  if (error instanceof AuthenticationError) {
    console.error(`Authentication failed: ${error.message}`);
    console.error(`Status code: ${error.statusCode}`);
  } else if (error instanceof ValidationError) {
    console.error(`Validation error: ${error.message}`);
    console.error(`Details: ${JSON.stringify(error.responseData)}`);
  } else if (error instanceof RateLimitError) {
    console.error(`Rate limit exceeded. Retry after ${error.retryAfter} seconds`);
    await new Promise(resolve => setTimeout(resolve, error.retryAfter! * 1000));
    // Retry the request
  } else if (error instanceof NotFoundError) {
    console.error(`Resource not found: ${error.message}`);
  } else if (error instanceof ServerError) {
    console.error(`Server error: ${error.message}`);
    // Implement retry logic
  } else if (error instanceof NetworkError) {
    console.error(`Network error: ${error.message}`);
    // Check connection and retry
  }
}
```

### Batch Processing

Process events in batches for efficiency:

```typescript
async function processInboxEvents(
  connectionId: string,
  batchSize: number = 20
): Promise<void> {
  const batch: string[] = [];
  const events = await client.getInbox(connectionId, { limit: batchSize });

  for (const event of events) {
    // Process the event
    await processEvent(event);
    batch.push(event.eventId);

    // Acknowledge in batches
    if (batch.length >= batchSize) {
      const result = await client.acknowledgeEvents(batch);
      console.log(`Acknowledged ${result.acknowledged} events`);
      batch.length = 0;
    }
  }

  // Acknowledge remaining events
  if (batch.length > 0) {
    const result = await client.acknowledgeEvents(batch);
    console.log(`Acknowledged ${result.acknowledged} events`);
  }
}

async function processEvent(event: any): Promise<void> {
  console.log(`Processing event ${event.eventId}: ${JSON.stringify(event.eventData)}`);
  // Your processing logic here
}

// Run batch processing
await processInboxEvents('conn_abc123', 50);
```

### Custom Configuration

Configure client behavior:

```typescript
const client = new ZapierTriggersClient({
  apiKey: 'your-api-key',
  baseUrl: 'https://api.example.com',
  hmacSecret: 'your-hmac-secret',
  timeout: 60000, // Request timeout in milliseconds
  maxRetries: 5 // Maximum retry attempts
});
```

## Configuration

### Required Parameters

- `apiKey`: Your Zapier Triggers API key (required)

### Optional Parameters

- `baseUrl`: API base URL (default: `https://api.zapier.com/v1/triggers`)
- `hmacSecret`: HMAC secret for request signing (optional but recommended)
- `timeout`: Request timeout in milliseconds (default: 30000)
- `maxRetries`: Maximum retry attempts (default: 3)

## API Reference

### ZapierTriggersClient

Main client class for interacting with the API.

#### Methods

##### `sendEvent(connectionId, eventType, data, idempotencyKey?)`

Send an event to trigger a Zap.

**Parameters:**
- `connectionId` (string): Unique identifier for the connection
- `eventType` (string): Type of event being sent
- `data` (object): Event data payload
- `idempotencyKey` (string, optional): Key for idempotent requests

**Returns:** `Promise<string>` - Event ID

**Throws:** `AuthenticationError`, `ValidationError`, `RateLimitError`, `ServerError`, `NetworkError`

##### `getInbox(connectionId, options?)`

Get inbox events for a connection.

**Parameters:**
- `connectionId` (string): Connection ID to filter events
- `options` (object, optional):
  - `status` (string): Filter by status (pending, delivered, dead, all)
  - `limit` (number): Maximum number of events to return
  - `cursor` (string): Pagination cursor

**Returns:** `Promise<InboxEvent[]>` - Array of inbox events

**Throws:** `AuthenticationError`, `ValidationError`, `ServerError`, `NetworkError`

##### `acknowledgeEvent(eventId, connectionId)`

Acknowledge a single event as delivered.

**Parameters:**
- `eventId` (string): Event ID to acknowledge
- `connectionId` (string): Connection ID for the event

**Returns:** `Promise<boolean>` - True if acknowledged successfully

**Throws:** `NotFoundError`, `AuthenticationError`, `ServerError`, `NetworkError`

##### `acknowledgeEvents(eventIds)`

Acknowledge multiple events as delivered.

**Parameters:**
- `eventIds` (string[]): Array of event IDs to acknowledge (max 100)

**Returns:** `Promise<AcknowledgeResponse>` - Acknowledgment results

**Throws:** `ValidationError`, `AuthenticationError`, `ServerError`, `NetworkError`

##### `getEventDetails(eventId)`

Get detailed information about a specific event.

**Parameters:**
- `eventId` (string): Event ID to retrieve

**Returns:** `Promise<EventDetails>` - Full event information

**Throws:** `NotFoundError`, `AuthenticationError`, `ServerError`, `NetworkError`

## Types

### ClientConfig

```typescript
interface ClientConfig {
  apiKey: string;
  baseUrl?: string;
  hmacSecret?: string;
  timeout?: number;
  maxRetries?: number;
}
```

### InboxEvent

```typescript
interface InboxEvent {
  eventId: string;
  connectionId: string;
  status: string;
  eventData: Record<string, any>;
  createdAt: string;
  updatedAt: string;
}
```

### EventDetails

```typescript
interface EventDetails {
  eventId: string;
  connectionId: string;
  status: string;
  eventData: Record<string, any>;
  createdAt: string;
  updatedAt: string;
  idempotencyKey?: string;
  payloadHash?: string;
}
```

### AcknowledgeResponse

```typescript
interface AcknowledgeResponse {
  status: string;
  acknowledged: number;
  failed: string[];
  timestamp: string;
}
```

## Error Classes

- `ZapierTriggersError`: Base error class
- `AuthenticationError`: Authentication failed (401)
- `ValidationError`: Request validation failed (400, 422)
- `RateLimitError`: Rate limit exceeded (429)
- `NotFoundError`: Resource not found (404)
- `ServerError`: Server error (5xx)
- `NetworkError`: Network/connection error
- `IdempotencyError`: Idempotency key conflict

## Development

### Building

```bash
npm install
npm run build
```

### Running Tests

```bash
npm test

# With coverage
npm run test:coverage

# Watch mode
npm run test:watch
```

### Linting

```bash
npm run lint
npm run format
```

## Requirements

- Node.js 14.0.0 or higher
- TypeScript 5.0+ (for TypeScript projects)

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
- Full TypeScript support
