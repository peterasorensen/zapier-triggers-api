/**
 * Zapier Triggers API TypeScript/JavaScript Client.
 *
 * This module provides a production-ready client for interacting with the
 * Zapier Triggers API with automatic retry logic, HMAC signature generation,
 * and comprehensive error handling.
 *
 * @example
 * ```typescript
 * import { ZapierTriggersClient } from 'zapier-triggers';
 *
 * const client = new ZapierTriggersClient({
 *   apiKey: 'your-api-key',
 * });
 *
 * const eventId = await client.sendEvent({
 *   connectionId: 'conn_abc123',
 *   eventType: 'user.created',
 *   data: { userId: '12345', email: 'user@example.com' }
 * });
 * ```
 */

import * as crypto from 'crypto';
import {
  AuthenticationError,
  ValidationError,
  RateLimitError,
  NotFoundError,
  ServerError,
  NetworkError,
  ZapierTriggersError,
} from './errors';
import {
  ClientConfig,
  SendEventRequest,
  SendEventResponse,
  GetInboxOptions,
  InboxEvent,
  InboxResponse,
  AcknowledgeRequest,
  AcknowledgeResponse,
  EventDetails,
  RequestOptions,
} from './types';

/**
 * Client for interacting with the Zapier Triggers API.
 *
 * This client provides methods for sending events, retrieving inbox events,
 * and acknowledging event delivery. It includes automatic retry logic with
 * exponential backoff and optional HMAC signature generation.
 */
export class ZapierTriggersClient {
  private apiKey: string;
  private baseUrl: string;
  private hmacSecret?: string;
  private timeout: number;
  private maxRetries: number;

  /**
   * Initialize the Zapier Triggers API client.
   *
   * @param config - Configuration options
   *
   * @example
   * ```typescript
   * const client = new ZapierTriggersClient({
   *   apiKey: 'your-api-key',
   *   baseUrl: 'https://api.example.com',
   *   hmacSecret: 'your-hmac-secret',
   *   timeout: 30000,
   *   maxRetries: 3
   * });
   * ```
   */
  constructor(config: ClientConfig) {
    this.apiKey = config.apiKey;
    this.baseUrl = (config.baseUrl || 'https://api.zapier.com/v1/triggers').replace(/\/$/, '');
    this.hmacSecret = config.hmacSecret;
    this.timeout = config.timeout || 30000;
    this.maxRetries = config.maxRetries || 3;
  }

  /**
   * Generate HMAC-SHA256 signature for a request payload.
   *
   * @param payload - JSON string of the request body
   * @returns Hexadecimal HMAC signature
   * @throws {Error} If hmac_secret is not configured
   */
  private generateSignature(payload: string): string {
    if (!this.hmacSecret) {
      throw new Error('HMAC secret is required for signature generation');
    }

    return crypto
      .createHmac('sha256', this.hmacSecret)
      .update(payload)
      .digest('hex');
  }

  /**
   * Build request headers including authentication and optional HMAC signature.
   *
   * @param options - Request options
   * @returns HTTP headers object
   */
  private buildHeaders(options: {
    idempotencyKey?: string;
    includeSignature?: boolean;
    payload?: string;
  }): Record<string, string> {
    const headers: Record<string, string> = {
      'X-API-Key': this.apiKey,
      'Content-Type': 'application/json',
      'User-Agent': 'zapier-triggers-js-client/1.0.0',
    };

    if (options.idempotencyKey) {
      headers['Idempotency-Key'] = options.idempotencyKey;
    }

    if (options.includeSignature && this.hmacSecret && options.payload) {
      headers['X-Signature'] = this.generateSignature(options.payload);
    }

    return headers;
  }

