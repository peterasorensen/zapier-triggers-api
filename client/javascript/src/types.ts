/**
 * TypeScript type definitions for the Zapier Triggers API client.
 */

/**
 * Event status constants.
 */
export enum EventStatus {
  PENDING = 'pending',
  DELIVERED = 'delivered',
  DEAD = 'dead',
}

/**
 * Configuration options for the ZapierTriggersClient.
 */
export interface ClientConfig {
  /** API key for authentication */
  apiKey: string;
  /** Base URL for the API */
  baseUrl?: string;
  /** Optional HMAC secret for request signing */
  hmacSecret?: string;
  /** Request timeout in milliseconds */
  timeout?: number;
  /** Maximum number of retries for failed requests */
  maxRetries?: number;
}

/**
 * Request payload for sending an event.
 */
export interface SendEventRequest {
  /** Unique identifier for the connection/integration */
  connectionId: string;
  /** Event data payload */
  eventData: Record<string, any>;
}

/**
 * Response from sending an event.
 */
export interface SendEventResponse {
  /** Status of the request */
  status: string;
  /** Unique event identifier */
  eventId: string;
  /** Response message */
  message: string;
  /** ISO 8601 timestamp */
  timestamp: string;
}

/**
 * Options for retrieving inbox events.
 */
export interface GetInboxOptions {
  /** Filter by event status */
  status?: 'pending' | 'delivered' | 'dead' | 'all';
  /** Maximum number of events to return */
  limit?: number;
  /** Pagination cursor */
  cursor?: string;
}

/**
 * An event in the inbox.
 */
export interface InboxEvent {
  /** Unique event identifier */
  eventId: string;
  /** Connection identifier */
  connectionId: string;
  /** Event status */
  status: string;
  /** Event payload data */
  eventData: Record<string, any>;
  /** ISO 8601 creation timestamp */
  createdAt: string;
  /** ISO 8601 last update timestamp */
  updatedAt: string;
}

/**
 * Response from retrieving inbox events.
 */
export interface InboxResponse {
  /** List of events in inbox */
  events: InboxEvent[];
  /** Total number of events */
  total: number;
  /** Limit applied to the query */
  limit: number;
  /** Offset applied to the query */
  offset: number;
  /** Whether more events are available */
  hasMore: boolean;
}

/**
 * Request for acknowledging events.
 */
export interface AcknowledgeRequest {
  /** List of event IDs to acknowledge */
  eventIds: string[];
}

/**
 * Response from acknowledging events.
 */
export interface AcknowledgeResponse {
  /** Status of the acknowledgment */
  status: string;
  /** Number of events acknowledged */
  acknowledged: number;
  /** List of event IDs that failed */
  failed: string[];
  /** ISO 8601 timestamp */
  timestamp: string;
}

/**
 * Detailed event information.
 */
export interface EventDetails {
  /** Unique event identifier */
  eventId: string;
  /** Connection identifier */
  connectionId: string;
  /** Event status */
  status: string;
  /** Event payload data */
  eventData: Record<string, any>;
  /** ISO 8601 creation timestamp */
  createdAt: string;
  /** ISO 8601 last update timestamp */
  updatedAt: string;
  /** Idempotency key */
  idempotencyKey?: string;
  /** Payload hash */
  payloadHash?: string;
}

/**
 * Internal request options.
 */
export interface RequestOptions {
  method: 'GET' | 'POST' | 'PUT' | 'DELETE';
  path: string;
  body?: any;
  params?: Record<string, string | number>;
  idempotencyKey?: string;
}
