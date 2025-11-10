"""
Example demonstrating authentication middleware usage.

This script shows how to:
1. Generate HMAC signatures for requests
2. Make authenticated API calls with both API key and HMAC signature
3. Handle authentication errors
"""

import hmac
import hashlib
import json
import requests


def generate_hmac_signature(secret: str, body: bytes) -> str:
    """
    Generate HMAC-SHA256 signature for request body.

    Args:
        secret: Shared secret key
        body: Request body as bytes

    Returns:
        Hex-encoded HMAC signature
    """
    signature = hmac.new(
        secret.encode("utf-8"),
        body,
        hashlib.sha256
    ).hexdigest()
    return signature


def make_authenticated_request(
    url: str,
    api_key: str,
    hmac_secret: str,
    data: dict
) -> requests.Response:
    """
    Make an authenticated POST request with API key and HMAC signature.

    Args:
        url: API endpoint URL
        api_key: API key for authentication
        hmac_secret: Shared secret for HMAC signature
        data: Request payload (will be JSON-encoded)

    Returns:
        Response object from the API
    """
    # Convert data to JSON bytes
    body = json.dumps(data).encode("utf-8")

    # Generate HMAC signature
    signature = generate_hmac_signature(hmac_secret, body)

    # Prepare headers
    headers = {
        "Content-Type": "application/json",
        "X-API-Key": api_key,
        "X-Signature": signature,
    }

    # Make the request
    response = requests.post(url, data=body, headers=headers)
    return response


def example_usage():
    """Example of using the authentication middleware."""

    # Configuration (in production, load from environment variables)
    API_URL = "http://localhost:8000/events"
    API_KEY = "your-api-key-here"
    HMAC_SECRET = "your-hmac-secret-here"

    # Example event data
    event_data = {
        "event": "user.created",
        "data": {
            "user_id": "12345",
            "email": "user@example.com",
            "created_at": "2025-11-10T12:00:00Z"
        }
    }

    print("Example 1: Making authenticated request")
    print("-" * 50)

    try:
        response = make_authenticated_request(
            url=API_URL,
            api_key=API_KEY,
            hmac_secret=HMAC_SECRET,
            data=event_data
        )

        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.json()}")

    except requests.exceptions.RequestException as e:
        print(f"Request failed: {e}")

    print("\n")

    # Example 2: Demonstrate signature calculation
    print("Example 2: Manual signature calculation")
    print("-" * 50)

    body = json.dumps(event_data).encode("utf-8")
    signature = generate_hmac_signature(HMAC_SECRET, body)

    print(f"Request Body: {body.decode('utf-8')}")
    print(f"HMAC Secret: {HMAC_SECRET}")
    print(f"Generated Signature: {signature}")

    print("\n")

    # Example 3: Show different signatures for different bodies
    print("Example 3: Different bodies produce different signatures")
    print("-" * 50)

    bodies = [
        b'{"event": "user.created"}',
        b'{"event": "user.updated"}',
        b'{"event": "user.deleted"}',
    ]

    for body in bodies:
        sig = generate_hmac_signature(HMAC_SECRET, body)
        print(f"Body: {body.decode('utf-8'):<30} Signature: {sig[:16]}...")


def example_curl_commands():
    """Generate example curl commands for testing."""

    API_KEY = "your-api-key-here"
    HMAC_SECRET = "your-hmac-secret-here"
    event_data = {"event": "user.created", "user_id": "12345"}

    body = json.dumps(event_data).encode("utf-8")
    signature = generate_hmac_signature(HMAC_SECRET, body)

    print("\nExample curl command:")
    print("-" * 50)
    print(f"""
curl -X POST http://localhost:8000/events \\
  -H "Content-Type: application/json" \\
  -H "X-API-Key: {API_KEY}" \\
  -H "X-Signature: {signature}" \\
  -d '{json.dumps(event_data)}'
""")


if __name__ == "__main__":
    print("Authentication Middleware Examples")
    print("=" * 50)
    print()

    # Show basic usage
    example_usage()

    # Show curl examples
    example_curl_commands()

    print("\nNotes:")
    print("-" * 50)
    print("1. The HMAC signature must be calculated from the EXACT request body")
    print("2. Any modification to the body will invalidate the signature")
    print("3. Both X-API-Key and X-Signature headers are required")
    print("4. Use constant-time comparison to prevent timing attacks")
    print("5. Store API keys and secrets securely (e.g., environment variables)")