  /**
   * Handle API response and throw appropriate errors.
   *
   * @param response - Fetch response object
   * @returns Parsed JSON response data
   * @throws {AuthenticationError} For 401 errors
   * @throws {ValidationError} For 400 and 422 errors
   * @throws {RateLimitError} For 429 errors
   * @throws {NotFoundError} For 404 errors
   * @throws {ServerError} For 5xx errors
   * @throws {ZapierTriggersError} For other errors
   */
  private async handleResponse(response: Response): Promise<any> {
    let responseData: any;
    try {
      responseData = await response.json();
    } catch {
      responseData = { message: await response.text() };
    }

    if (response.status === 401) {
      throw new AuthenticationError(
        'Authentication failed. Check your API key.',
        response.status,
        responseData
      );
    } else if (response.status === 400 || response.status === 422) {
      throw new ValidationError(
        responseData.detail || 'Validation error',
        response.status,
        responseData
      );
    } else if (response.status === 404) {
      throw new NotFoundError(
        responseData.detail || 'Resource not found',
        response.status,
        responseData
      );
    } else if (response.status === 429) {
      const retryAfter = parseInt(response.headers.get('Retry-After') || '60', 10);
      throw new RateLimitError(
        'Rate limit exceeded',
        retryAfter,
        response.status,
        responseData
      );
    } else if (response.status >= 500) {
      throw new ServerError(
        `Server error: ${response.status}`,
        response.status,
        responseData
      );
    } else if (!response.ok) {
      throw new ZapierTriggersError(
        responseData.detail || 'Unknown error',
        response.status,
        responseData
      );
    }

    return responseData;
  }

