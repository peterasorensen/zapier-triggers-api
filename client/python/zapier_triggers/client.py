"""
Zapier Triggers API Python Client.

This module provides a production-ready client for interacting with the
Zapier Triggers API with automatic retry logic, HMAC signature generation,
and comprehensive error handling.

Example:
    >>> from zapier_triggers import ZapierTriggersClient
    >>> client = ZapierTriggersClient(api_key="your-api-key")
    >>> event_id = client.send_event(
    ...     connection_id="conn_abc123",
    ...     event_type="user.created",
    ...     data={"user_id": "12345", "email": "user@example.com"}
    ... )
    >>> print(f"Event sent: {event_id}")
"""

import hashlib
import hmac
import json
import time
from typing import Any, Dict, Iterator, List, Optional
from urllib.parse import urlencode

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .exceptions import (
    AuthenticationError,
    IdempotencyError,
    NetworkError,
    NotFoundError,
    RateLimitError,
    ServerError,
    ValidationError,
    ZapierTriggersError,
)
from .models import (
    AcknowledgeResponse,
    EventDetails,
    InboxEvent,
    InboxResponse,
    SendEventResponse,
)


class ZapierTriggersClient:
    """
    Client for interacting with the Zapier Triggers API.

    This client provides methods for sending events, retrieving inbox events,
    and acknowledging event delivery. It includes automatic retry logic with
    exponential backoff and optional HMAC signature generation.

    Attributes:
        api_key: API key for authentication
        base_url: Base URL for the API
        hmac_secret: Optional HMAC secret for request signing
        timeout: Request timeout in seconds
        max_retries: Maximum number of retries for failed requests
    """

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.zapier.com/v1/triggers",
        hmac_secret: Optional[str] = None,
        timeout: int = 30,
        max_retries: int = 3,
    ):
        """
        Initialize the Zapier Triggers API client.

        Args:
            api_key: API key for authentication
            base_url: Base URL for the API (default: production URL)
            hmac_secret: Optional HMAC secret for request signing
            timeout: Request timeout in seconds (default: 30)
            max_retries: Maximum number of retries (default: 3)

        Example:
            >>> client = ZapierTriggersClient(
            ...     api_key="your-api-key",
            ...     base_url="https://api.example.com",
            ...     hmac_secret="your-hmac-secret"
            ... )
        """
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.hmac_secret = hmac_secret
        self.timeout = timeout
        self.max_retries = max_retries

        # Configure session with retry logic
        self.session = self._create_session()

    def _create_session(self) -> requests.Session:
        """
        Create a requests session with retry logic.

        Returns:
            Configured requests session with exponential backoff retry
        """
        session = requests.Session()

        # Configure retry strategy with exponential backoff
        retry_strategy = Retry(
            total=self.max_retries,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["HEAD", "GET", "POST", "PUT", "DELETE", "OPTIONS", "TRACE"],
            backoff_factor=1,  # 1s, 2s, 4s, 8s...
        )

        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)

        return session

    def _generate_signature(self, payload: str) -> str:
        """
        Generate HMAC-SHA256 signature for a request payload.

        Args:
            payload: JSON string of the request body

        Returns:
            Hexadecimal HMAC signature

        Raises:
            ValueError: If hmac_secret is not configured
        """
        if not self.hmac_secret:
            raise ValueError("HMAC secret is required for signature generation")

        signature = hmac.new(
            self.hmac_secret.encode("utf-8"),
            payload.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        return signature

    def _build_headers(
        self,
        idempotency_key: Optional[str] = None,
        include_signature: bool = False,
        payload: Optional[str] = None,
    ) -> Dict[str, str]:
        """
        Build request headers including authentication and optional HMAC signature.

        Args:
            idempotency_key: Optional idempotency key
            include_signature: Whether to include HMAC signature
            payload: Request payload for signature generation

        Returns:
            Dictionary of HTTP headers
        """
        headers = {
            "X-API-Key": self.api_key,
            "Content-Type": "application/json",
            "User-Agent": "zapier-triggers-python-client/1.0.0",
        }

        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key

        if include_signature and self.hmac_secret and payload:
            headers["X-Signature"] = self._generate_signature(payload)

        return headers

    def _handle_response(self, response: requests.Response) -> Dict[str, Any]:
        """
        Handle API response and raise appropriate exceptions for errors.

        Args:
            response: HTTP response object

        Returns:
            Parsed JSON response data

        Raises:
            AuthenticationError: For 401 errors
            ValidationError: For 400 and 422 errors
            RateLimitError: For 429 errors
            NotFoundError: For 404 errors
            ServerError: For 5xx errors
            ZapierTriggersError: For other errors
        """
        try:
            response_data = response.json()
        except ValueError:
            response_data = {"message": response.text}

        if response.status_code == 401:
            raise AuthenticationError(
                "Authentication failed. Check your API key.",
                status_code=response.status_code,
                response_data=response_data,
            )
        elif response.status_code in (400, 422):
            raise ValidationError(
                response_data.get("detail", "Validation error"),
                status_code=response.status_code,
                response_data=response_data,
            )
        elif response.status_code == 404:
            raise NotFoundError(
                response_data.get("detail", "Resource not found"),
                status_code=response.status_code,
                response_data=response_data,
            )
        elif response.status_code == 429:
            retry_after = int(response.headers.get("Retry-After", 60))
            raise RateLimitError(
                "Rate limit exceeded",
                status_code=response.status_code,
                response_data=response_data,
                retry_after=retry_after,
            )
        elif response.status_code >= 500:
            raise ServerError(
                f"Server error: {response.status_code}",
                status_code=response.status_code,
                response_data=response_data,
            )
        elif not response.ok:
            raise ZapierTriggersError(
                response_data.get("detail", "Unknown error"),
                status_code=response.status_code,
                response_data=response_data,
            )

        return response_data

    def send_event(
        self,
        connection_id: str,
        event_type: str,
        data: Dict[str, Any],
        idempotency_key: Optional[str] = None,
    ) -> str:
        """
        Send an event to the Zapier Triggers API.

        Args:
            connection_id: Unique identifier for the connection/integration
            event_type: Type of event being sent
            data: Event data payload
            idempotency_key: Optional idempotency key for duplicate prevention

        Returns:
            Event ID of the created event

        Raises:
            AuthenticationError: If authentication fails
            ValidationError: If request validation fails
            RateLimitError: If rate limit is exceeded
            ServerError: If server error occurs
            NetworkError: If network error occurs

        Example:
            >>> event_id = client.send_event(
            ...     connection_id="conn_abc123",
            ...     event_type="user.created",
            ...     data={"user_id": "12345", "email": "user@example.com"},
            ...     idempotency_key="unique-key-123"
            ... )
            >>> print(f"Event ID: {event_id}")
        """
        url = f"{self.base_url}/events"

        # Build request payload
        event_data = {"user_id": data.get("user_id"), **data}
        if event_type:
            event_data["event_type"] = event_type

        payload = {
            "connection_id": connection_id,
            "event_data": event_data,
        }

        payload_str = json.dumps(payload)

        # Build headers with optional HMAC signature
        headers = self._build_headers(
            idempotency_key=idempotency_key,
            include_signature=bool(self.hmac_secret),
            payload=payload_str,
        )

        try:
            response = self.session.post(
                url,
                data=payload_str,
                headers=headers,
                timeout=self.timeout,
            )

            response_data = self._handle_response(response)
            event_response = SendEventResponse(**response_data)

            return event_response.event_id

        except requests.exceptions.Timeout as e:
            raise NetworkError(f"Request timeout: {e}")
        except requests.exceptions.ConnectionError as e:
            raise NetworkError(f"Connection error: {e}")
        except requests.exceptions.RequestException as e:
            raise NetworkError(f"Network error: {e}")

    def get_inbox(
        self,
        connection_id: str,
        status: Optional[str] = "pending",
        limit: int = 20,
        cursor: Optional[str] = None,
    ) -> Iterator[InboxEvent]:
        """
        Get inbox events for a connection with automatic pagination.

        This method returns an iterator that automatically handles pagination,
        yielding events one at a time. Use cursor-based pagination for efficient
        iteration through large result sets.

        Args:
            connection_id: Connection ID to filter events
            status: Filter by status (pending, delivered, dead, all)
            limit: Number of events per page (max 100)
            cursor: Optional cursor for pagination

        Yields:
            InboxEvent objects

        Raises:
            AuthenticationError: If authentication fails
            ValidationError: If parameters are invalid
            ServerError: If server error occurs
            NetworkError: If network error occurs

        Example:
            >>> # Get all pending events
            >>> for event in client.get_inbox("conn_abc123"):
            ...     print(f"Event: {event.event_id}")
            ...     print(f"Data: {event.event_data}")
            ...
            >>> # Get delivered events with custom limit
            >>> for event in client.get_inbox("conn_abc123", status="delivered", limit=50):
            ...     process_event(event)
        """
        offset = 0
        has_more = True

        while has_more:
            url = f"{self.base_url}/inbox"

            # Build query parameters
            params = {
                "connection_id": connection_id,
                "limit": min(limit, 100),  # API max is 100
                "offset": offset,
            }

            if status and status != "all":
                params["status"] = status

            try:
                response = self.session.get(
                    url,
                    params=params,
                    headers=self._build_headers(),
                    timeout=self.timeout,
                )

                response_data = self._handle_response(response)
                inbox_response = InboxResponse(**response_data)

                # Yield each event
                for event in inbox_response.events:
                    yield event

                # Check if there are more events
                has_more = inbox_response.has_more
                offset += len(inbox_response.events)

                # Stop if we've reached the limit
                if len(inbox_response.events) == 0:
                    break

            except requests.exceptions.Timeout as e:
                raise NetworkError(f"Request timeout: {e}")
            except requests.exceptions.ConnectionError as e:
                raise NetworkError(f"Connection error: {e}")
            except requests.exceptions.RequestException as e:
                raise NetworkError(f"Network error: {e}")

    def acknowledge_event(self, event_id: str, connection_id: str) -> bool:
        """
        Acknowledge a single event as delivered.

        This is a convenience method that wraps acknowledge_events for single events.

        Args:
            event_id: Event ID to acknowledge
            connection_id: Connection ID for the event

        Returns:
            True if acknowledged successfully

        Raises:
            NotFoundError: If event not found
            AuthenticationError: If authentication fails
            ServerError: If server error occurs
            NetworkError: If network error occurs

        Example:
            >>> success = client.acknowledge_event("evt_xyz789", "conn_abc123")
            >>> if success:
            ...     print("Event acknowledged")
        """
        result = self.acknowledge_events([event_id])
        return result.acknowledged > 0 and event_id not in result.failed

    def acknowledge_events(self, event_ids: List[str]) -> AcknowledgeResponse:
        """
        Acknowledge multiple events as delivered.

        Args:
            event_ids: List of event IDs to acknowledge (max 100)

        Returns:
            AcknowledgeResponse with acknowledgment results

        Raises:
            ValidationError: If event_ids is invalid
            AuthenticationError: If authentication fails
            ServerError: If server error occurs
            NetworkError: If network error occurs

        Example:
            >>> result = client.acknowledge_events([
            ...     "evt_xyz789",
            ...     "evt_abc123",
            ...     "evt_def456"
            ... ])
            >>> print(f"Acknowledged: {result.acknowledged}")
            >>> print(f"Failed: {result.failed}")
        """
        url = f"{self.base_url}/inbox/ack"

        if not event_ids:
            raise ValidationError("event_ids cannot be empty")

        if len(event_ids) > 100:
            raise ValidationError("Cannot acknowledge more than 100 events at once")

        payload = {"event_ids": event_ids}
        payload_str = json.dumps(payload)

        headers = self._build_headers(
            include_signature=bool(self.hmac_secret),
            payload=payload_str,
        )

        try:
            response = self.session.post(
                url,
                data=payload_str,
                headers=headers,
                timeout=self.timeout,
            )

            response_data = self._handle_response(response)
            return AcknowledgeResponse(**response_data)

        except requests.exceptions.Timeout as e:
            raise NetworkError(f"Request timeout: {e}")
        except requests.exceptions.ConnectionError as e:
            raise NetworkError(f"Connection error: {e}")
        except requests.exceptions.RequestException as e:
            raise NetworkError(f"Network error: {e}")

    def get_event_details(self, event_id: str) -> EventDetails:
        """
        Get detailed information about a specific event.

        Args:
            event_id: Event ID to retrieve

        Returns:
            EventDetails object with full event information

        Raises:
            NotFoundError: If event not found
            AuthenticationError: If authentication fails
            ServerError: If server error occurs
            NetworkError: If network error occurs

        Example:
            >>> event = client.get_event_details("evt_xyz789")
            >>> print(f"Status: {event.status}")
            >>> print(f"Created: {event.created_at}")
            >>> print(f"Data: {event.event_data}")
        """
        url = f"{self.base_url}/events/{event_id}"

        try:
            response = self.session.get(
                url,
                headers=self._build_headers(),
                timeout=self.timeout,
            )

            response_data = self._handle_response(response)
            return EventDetails(**response_data)

        except requests.exceptions.Timeout as e:
            raise NetworkError(f"Request timeout: {e}")
        except requests.exceptions.ConnectionError as e:
            raise NetworkError(f"Connection error: {e}")
        except requests.exceptions.RequestException as e:
            raise NetworkError(f"Network error: {e}")

    def close(self):
        """Close the HTTP session."""
        self.session.close()

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
