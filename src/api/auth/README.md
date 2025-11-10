# Authentication Middleware

This module provides secure authentication mechanisms for the Zapier Triggers API, implementing both API key and HMAC signature verification.

## Overview

The authentication middleware provides three levels of security:

1. **API Key Authentication** (`verify_api_key`) - Basic identity verification
2. **HMAC Signature Verification** (`verify_hmac_signature`) - Request integrity validation
3. **Combined Authentication** (`require_auth`) - Both API key and HMAC (recommended)

## Security Features

- **Constant-time comparison** - Prevents timing attacks
- **Request integrity** - HMAC signatures detect tampering
- **Defense in depth** - Multiple layers of authentication
- **Proper error handling** - Clear, secure error messages
- **Configuration-based** - Secrets loaded from environment

## Configuration

Add these environment variables to your `.env` file:

```env
API_KEY=your-secret-api-key-here
HMAC_SECRET=your-shared-hmac-secret-here
```

## Usage

### Basic API Key Authentication

Use this for endpoints that need identity verification:

```python
from fastapi import Depends
from src.api.auth import verify_api_key

@app.get("/protected", dependencies=[Depends(verify_api_key)])
async def protected_endpoint():
    return {"message": "Access granted"}
```

### HMAC Signature Verification

Use this for endpoints that need to verify request integrity:

```python
from fastapi import Depends
from src.api.auth import verify_hmac_signature

@app.post("/webhook", dependencies=[Depends(verify_hmac_signature)])
async def webhook(data: dict):
    return {"message": "Signature verified"}
```

### Combined Authentication (Recommended)

Use this for sensitive endpoints that need both identity and integrity verification:

```python
from fastapi import Depends
from src.api.auth import require_auth

@app.post("/events", dependencies=[Depends(require_auth)])
async def create_event(event: dict):
    return {"status": "accepted"}

# Or access the authentication info
@app.post("/events")
async def create_event(event: dict, auth: dict = Depends(require_auth)):
    api_key = auth["api_key"]
    signature = auth["signature"]
    return {"status": "accepted"}
```

## Client Implementation

### Python Example

```python
import hmac
import hashlib
import json
import requests

def make_authenticated_request(url, api_key, hmac_secret, data):
    # Convert data to JSON bytes
    body = json.dumps(data).encode("utf-8")

    # Generate HMAC signature
    signature = hmac.new(
        hmac_secret.encode("utf-8"),
        body,
        hashlib.sha256
    ).hexdigest()

    # Make request with both auth headers
    headers = {
        "Content-Type": "application/json",
        "X-API-Key": api_key,
        "X-Signature": signature,
    }

    return requests.post(url, data=body, headers=headers)
```

### cURL Example

```bash
# 1. Calculate HMAC signature (using Python)
BODY='{"event":"user.created","user_id":"12345"}'
SIGNATURE=$(python3 -c "import hmac,hashlib,sys; print(hmac.new(b'your-secret', sys.argv[1].encode(), hashlib.sha256).hexdigest())" "$BODY")

# 2. Make authenticated request
curl -X POST http://localhost:8000/events \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-api-key" \
  -H "X-Signature: $SIGNATURE" \
  -d "$BODY"
```

### JavaScript Example

```javascript
const crypto = require('crypto');

async function makeAuthenticatedRequest(url, apiKey, hmacSecret, data) {
    // Convert data to JSON string
    const body = JSON.stringify(data);

    // Generate HMAC signature
    const signature = crypto
        .createHmac('sha256', hmacSecret)
        .update(body)
        .digest('hex');

    // Make request
    const response = await fetch(url, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-API-Key': apiKey,
            'X-Signature': signature,
        },
        body: body,
    });

    return response.json();
}
```

## HMAC Signature Format

The HMAC signature is calculated as follows:

```
HMAC-SHA256(shared_secret, request_body)
```

**Details:**
- **Algorithm**: HMAC-SHA256
- **Input**: Raw request body (bytes, exactly as sent)
- **Secret**: `HMAC_SECRET` environment variable
- **Output**: Hex-encoded digest (64 characters)

**Important Notes:**
1. The signature must be calculated from the **exact** request body
2. Any whitespace or character differences will invalidate the signature
3. The signature is case-insensitive (both uppercase and lowercase hex are accepted)
4. The signature must be provided in the `X-Signature` header

## HTTP Headers

| Header | Required | Description |
|--------|----------|-------------|
| `X-API-Key` | Yes (for API key auth) | Your API key |
| `X-Signature` | Yes (for HMAC auth) | HMAC-SHA256 signature (hex) |
| `Content-Type` | Yes | Must be `application/json` |

## Error Responses

### 401 Unauthorized

Returned when authentication credentials are missing or invalid:

```json
{
    "detail": "Missing API key. Please provide X-API-Key header."
}
```

```json
{
    "detail": "Invalid API key"
}
```

### 403 Forbidden

Returned when HMAC signature validation fails:

```json
{
    "detail": "Invalid HMAC signature. Request body may have been tampered with."
}
```

### 500 Internal Server Error

Returned when authentication is not properly configured:

```json
{
    "detail": "API authentication is not properly configured"
}
```

## Security Best Practices

1. **Store secrets securely**
   - Use environment variables or secrets manager
   - Never commit secrets to version control
   - Rotate keys regularly

2. **Use HTTPS in production**
   - Prevents man-in-the-middle attacks
   - Protects headers and body from interception

3. **Validate all inputs**
   - The middleware handles authentication
   - Still validate business logic inputs

4. **Monitor authentication failures**
   - Log failed authentication attempts
   - Set up alerts for suspicious patterns

5. **Implement rate limiting**
   - Prevent brute force attacks
   - Use API Gateway throttling

## Testing

Run the authentication middleware tests:

```bash
pytest tests/unit/test_auth_middleware.py -v
```

See `examples/auth_example.py` for more usage examples.

## Architecture

The authentication middleware integrates with:

- **FastAPI**: Dependency injection system
- **AWS Lambda Powertools**: Logging and metrics
- **API Gateway**: Rate limiting and throttling
- **DynamoDB**: Event storage (authenticated requests only)

## Troubleshooting

### Signature validation fails

**Problem**: `Invalid HMAC signature` error

**Solutions:**
1. Verify the HMAC_SECRET matches on both client and server
2. Ensure the request body is exactly the same when calculating the signature
3. Check that you're using the raw bytes, not a string representation
4. Verify Content-Type is `application/json`

### API key not working

**Problem**: `Invalid API key` error

**Solutions:**
1. Verify the API_KEY environment variable is set
2. Check that the key matches exactly (no extra spaces or newlines)
3. Ensure the X-API-Key header is being sent

### Configuration errors

**Problem**: `API authentication is not properly configured`

**Solutions:**
1. Verify `.env` file exists and is loaded
2. Check that API_KEY and HMAC_SECRET are set
3. Restart the application after updating environment variables

## References

- [HMAC (RFC 2104)](https://tools.ietf.org/html/rfc2104)
- [FastAPI Security](https://fastapi.tiangolo.com/tutorial/security/)
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
