/**
 * Zapier Triggers API TypeScript/JavaScript Client.
 *
 * Official client library for the Zapier Triggers API.
 * Provides easy-to-use methods for sending events, retrieving inbox events,
 * and acknowledging event delivery.
 *
 * @example
 * ```typescript
 * import { ZapierTriggersClient } from 'zapier-triggers';
 *
 * const client = new ZapierTriggersClient({ apiKey: 'your-api-key' });
 *
 * const eventId = await client.sendEvent(
 *   'conn_abc123',
 *   'user.created',
 *   { userId: '12345' }
 * );
 * ```
 *
 * @packageDocumentation
 */

export { ZapierTriggersClient } from './client';

export {
  ZapierTriggersError,
  AuthenticationError,
  ValidationError,
  RateLimitError,
  NotFoundError,
  ServerError,
  NetworkError,
  IdempotencyError,
} from './errors';

export {
  EventStatus,
  ClientConfig,
  SendEventRequest,
  SendEventResponse,
  GetInboxOptions,
  InboxEvent,
  InboxResponse,
  AcknowledgeRequest,
  AcknowledgeResponse,
  EventDetails,
} from './types';
