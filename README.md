# Zapier Triggers API

A unified RESTful API for real-time, event-driven automation on the Zapier platform. This API provides a reliable, developer-friendly interface for any system to send events into Zapier, enabling agentic workflows and real-time automation.

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [Quick Start](#quick-start)
- [Local Development](#local-development)
- [Deployment](#deployment)
- [API Documentation](#api-documentation)
- [Authentication](#authentication)
- [Testing](#testing)
- [Environment Variables](#environment-variables)
- [Project Structure](#project-structure)
- [Contributing](#contributing)

## Overview

The Zapier Triggers API enables external systems to send events that trigger Zapier workflows (Zaps) in real-time. Built on AWS serverless infrastructure, it provides:

- **Low-latency event ingestion** (target < 100ms)
- **Durable queueing** with retry mechanisms and dead-letter queues
- **Idempotent operations** to prevent duplicate event processing
- **Secure authentication** using API keys
- **Comprehensive observability** with CloudWatch metrics, logs, and traces

### Event Flow
1. **External app** sends event → `POST /events` → Event stored with `status=pending`
2. **Zapier** polls → `GET /inbox?connection_id=...&status=pending` → Gets pending events
3. **Zapier** runs Zap with event data
4. **Zapier** acknowledges → `POST /ack` → Event marked `status=delivered`

### Key Concepts
- **connection_id**: Unique identifier for a specific integration (e.g., `conn_shopify_store_123`, `conn_stripe_account_456`). Events are grouped by connection.
- **event_id**: Random UUID generated for each event (e.g., `8f51bfc6-fcb7-4b8e-9f93-793d3ec999ca`)

### Architecture Highlights

- **API Layer**: FastAPI application running on AWS Lambda via Mangum
- **Queueing**: Amazon SQS FIFO queues for reliable, ordered event processing
- **Storage**: DynamoDB for event persistence and status tracking
- **Authentication**: API key + HMAC-SHA256 signature verification
- **Monitoring**: AWS Lambda Powertools for structured logging, metrics, and tracing

## Features

- Event ingestion with automatic validation and acknowledgment
- Idempotency support via `Idempotency-Key` header
- Event status tracking (pending, delivered, dead)
- Health check endpoints for monitoring
- Comprehensive error handling and validation
- Rate limiting and throttling protection
- CloudWatch integration for metrics and alarms
- DynamoDB Streams for event processing
- Dead Letter Queue (DLQ) for failed events

## Architecture

```
┌─────────────┐      ┌──────────────┐      ┌─────────────┐
│   Client    │─────▶│  API Gateway │─────▶│   Lambda    │
│             │      │  (HTTP API)  │      │  (FastAPI)  │
└─────────────┘      └──────────────┘      └──────┬──────┘
                                                   │
                                                   ▼
                                            ┌─────────────┐
                                            │  SQS FIFO   │
                                            │   Queue     │
                                            └──────┬──────┘
                                                   │
                     ┌─────────────────────────────┼─────────────────────┐
                     ▼                             ▼                     ▼
              ┌─────────────┐             ┌─────────────┐      ┌─────────────┐
              │  DynamoDB   │             │   Lambda    │      │  SQS DLQ    │
              │   Table     │             │  Processor  │      │             │
              └─────────────┘             └─────────────┘      └─────────────┘
```

**Flow:**
1. Client sends event to `POST /events`
2. API validates request and returns `202 Accepted`
3. Event is queued to SQS FIFO with deduplication
4. Lambda processor consumes from SQS
5. Event is persisted to DynamoDB
6. Event is delivered to registered webhooks
7. Failed events go to DLQ after retries

For detailed architecture information, see [ARCHITECTURE.md](./ARCHITECTURE.md).

## Quick Start

### Prerequisites

- Python 3.11 or higher
- AWS account (for deployment)
- AWS CLI configured
- Node.js 18+ (for AWS CDK)

### Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd zapier-triggers-api
```

2. Create and activate a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
pip install -r requirements-dev.txt  # For development
```

4. Set up environment variables:
```bash
cp .env.example .env
# Edit .env with your configuration
```

### Run Locally with LocalStack

LocalStack allows you to test AWS services locally without deploying to AWS.

1. Install LocalStack:
```bash
pip install localstack
```

2. Start LocalStack:
```bash
localstack start -d
```

3. Create local AWS resources:
```bash
# Create DynamoDB table
aws dynamodb create-table \
  --table-name zapier-triggers-events-dev \
  --attribute-definitions \
    AttributeName=connection_id,AttributeType=S \
    AttributeName=event_id,AttributeType=S \
    AttributeName=status,AttributeType=S \
    AttributeName=created_at,AttributeType=S \
  --key-schema \
    AttributeName=connection_id,KeyType=HASH \
    AttributeName=event_id,KeyType=RANGE \
  --global-secondary-indexes \
    'IndexName=status-timestamp-index,KeySchema=[{AttributeName=status,KeyType=HASH},{AttributeName=created_at,KeyType=RANGE}],Projection={ProjectionType=ALL}' \
  --billing-mode PAY_PER_REQUEST \
  --endpoint-url http://localhost:4566

# Create SQS queue
aws sqs create-queue \
  --queue-name zapier-triggers-events.fifo \
  --attributes FifoQueue=true \
  --endpoint-url http://localhost:4566
```

4. Run the API locally:
```bash
# Set LocalStack endpoint
export AWS_ENDPOINT_URL=http://localhost:4566
export DYNAMODB_TABLE_NAME=zapier-triggers-events-dev
export SQS_QUEUE_URL=http://localhost:4566/000000000000/zapier-triggers-events.fifo
export API_KEY=dev-api-key-12345678901234567890
export HMAC_SECRET=dev-hmac-secret-67890

# Start the FastAPI server
uvicorn src.api.main:app --reload --port 8000
```

5. Test the API:
```bash
curl http://localhost:8000/health
```

## Local Development

### Development Setup

1. Install development dependencies:
```bash
pip install -r requirements-dev.txt
```

2. Set up pre-commit hooks (optional):
```bash
pre-commit install
```

3. Run code formatting:
```bash
# Format with black
black src/ tests/

# Lint with ruff
ruff check src/ tests/

# Type check with mypy
mypy src/
```

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src --cov-report=html

# Run specific test markers
pytest -m unit          # Unit tests only
pytest -m integration   # Integration tests only
pytest -m "not slow"    # Skip slow tests

# Run with verbose output
pytest -v
```

### Interactive API Documentation

Once the server is running, you can access:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **OpenAPI JSON**: http://localhost:8000/openapi.json

## Deployment

The application uses AWS CDK (Cloud Development Kit) for infrastructure as code.

### Prerequisites

1. Install AWS CDK:
```bash
npm install -g aws-cdk
```

2. Bootstrap your AWS account (first time only):
```bash
cdk bootstrap aws://ACCOUNT-ID/REGION
```

### Deploy to AWS

1. Install CDK dependencies:
```bash
pip install -r requirements.txt
```

2. Configure environment:
```bash
export ENVIRONMENT=dev  # or staging, prod
export AWS_REGION=us-east-1
export API_KEY=your-secure-api-key-here
export HMAC_SECRET=your-secure-hmac-secret-here
```

3. Deploy the stack:
```bash
cdk deploy --all
```

4. Note the outputs:
```
Outputs:
TriggerApiStack.ApiEndpoint = https://xxxxx.execute-api.us-east-1.amazonaws.com
TriggerApiStack.TableName = zapier-triggers-events-dev
TriggerApiStack.QueueUrl = https://sqs.us-east-1.amazonaws.com/xxxxx/zapier-triggers-events.fifo
```

For detailed deployment instructions, see [DEPLOYMENT.md](./DEPLOYMENT.md).

## API Documentation

Complete API documentation is available in multiple formats:

### Interactive Documentation

- **API Reference (HTML)**: [docs/api-reference.html](./docs/api-reference.html) - Beautiful, interactive API documentation with code examples
- **Swagger UI**: http://localhost:8000/docs (when running locally)
- **ReDoc**: http://localhost:8000/redoc (when running locally)

### Machine-Readable Specification

- **OpenAPI 3.0 Spec**: [openapi.json](./openapi.json) - Complete OpenAPI 3.0 specification for programmatic access
- Validate, generate clients, and import into tools like Postman or Insomnia

### Code Examples & Guides

- **API Examples**: [API_EXAMPLES.md](./API_EXAMPLES.md) - Comprehensive code examples in Python, JavaScript, and cURL
- **Postman Collection**: [Zapier-Triggers-API.postman_collection.json](./Zapier-Triggers-API.postman_collection.json)

### Base URL

- **Local**: `http://localhost:8000`
- **Production**: `https://api.zapier.com/v1/triggers` (example)

### Quick Reference

#### Endpoints

| Method | Endpoint | Description | Auth Required |
|--------|----------|-------------|---------------|
| `GET` | `/health` | Health check | No |
| `POST` | `/events` | Ingest event | Yes |
| `GET` | `/inbox` | List pending events | Yes |
| `POST` | `/ack` | Acknowledge events | Yes |

#### Example: Ingest Event

```bash
curl -X POST https://api.zapier.com/v1/triggers/events \
  -H "X-API-Key: your-api-key" \
  -H "X-Signature: <hmac-signature>" \
  -H "Idempotency-Key: user-created-12345-20251112" \
  -H "Content-Type: application/json" \
  -d '{
    "connection_id": "conn_abc123",
    "event_type": "user.created",
    "data": {
      "user_id": "12345",
      "email": "user@example.com",
      "name": "John Doe"
    }
  }'
```

For detailed endpoint documentation, authentication examples, and error handling, see the [API Reference](./docs/api-reference.html).

## Authentication

The API uses a dual authentication mechanism for enhanced security:

### 1. API Key Authentication

Provide your API key in the `Authorization` header:

```bash
Authorization: Bearer your-api-key-here
```

### 2. HMAC Signature Verification

Sign your request body using HMAC-SHA256 and include the signature in the `X-Signature` header.

**Python Example:**
```python
import hmac
import hashlib
import json
import requests

# Your credentials
api_key = "your-api-key-here"
hmac_secret = "your-hmac-secret-here"

# Request payload
payload = {
    "connection_id": "conn_abc123",
    "event_type": "user.created",
    "data": {"user_id": "12345"}
}

# Serialize payload
body = json.dumps(payload)

# Calculate HMAC signature
signature = hmac.new(
    hmac_secret.encode('utf-8'),
    body.encode('utf-8'),
    hashlib.sha256
).hexdigest()

# Make request
response = requests.post(
    'https://api.example.com/events',
    headers={
        'Authorization': f'Bearer {api_key}',
        'X-Signature': signature,
        'Content-Type': 'application/json'
    },
    data=body
)
```

**JavaScript Example:**
```javascript
const crypto = require('crypto');
const axios = require('axios');

const apiKey = 'your-api-key-here';
const hmacSecret = 'your-hmac-secret-here';

const payload = {
  connection_id: 'conn_abc123',
  event_type: 'user.created',
  data: { user_id: '12345' }
};

const body = JSON.stringify(payload);
const signature = crypto
  .createHmac('sha256', hmacSecret)
  .update(body)
  .digest('hex');

const response = await axios.post(
  'https://api.example.com/events',
  body,
  {
    headers: {
      'Authorization': `Bearer ${apiKey}`,
      'X-Signature': signature,
      'Content-Type': 'application/json'
    }
  }
);
```

### Idempotency

To prevent duplicate event processing, include an `Idempotency-Key` header:

```bash
Idempotency-Key: unique-request-id-12345
```

Requests with the same idempotency key will return the same response without creating duplicate events.

## Testing

### Get API Credentials
```bash
# Get API key from AWS Secrets Manager
aws secretsmanager get-secret-value \
  --secret-id zapier-triggers-api-key-dev \
  --query SecretString --output text
```

### Quick Test (curl)
```bash
# Health check
curl https://pcsr3qmse0.execute-api.us-east-1.amazonaws.com/health \
  -H "X-API-Key: YOUR_API_KEY"

# Send event
curl -X POST https://pcsr3qmse0.execute-api.us-east-1.amazonaws.com/events \
  -H "X-API-Key: YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: test-$(date +%s)" \
  -d '{"connection_id":"conn_test","event_type":"test","data":{"foo":"bar"}}'

# Check inbox
curl "https://pcsr3qmse0.execute-api.us-east-1.amazonaws.com/inbox?connection_id=conn_test&limit=10" \
  -H "X-API-Key: YOUR_API_KEY"

# Acknowledge event (mark as delivered)
curl -X POST https://pcsr3qmse0.execute-api.us-east-1.amazonaws.com/ack \
  -H "X-API-Key: YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"event_id":"YOUR_EVENT_ID","connection_id":"conn_test"}'
```

### Postman Testing
Import `Zapier-Triggers-API.postman_collection.json` into Postman. Collection includes:
- Health checks
- Event ingestion (with auto-generated idempotency keys)
- Inbox queries with pagination
- Event acknowledgments
- Load testing scenarios

### Load Testing
```bash
# Install dependencies
pip install requests boto3

# Burst test (1000 requests, 50 concurrent)
python load_test.py --mode burst --requests 1000 --concurrent 50

# Sustained load (100 req/s for 5 minutes)
python load_test.py --mode sustained --duration 300 --rps 100

# Monitor in real-time
python monitor.py --duration 300
```

### Unit Tests (Local)
```bash
# All tests
pytest

# With coverage
pytest --cov=src --cov-report=html

# Specific types
pytest -m unit        # Unit tests only
pytest -m integration # Integration tests only
pytest -m aws         # AWS service tests
```

### Check Logs
```bash
# API Lambda logs
aws logs tail /aws/lambda/zapier-triggers-api-dev-api --follow

# Processor Lambda logs
aws logs tail /aws/lambda/zapier-triggers-event-processor-dev --follow

# Check DLQ
aws sqs get-queue-attributes \
  --queue-url $(aws sqs list-queues --query 'QueueUrls[?contains(@, `dlq`)] | [0]' --output text) \
  --attribute-names ApproximateNumberOfMessages
```

## Environment Variables

### Required Variables

| Variable | Description | Example |
|----------|-------------|---------|
| `AWS_REGION` | AWS region for services | `us-east-1` |
| `DYNAMODB_TABLE_NAME` | DynamoDB table name | `zapier-triggers-events-dev` |
| `SQS_QUEUE_URL` | SQS queue URL | `https://sqs.us-east-1.amazonaws.com/123/queue.fifo` |
| `API_KEY` | API key for authentication | `sk_live_abc123...` |
| `HMAC_SECRET` | Shared secret for HMAC signatures | `whsec_xyz789...` |

### Optional Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `SQS_DLQ_URL` | Dead Letter Queue URL | (none) |
| `API_GATEWAY_STAGE` | Deployment stage | `dev` |
| `LOG_LEVEL` | Logging level | `INFO` |
| `CORS_ORIGINS` | Allowed CORS origins | `*` |
| `JWT_SECRET_KEY` | JWT signing secret | (none) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | JWT expiration time | `30` |

### Local Development

For local development with LocalStack:

```bash
export AWS_ENDPOINT_URL=http://localhost:4566
export AWS_ACCESS_KEY_ID=test
export AWS_SECRET_ACCESS_KEY=test
export DYNAMODB_TABLE_NAME=zapier-triggers-events-dev
export SQS_QUEUE_URL=http://localhost:4566/000000000000/zapier-triggers-events.fifo
export API_KEY=dev-api-key-12345678901234567890
export HMAC_SECRET=dev-hmac-secret-67890
```

## Project Structure

```
zapier-triggers-api/
├── src/
│   ├── api/
│   │   ├── main.py              # FastAPI application
│   │   ├── auth/
│   │   │   └── middleware.py    # Authentication middleware
│   │   ├── models/
│   │   │   ├── events.py        # Event data models
│   │   │   └── responses.py     # Response models
│   │   └── routes/
│   │       ├── events.py        # Event ingestion endpoints
│   │       └── health.py        # Health check endpoint
│   ├── core/
│   │   ├── config.py            # Configuration settings
│   │   └── exceptions.py        # Custom exceptions
│   ├── services/
│   │   └── storage_service.py   # DynamoDB service
│   ├── lambda_handlers/
│   │   └── api_handler.py       # Lambda entry point
│   └── models/
│       └── event.py             # Domain models
├── infrastructure/
│   └── stacks/
│       └── storage_stack.py     # CDK stack for DynamoDB
├── tests/
│   ├── conftest.py              # Pytest fixtures
│   └── test_*.py                # Test files
├── cdk.json                     # CDK configuration
├── pyproject.toml               # Project configuration
├── requirements.txt             # Production dependencies
├── requirements-dev.txt         # Development dependencies
├── README.md                    # This file
├── API_EXAMPLES.md              # Detailed API examples
├── DEPLOYMENT.md                # Deployment guide
├── ARCHITECTURE.md              # Architecture documentation
└── PRD.md                       # Product requirements
```

### Key Components

- **src/api/main.py**: FastAPI application with routers, middleware, and exception handlers
- **src/api/auth/middleware.py**: API key and HMAC authentication
- **src/api/routes/**: API endpoint implementations
- **src/core/config.py**: Environment-based configuration management
- **infrastructure/**: AWS CDK infrastructure definitions
- **tests/**: Unit and integration tests with mocked AWS services

## Contributing

### Development Workflow

1. Create a feature branch:
```bash
git checkout -b feature/your-feature-name
```

2. Make your changes and add tests

3. Run code quality checks:
```bash
# Format code
black src/ tests/

# Lint code
ruff check src/ tests/

# Type check
mypy src/

# Run tests
pytest
```

4. Commit your changes:
```bash
git add .
git commit -m "feat: add your feature description"
```

5. Push and create a pull request:
```bash
git push origin feature/your-feature-name
```

### Code Style

- Follow PEP 8 guidelines
- Use type hints for all function signatures
- Maximum line length: 100 characters
- Use `black` for code formatting
- Use `ruff` for linting
- Write docstrings for all public functions and classes

### Commit Message Format

Follow conventional commits:
- `feat:` - New feature
- `fix:` - Bug fix
- `docs:` - Documentation changes
- `test:` - Test additions or changes
- `refactor:` - Code refactoring
- `chore:` - Maintenance tasks

### Pull Request Guidelines

- Include a clear description of changes
- Add tests for new features
- Update documentation as needed
- Ensure all tests pass
- Request review from maintainers

## License

Copyright (c) 2025 Zapier. All rights reserved.

## Support

For issues, questions, or contributions:
- Create an issue: [GitHub Issues](<repository-url>/issues)
- Documentation: [Wiki](<repository-url>/wiki)
- Email: support@zapier.com

## Resources

- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [AWS Lambda Powertools](https://docs.powertools.aws.dev/lambda/python/)
- [AWS CDK Documentation](https://docs.aws.amazon.com/cdk/)
- [LocalStack Documentation](https://docs.localstack.cloud/)
- [Zapier Platform Documentation](https://platform.zapier.com/)
