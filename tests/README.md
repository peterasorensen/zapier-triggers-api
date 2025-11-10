# Zapier Triggers API - Test Suite

Comprehensive test suite for the Zapier Triggers API, including unit tests, integration tests, and end-to-end tests.

## Structure

```
tests/
├── conftest.py                           # Shared fixtures and configuration
├── unit/                                 # Unit tests
│   ├── test_models.py                   # Pydantic model validation tests
│   ├── test_storage_service.py          # DynamoDB service tests
│   ├── test_queue_service.py            # SQS service tests
│   └── test_auth.py                     # Authentication tests
├── integration/                          # Integration tests
│   ├── test_api.py                      # API endpoint tests
│   └── test_event_processor.py          # End-to-end pipeline tests
└── README.md                            # This file
```

## Setup

1. Install test dependencies:
```bash
pip install -r requirements-test.txt
```

2. Set up environment variables (optional, defaults are in conftest.py):
```bash
export AWS_REGION=us-east-1
export DYNAMODB_TABLE_NAME=test-events-table
export SQS_QUEUE_URL=https://sqs.us-east-1.amazonaws.com/123456789012/test-events-queue.fifo
```

## Running Tests

### Run all tests
```bash
pytest
```

### Run specific test categories
```bash
# Unit tests only
pytest -m unit

# Integration tests only
pytest -m integration

# AWS-related tests
pytest -m aws

# Exclude slow tests
pytest -m "not slow"
```

### Run specific test files
```bash
# Run model tests
pytest tests/unit/test_models.py

# Run API tests
pytest tests/integration/test_api.py
```

### Run with coverage
```bash
# Generate coverage report
pytest --cov=app --cov-report=html --cov-report=term

# View HTML coverage report
open htmlcov/index.html
```

### Run tests in parallel
```bash
# Use multiple CPU cores
pytest -n auto
```

### Run with verbose output
```bash
pytest -v -s
```

## Test Markers

Tests are organized using pytest markers:

- `@pytest.mark.unit` - Unit tests (isolated, fast)
- `@pytest.mark.integration` - Integration tests (may use external services)
- `@pytest.mark.aws` - Tests requiring AWS services (mocked with moto)
- `@pytest.mark.slow` - Long-running tests
- `@pytest.mark.asyncio` - Async tests

## Fixtures

Key fixtures available in `conftest.py`:

### AWS Mocks
- `dynamodb_client` - Mocked DynamoDB client
- `dynamodb_resource` - Mocked DynamoDB resource
- `dynamodb_table` - Pre-configured test DynamoDB table
- `sqs_client` - Mocked SQS client
- `sqs_queue` - Pre-configured test SQS FIFO queue
- `sqs_dlq` - Pre-configured test Dead Letter Queue

### Test Data
- `sample_event_payload` - Sample event data
- `sample_event_with_metadata` - Complete event with metadata
- `event_factory` - Factory for creating test events
- `valid_api_key` - Valid API key for testing
- `valid_hmac_secret` - Valid HMAC secret for testing

### API Testing
- `api_client` - FastAPI TestClient instance

## Writing Tests

### Unit Test Example
```python
import pytest

@pytest.mark.unit
def test_event_validation(sample_event_payload):
    """Test event payload validation."""
    # Test implementation
    assert sample_event_payload["event_type"] == "user.created"
```

### Integration Test Example
```python
import pytest

@pytest.mark.integration
@pytest.mark.asyncio
async def test_event_flow(dynamodb_table, sqs_queue, event_factory):
    """Test complete event processing flow."""
    # Test implementation
    event = event_factory.create_event()
    # ... test logic
```

### AWS Test Example
```python
import pytest

@pytest.mark.unit
@pytest.mark.aws
@pytest.mark.asyncio
async def test_dynamodb_operation(dynamodb_table):
    """Test DynamoDB operations with moto."""
    # Test implementation using mocked AWS services
```

## Best Practices

1. **Isolation**: Each test should be independent and not rely on other tests
2. **Fixtures**: Use fixtures for common setup and teardown
3. **Mocking**: Mock external dependencies using moto for AWS services
4. **Assertions**: Use clear, specific assertions
5. **Documentation**: Add docstrings to explain what each test verifies
6. **Coverage**: Aim for >80% code coverage
7. **Fast Tests**: Keep unit tests fast; mark slow tests with `@pytest.mark.slow`

## Continuous Integration

Tests are designed to run in CI/CD pipelines:

```yaml
# Example GitHub Actions workflow
- name: Run tests
  run: |
    pip install -r requirements-test.txt
    pytest --cov=app --cov-report=xml
```

## Coverage Goals

- **Overall**: >80% code coverage
- **Unit Tests**: >90% coverage for business logic
- **Integration Tests**: Cover all API endpoints and critical paths
- **Error Cases**: Test error handling and edge cases

## Troubleshooting

### Tests are slow
- Use `pytest -n auto` for parallel execution
- Check for tests that should be marked as `@pytest.mark.slow`
- Ensure fixtures are properly scoped

### AWS mocking issues
- Verify moto version compatibility
- Check that AWS credentials fixture is being used
- Ensure proper cleanup in fixtures

### Async test failures
- Check pytest-asyncio is installed
- Verify `asyncio_mode = auto` in pytest.ini
- Use `@pytest.mark.asyncio` decorator

## Additional Resources

- [pytest Documentation](https://docs.pytest.org/)
- [moto Documentation](https://docs.getmoto.org/)
- [FastAPI Testing](https://fastapi.tiangolo.com/tutorial/testing/)
- [pytest-asyncio](https://pytest-asyncio.readthedocs.io/)
