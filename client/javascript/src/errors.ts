/**
 * Custom error classes for the Zapier Triggers API client.
 *
 * This module defines error classes for handling various error scenarios
 * when interacting with the Zapier Triggers API.
 */

/**
 * Base error class for all Zapier Triggers API errors.
 */
export class ZapierTriggersError extends Error {
  statusCode?: number;
  responseData?: any;

  constructor(message: string, statusCode?: number, responseData?: any) {
    super(message);
    this.name = 'ZapierTriggersError';
    this.statusCode = statusCode;
    this.responseData = responseData;
    Object.setPrototypeOf(this, ZapierTriggersError.prototype);
  }
}

/**
 * Raised when authentication fails.
 *
 * This typically occurs when the API key is invalid or missing.
 */
export class AuthenticationError extends ZapierTriggersError {
  constructor(message: string, statusCode?: number, responseData?: any) {
    super(message, statusCode, responseData);
    this.name = 'AuthenticationError';
    Object.setPrototypeOf(this, AuthenticationError.prototype);
  }
}

/**
 * Raised when request validation fails.
 *
 * This occurs when the request data doesn't meet API requirements.
 */
export class ValidationError extends ZapierTriggersError {
  constructor(message: string, statusCode?: number, responseData?: any) {
    super(message, statusCode, responseData);
    this.name = 'ValidationError';
    Object.setPrototypeOf(this, ValidationError.prototype);
  }
}

/**
 * Raised when rate limit is exceeded.
 *
 * The client should implement backoff and retry logic when this occurs.
 */
export class RateLimitError extends ZapierTriggersError {
  retryAfter?: number;

  constructor(message: string, retryAfter?: number, statusCode?: number, responseData?: any) {
    super(message, statusCode, responseData);
    this.name = 'RateLimitError';
    this.retryAfter = retryAfter;
    Object.setPrototypeOf(this, RateLimitError.prototype);
  }
}

/**
 * Raised when a requested resource is not found.
 *
 * This typically occurs when querying for a non-existent event.
 */
export class NotFoundError extends ZapierTriggersError {
  constructor(message: string, statusCode?: number, responseData?: any) {
    super(message, statusCode, responseData);
    this.name = 'NotFoundError';
    Object.setPrototypeOf(this, NotFoundError.prototype);
  }
}

/**
 * Raised when the API returns a server error (5xx).
 *
 * The client should implement retry logic for these errors.
 */
export class ServerError extends ZapierTriggersError {
  constructor(message: string, statusCode?: number, responseData?: any) {
    super(message, statusCode, responseData);
    this.name = 'ServerError';
    Object.setPrototypeOf(this, ServerError.prototype);
  }
}

/**
 * Raised when a network error occurs.
 *
 * This includes connection timeouts, DNS failures, etc.
 */
export class NetworkError extends ZapierTriggersError {
  constructor(message: string, statusCode?: number, responseData?: any) {
    super(message, statusCode, responseData);
    this.name = 'NetworkError';
    Object.setPrototypeOf(this, NetworkError.prototype);
  }
}

/**
 * Raised when an idempotency key conflict occurs.
 *
 * This happens when the same idempotency key is used for different request data.
 */
export class IdempotencyError extends ZapierTriggersError {
  constructor(message: string, statusCode?: number, responseData?: any) {
    super(message, statusCode, responseData);
    this.name = 'IdempotencyError';
    Object.setPrototypeOf(this, IdempotencyError.prototype);
  }
}
