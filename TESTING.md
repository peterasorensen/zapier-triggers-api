# Testing Guide - Zapier Triggers API

This document provides comprehensive guidance on testing the Zapier Triggers API.

## Table of Contents

1. [Overview](#overview)
2. [Test Structure](#test-structure)
3. [Setup](#setup)
4. [Running Tests](#running-tests)
5. [Writing Tests](#writing-tests)
6. [Test Coverage](#test-coverage)
7. [CI/CD Integration](#cicd-integration)
8. [Best Practices](#best-practices)

## Overview

The test suite uses:
- **pytest** - Testing framework
- **pytest-asyncio** - Async test support
- **moto** - AWS service mocking
- **FastAPI TestClient** - API testing
- **pytest-cov** - Coverage reporting

### Test Categories

1. **Unit Tests** (`tests/unit/`)
   - Fast, isolated tests
   - Mock all external dependencies
   - Test individual components

2. **Integration Tests** (`tests/integration/`)
   - Test component interactions
   - Use mocked AWS services
   - Test API endpoints end-to-end

## Test Structure

```
tests/
├── conftest.py                    # Shared fixtures and configuration
├── unit/
│   ├── __init__.py
│   ├── test_models.py            # Pydantic model tests
│   ├── test_storage_service.py   # DynamoDB service tests
│   ├── test_queue_service.py     # SQS service tests
│   └── test_auth.py              # Authentication tests
├── integration/
│   ├── __init__.py
│   ├── test_api.py               # API endpoint tests
│   └── test_event_processor.py   # End-to-end pipeline tests
└── README.md
```

## Setup

### 1. Install Dependencies

```bash
# Install test dependencies
pip install -r requirements-test.txt

# Or using Make
make install-test
```

### 2. Environment Variables

Test environment variables are automatically configured in `conftest.py`:

```python
TEST_ENV_VARS = {
    "AWS_REGION": "us-east-1",
    "DYNAMODB_TABLE_NAME": "test-events-table",
    "SQS_QUEUE_URL": "...",
    "API_KEY_SECRET": "test-api-key-secret-12345",
    "HMAC_SECRET": "test-hmac-secret-67890",
}
```

You can override these by setting environment variables before running tests.

### 3. Create Logs Directory

```bash
mkdir -p tests/logs
```

## Running Tests

### Basic Commands

```bash
# Run all tests
pytest

# Run with verbose output
pytest -v

# Run specific test file
pytest tests/unit/test_models.py

# Run specific test
pytest tests/unit/test_models.py::TestEventModel::test_event_model_valid_data
```

### Using Make Commands

```bash
# Run all tests
make test

# Run unit tests only
make test-unit

# Run integration tests only
make test-integration

# Run with coverage
make test-cov

# Run fast tests (exclude slow)
make test-fast

# Run tests in parallel
make test-parallel
```

### Test Markers

```bash
# Run only unit tests
pytest -m unit

# Run only integration tests
pytest -m integration

# Run only AWS tests
pytest -m aws

# Exclude slow tests
pytest -m "not slow"

# Run async tests
pytest -m asyncio

# Combine markers
pytest -m "unit and not slow"
```

### Coverage Reports

```bash
# Generate HTML coverage report
pytest --cov=app --cov-report=html

# View coverage report
open htmlcov/index.html

# Generate terminal report
pytest --cov=app --cov-report=term-missing

# Fail if coverage below threshold
pytest --cov=app --cov-fail-under=80
```

## Writing Tests

### Test Template

```python
import pytest

@pytest.mark.unit  # or @pytest.mark.integration
class TestMyFeature:
    """Tests for MyFeature."""

    def test_basic_functionality(self, sample_fixture):
        """Test basic functionality."""
        # Arrange
        input_data = {"key": "value"}

        # Act
        result = my_function(input_data)

        # Assert
        assert result["status"] == "success"
```

### Async Test Template

```python
import pytest

@pytest.mark.asyncio
@pytest.mark.unit
async def test_async_function(dynamodb_table):
    """Test async function."""
    # Arrange
    data = {"test": "data"}

    # Act
    result = await async_function(data)

    # Assert
    assert result is not None
```

### Using Fixtures

```python
@pytest.mark.unit
def test_with_fixtures(
    dynamodb_table,
    sample_event_payload,
    event_factory
):
    """Test using multiple fixtures."""
    # Fixtures are automatically initialized
    event = event_factory.create_event(
        payload=sample_event_payload
    )

    # Use dynamodb_table
    # ... test logic
```

### Parametrized Tests

```python
@pytest.mark.unit
@pytest.mark.parametrize(
    "input_value,expected_output",
    [
        ("valid", True),
        ("invalid", False),
        ("", False),
        (None, False),
    ]
)
def test_validation(input_value, expected_output):
    """Test validation with multiple inputs."""
    result = validate(input_value)
    assert result == expected_output
```

### Mocking AWS Services

```python
@pytest.mark.unit
@pytest.mark.aws
@pytest.mark.asyncio
async def test_dynamodb_operation(dynamodb_table):
    """Test DynamoDB with moto mock."""
    from app.services.storage import StorageService

    # Use mocked DynamoDB
    storage = StorageService(table_name="test-events-table")

    # Perform operations
    result = await storage.create_event({"test": "data"})

    assert result is not None
```

### Testing API Endpoints

```python
@pytest.mark.integration
def test_post_event(api_client, valid_api_key):
    """Test POST /events endpoint."""
    headers = {"X-API-Key": valid_api_key}
    payload = {
        "connection_id": "conn_test",
        "event_type": "test.event",
        "payload": {"data": "test"}
    }

    response = api_client.post("/events", json=payload, headers=headers)

    assert response.status_code == 202
    assert "event_id" in response.json()
```

## Test Coverage

### Coverage Goals

- **Overall**: ≥80% code coverage
- **Critical Paths**: ≥90% coverage
- **Error Handling**: 100% coverage for error cases

### Checking Coverage

```bash
# Generate coverage report
make test-cov

# View HTML report
open htmlcov/index.html

# View terminal report
pytest --cov=app --cov-report=term-missing
```

### Coverage Configuration

Coverage is configured in `pytest.ini`:

```ini
[coverage:run]
source = app
omit = */tests/*, */venv/*

[coverage:report]
precision = 2
show_missing = true
```

## CI/CD Integration

### GitHub Actions

Tests run automatically on push/PR via `.github/workflows/test.yml`:

```yaml
- name: Run tests with coverage
  run: |
    pytest --cov=app --cov-report=xml --cov-fail-under=80
```

### Local CI Simulation

```bash
# Run all CI checks locally
make ci

# This runs:
# - Linting
# - Type checking
# - Tests with coverage
# - Security checks
```

## Best Practices

### 1. Test Naming

```python
# Good
def test_user_creation_with_valid_data():
    pass

def test_user_creation_fails_with_invalid_email():
    pass

# Bad
def test1():
    pass

def test_user():
    pass
```

### 2. Test Organization

- Group related tests in classes
- Use descriptive class names
- Add docstrings to tests

```python
class TestUserAuthentication:
    """Tests for user authentication flow."""

    def test_login_success(self):
        """Test successful login with valid credentials."""
        pass

    def test_login_failure_invalid_password(self):
        """Test login fails with invalid password."""
        pass
```

### 3. Arrange-Act-Assert Pattern

```python
def test_event_creation():
    """Test event creation."""
    # Arrange
    event_data = {"type": "test", "payload": {}}

    # Act
    event = create_event(event_data)

    # Assert
    assert event.id is not None
    assert event.type == "test"
```

### 4. Use Fixtures for Setup

```python
# Good - use fixture
def test_with_fixture(dynamodb_table):
    # Table is already set up
    pass

# Bad - manual setup in each test
def test_without_fixture():
    table = create_table()  # Repeated in every test
    pass
```

### 5. Test Error Cases

```python
def test_happy_path():
    """Test successful case."""
    result = function(valid_input)
    assert result.success is True

def test_error_case():
    """Test error handling."""
    with pytest.raises(ValidationError):
        function(invalid_input)
```

### 6. Keep Tests Fast

- Mock external dependencies
- Use appropriate fixtures scope
- Mark slow tests with `@pytest.mark.slow`

```python
@pytest.mark.slow
def test_long_running_operation():
    """Test that takes >1 second."""
    pass
```

### 7. Test Independence

Each test should be independent and not rely on other tests:

```python
# Good - independent
def test_create_user():
    user = create_user({"name": "Test"})
    assert user.name == "Test"

def test_update_user():
    user = create_user({"name": "Test"})  # Create own user
    updated = update_user(user.id, {"name": "Updated"})
    assert updated.name == "Updated"

# Bad - dependent
def test_create_user():
    global test_user
    test_user = create_user({"name": "Test"})

def test_update_user():
    # Depends on test_create_user
    updated = update_user(test_user.id, {"name": "Updated"})
```

### 8. Clear Assertions

```python
# Good - clear assertion
assert response.status_code == 200
assert "event_id" in response.json()
assert response.json()["status"] == "success"

# Bad - unclear assertion
assert response  # What are we checking?
assert len(data)  # Is this checking it's not empty?
```

### 9. Use Parametrize for Similar Tests

```python
# Good - parametrized
@pytest.mark.parametrize("status_code,expected", [
    (200, "success"),
    (201, "created"),
    (400, "error"),
    (500, "error"),
])
def test_status_handling(status_code, expected):
    result = handle_status(status_code)
    assert result == expected

# Bad - repetitive
def test_status_200():
    assert handle_status(200) == "success"

def test_status_201():
    assert handle_status(201) == "created"
# ... more repetitive tests
```

### 10. Document Complex Tests

```python
@pytest.mark.integration
async def test_complex_event_flow(dynamodb_table, sqs_queue):
    """
    Test complete event processing flow.

    Steps:
    1. Send event to SQS queue
    2. Process event from queue
    3. Verify event stored in DynamoDB
    4. Verify event status updated
    5. Verify event delivered to EventBridge
    """
    # Test implementation
```

## Troubleshooting

### Common Issues

1. **Tests fail with AWS credentials error**
   - Ensure `aws_credentials` fixture is being used
   - Check moto version compatibility

2. **Async tests not running**
   - Add `@pytest.mark.asyncio` decorator
   - Check `pytest-asyncio` is installed

3. **Fixtures not found**
   - Ensure `conftest.py` is in tests directory
   - Check fixture scope

4. **Import errors**
   - Add `__init__.py` files to test directories
   - Check Python path

### Debug Mode

```bash
# Run with print statements visible
pytest -v -s

# Run with debug logging
pytest -v --log-cli-level=DEBUG

# Drop into debugger on failure
pytest --pdb
```

## Additional Resources

- [pytest Documentation](https://docs.pytest.org/)
- [pytest-asyncio](https://pytest-asyncio.readthedocs.io/)
- [moto Documentation](https://docs.getmoto.org/)
- [FastAPI Testing](https://fastapi.tiangolo.com/tutorial/testing/)
- [Coverage.py](https://coverage.readthedocs.io/)