  /**
   * Make an HTTP request with retry logic.
   *
   * @param options - Request options
   * @returns Parsed response data
   */
  private async request(options: RequestOptions): Promise<any> {
    const url = new URL(options.path, this.baseUrl);

    if (options.params) {
      Object.entries(options.params).forEach(([key, value]) => {
        url.searchParams.append(key, String(value));
      });
    }

    const payload = options.body ? JSON.stringify(options.body) : undefined;

    const headers = this.buildHeaders({
      idempotencyKey: options.idempotencyKey,
      includeSignature: !!this.hmacSecret && !!payload,
      payload,
    });

    let lastError: Error | null = null;

    for (let attempt = 0; attempt <= this.maxRetries; attempt++) {
      try {
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), this.timeout);

        const response = await fetch(url.toString(), {
          method: options.method,
          headers,
          body: payload,
          signal: controller.signal,
        });

        clearTimeout(timeoutId);
        return await this.handleResponse(response);
      } catch (error: any) {
        lastError = error;

        // Don't retry on client errors
        if (
          error instanceof AuthenticationError ||
          error instanceof ValidationError ||
          error instanceof NotFoundError
        ) {
          throw error;
        }

        // Retry on server errors and rate limits
        if (attempt < this.maxRetries) {
          const delay = error instanceof RateLimitError
            ? (error.retryAfter || 1) * 1000
            : Math.pow(2, attempt) * 1000;

          await new Promise((resolve) => setTimeout(resolve, delay));
          continue;
        }

        // Convert fetch errors to NetworkError
        if (error.name === 'AbortError') {
          throw new NetworkError('Request timeout');
        } else if (error.name === 'TypeError' && error.message.includes('fetch')) {
          throw new NetworkError(`Network error: ${error.message}`);
        }

        throw error;
      }
    }

    throw lastError || new NetworkError('Request failed after retries');
  }

  /**
   * Send an event to the Zapier Triggers API.
   *
   * @param connectionId - Unique identifier for the connection/integration
   * @param eventType - Type of event being sent
   * @param data - Event data payload
   * @param idempotencyKey - Optional idempotency key for duplicate prevention
   * @returns Event ID of the created event
   *
   * @example
   * ```typescript
   * const eventId = await client.sendEvent(
   *   'conn_abc123',
   *   'user.created',
   *   { userId: '12345', email: 'user@example.com' },
   *   'unique-key-123'
   * );
   * console.log(`Event ID: ${eventId}`);
   * ```
   */
  async sendEvent(
    connectionId: string,
    eventType: string,
    data: Record<string, any>,
    idempotencyKey?: string
  ): Promise<string> {
    const eventData = { ...data };
    if (eventType) {
      eventData.event_type = eventType;
    }

    const response = await this.request({
      method: 'POST',
      path: '/events',
      body: {
        connection_id: connectionId,
        event_data: eventData,
      },
      idempotencyKey,
    });

    const eventResponse = response as SendEventResponse;
    return eventResponse.eventId || eventResponse.event_id;
  }

  /**
   * Get inbox events for a connection.
   *
   * @param connectionId - Connection ID to filter events
   * @param options - Optional filtering and pagination options
   * @returns Array of inbox events
   *
   * @example
   * ```typescript
   * // Get all pending events
   * const events = await client.getInbox('conn_abc123');
   * for (const event of events) {
   *   console.log(`Event: ${event.eventId}`);
   *   console.log(`Data: ${JSON.stringify(event.eventData)}`);
   * }
   *
   * // Get delivered events with custom limit
   * const deliveredEvents = await client.getInbox('conn_abc123', {
   *   status: 'delivered',
   *   limit: 50
   * });
   * ```
   */
  async getInbox(
    connectionId: string,
    options: GetInboxOptions = {}
  ): Promise<InboxEvent[]> {
    const params: Record<string, string | number> = {
      connection_id: connectionId,
      limit: options.limit || 20,
      offset: 0,
    };

    if (options.status && options.status !== 'all') {
      params.status = options.status;
    }

    const allEvents: InboxEvent[] = [];
    let hasMore = true;

    while (hasMore) {
      const response = await this.request({
        method: 'GET',
        path: '/inbox',
        params,
      });

      const inboxResponse = response as InboxResponse;

      // Convert snake_case to camelCase
      const events = inboxResponse.events.map(event => ({
        eventId: event.event_id || event.eventId,
        connectionId: event.connection_id || event.connectionId,
        status: event.status,
        eventData: event.event_data || event.eventData,
        createdAt: event.created_at || event.createdAt,
        updatedAt: event.updated_at || event.updatedAt,
      }));

      allEvents.push(...events);

      hasMore = inboxResponse.has_more || inboxResponse.hasMore || false;
      params.offset = (params.offset as number) + events.length;

      if (events.length === 0) {
        break;
      }

      // Stop if we've reached the requested limit
      if (options.limit && allEvents.length >= options.limit) {
        break;
      }
    }

    return options.limit ? allEvents.slice(0, options.limit) : allEvents;
  }

  /**
   * Acknowledge a single event as delivered.
   *
   * This is a convenience method that wraps acknowledgeEvents for single events.
   *
   * @param eventId - Event ID to acknowledge
   * @param connectionId - Connection ID for the event
   * @returns True if acknowledged successfully
   *
   * @example
   * ```typescript
   * const success = await client.acknowledgeEvent('evt_xyz789', 'conn_abc123');
   * if (success) {
   *   console.log('Event acknowledged');
   * }
   * ```
   */
  async acknowledgeEvent(eventId: string, connectionId: string): Promise<boolean> {
    const result = await this.acknowledgeEvents([eventId]);
    return result.acknowledged > 0 && !result.failed.includes(eventId);
  }

  /**
   * Acknowledge multiple events as delivered.
   *
   * @param eventIds - List of event IDs to acknowledge (max 100)
   * @returns Acknowledgment response with results
   *
   * @example
   * ```typescript
   * const result = await client.acknowledgeEvents([
   *   'evt_xyz789',
   *   'evt_abc123',
   *   'evt_def456'
   * ]);
   * console.log(`Acknowledged: ${result.acknowledged}`);
   * console.log(`Failed: ${result.failed}`);
   * ```
   */
  async acknowledgeEvents(eventIds: string[]): Promise<AcknowledgeResponse> {
    if (!eventIds || eventIds.length === 0) {
      throw new ValidationError('eventIds cannot be empty');
    }

    if (eventIds.length > 100) {
      throw new ValidationError('Cannot acknowledge more than 100 events at once');
    }

    const response = await this.request({
      method: 'POST',
      path: '/inbox/ack',
      body: {
        event_ids: eventIds,
      },
    });

    return {
      status: response.status,
      acknowledged: response.acknowledged,
      failed: response.failed || [],
      timestamp: response.timestamp,
    };
  }

  /**
   * Get detailed information about a specific event.
   *
   * @param eventId - Event ID to retrieve
   * @returns Event details
   *
   * @example
   * ```typescript
   * const event = await client.getEventDetails('evt_xyz789');
   * console.log(`Status: ${event.status}`);
   * console.log(`Created: ${event.createdAt}`);
   * console.log(`Data: ${JSON.stringify(event.eventData)}`);
   * ```
   */
  async getEventDetails(eventId: string): Promise<EventDetails> {
    const response = await this.request({
      method: 'GET',
      path: `/events/${eventId}`,
    });

    return {
      eventId: response.event_id || response.eventId,
      connectionId: response.connection_id || response.connectionId,
      status: response.status,
      eventData: response.event_data || response.eventData,
      createdAt: response.created_at || response.createdAt,
      updatedAt: response.updated_at || response.updatedAt,
      idempotencyKey: response.idempotency_key || response.idempotencyKey,
      payloadHash: response.payload_hash || response.payloadHash,
    };
  }
}
