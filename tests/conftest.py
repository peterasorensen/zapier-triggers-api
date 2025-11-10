"""
Pytest configuration and shared fixtures for Zapier Triggers API tests.

This module provides:
- AWS service mocks (DynamoDB, SQS) using moto
- FastAPI test client fixtures
- Mock environment variables
- Shared test data and utilities
"""

import os
from datetime import datetime, timezone
from typing import Generator
from unittest.mock import patch

import boto3
import pytest
from fastapi.testclient import TestClient
from moto import mock_aws


# Mock environment variables for testing
TEST_ENV_VARS = {
    "AWS_REGION": "us-east-1",
    "DYNAMODB_TABLE_NAME": "test-events-table",
    "SQS_QUEUE_URL": "https://sqs.us-east-1.amazonaws.com/123456789012/test-events-queue.fifo",
    "SQS_DLQ_URL": "https://sqs.us-east-1.amazonaws.com/123456789012/test-events-dlq.fifo",
    "API_KEY_SECRET": "test-api-key-secret-12345",
    "HMAC_SECRET": "test-hmac-secret-67890",
    "LOG_LEVEL": "DEBUG",
}


@pytest.fixture(scope="session", autouse=True)
def mock_env_vars():
    """Mock environment variables for all tests."""
    with patch.dict(os.environ, TEST_ENV_VARS, clear=False):
        yield TEST_ENV_VARS


@pytest.fixture(scope="function")
def aws_credentials():
    """Mocked AWS Credentials for moto."""
    os.environ["AWS_ACCESS_KEY_ID"] = "testing"
    os.environ["AWS_SECRET_ACCESS_KEY"] = "testing"
    os.environ["AWS_SECURITY_TOKEN"] = "testing"
    os.environ["AWS_SESSION_TOKEN"] = "testing"
    os.environ["AWS_DEFAULT_REGION"] = "us-east-1"


@pytest.fixture(scope="function")
def dynamodb_client(aws_credentials):
    """Create a mocked DynamoDB client."""
    with mock_aws():
        yield boto3.client("dynamodb", region_name="us-east-1")


@pytest.fixture(scope="function")
def dynamodb_resource(aws_credentials):
    """Create a mocked DynamoDB resource."""
    with mock_aws():
        yield boto3.resource("dynamodb", region_name="us-east-1")


@pytest.fixture(scope="function")
def sqs_client(aws_credentials):
    """Create a mocked SQS client."""
    with mock_aws():
        yield boto3.client("sqs", region_name="us-east-1")


@pytest.fixture(scope="function")
def dynamodb_table(dynamodb_resource):
    """Create a mocked DynamoDB events table."""
    with mock_aws():
        table = dynamodb_resource.create_table(
            TableName=TEST_ENV_VARS["DYNAMODB_TABLE_NAME"],
            KeySchema=[
                {"AttributeName": "connection_id", "KeyType": "HASH"},  # Partition key
                {"AttributeName": "event_id", "KeyType": "RANGE"},  # Sort key
            ],
            AttributeDefinitions=[
                {"AttributeName": "connection_id", "AttributeType": "S"},
                {"AttributeName": "event_id", "AttributeType": "S"},
                {"AttributeName": "status", "AttributeType": "S"},
                {"AttributeName": "created_at", "AttributeType": "S"},
            ],
            GlobalSecondaryIndexes=[
                {
                    "IndexName": "status-created_at-index",
                    "KeySchema": [
                        {"AttributeName": "status", "KeyType": "HASH"},
                        {"AttributeName": "created_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                    "ProvisionedThroughput": {
                        "ReadCapacityUnits": 5,
                        "WriteCapacityUnits": 5,
                    },
                }
            ],
            BillingMode="PAY_PER_REQUEST",
        )
        table.wait_until_exists()
        yield table


@pytest.fixture(scope="function")
def sqs_queue(sqs_client):
    """Create a mocked SQS FIFO queue."""
    with mock_aws():
        queue_url = sqs_client.create_queue(
            QueueName="test-events-queue.fifo",
            Attributes={
                "FifoQueue": "true",
                "ContentBasedDeduplication": "false",
                "MessageRetentionPeriod": "1209600",  # 14 days
                "VisibilityTimeout": "300",  # 5 minutes
            },
        )["QueueUrl"]
        yield queue_url


@pytest.fixture(scope="function")
def sqs_dlq(sqs_client):
    """Create a mocked SQS DLQ (Dead Letter Queue)."""
    with mock_aws():
        dlq_url = sqs_client.create_queue(
            QueueName="test-events-dlq.fifo",
            Attributes={
                "FifoQueue": "true",
                "ContentBasedDeduplication": "false",
            },
        )["QueueUrl"]
        yield dlq_url


@pytest.fixture(scope="function")
def api_client():
    """Create a FastAPI test client.

    Note: This assumes the FastAPI app is defined in app.main module.
    Adjust the import path as needed based on your project structure.
    """
    # This will be implemented once the main FastAPI app exists
    # from app.main import app
    # return TestClient(app)
    pass


# Shared test data
@pytest.fixture
def sample_event_payload():
    """Sample event payload for testing."""
    return {
        "event_type": "user.created",
        "timestamp": "2025-11-10T12:00:00Z",
        "data": {
            "user_id": "usr_123456",
            "email": "test@example.com",
            "name": "Test User",
            "plan": "premium",
        },
    }


@pytest.fixture
def sample_event_with_metadata():
    """Sample event with full metadata."""
    return {
        "event_id": "evt_abc123",
        "connection_id": "conn_xyz789",
        "idempotency_key": "idem_unique_key_1",
        "event_type": "order.completed",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "payload": {
            "order_id": "ord_999",
            "total": 99.99,
            "currency": "USD",
            "items": [
                {"sku": "ITEM-001", "quantity": 2, "price": 49.99}
            ],
        },
        "status": "pending",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


@pytest.fixture
def valid_api_key():
    """Valid API key for testing."""
    return TEST_ENV_VARS["API_KEY_SECRET"]


@pytest.fixture
def invalid_api_key():
    """Invalid API key for testing."""
    return "invalid-api-key-wrong"


@pytest.fixture
def valid_hmac_secret():
    """Valid HMAC secret for testing."""
    return TEST_ENV_VARS["HMAC_SECRET"]


@pytest.fixture
def sample_connection_ids():
    """Sample connection IDs for testing."""
    return [
        "conn_test_001",
        "conn_test_002",
        "conn_test_003",
    ]


@pytest.fixture
def sample_event_ids():
    """Sample event IDs for testing."""
    return [
        "evt_test_001",
        "evt_test_002",
        "evt_test_003",
    ]


# Helper utilities
class EventFactory:
    """Factory class for creating test events."""

    @staticmethod
    def create_event(
        event_id: str = "evt_default",
        connection_id: str = "conn_default",
        event_type: str = "test.event",
        status: str = "pending",
        payload: dict = None,
    ) -> dict:
        """Create a test event with default or custom values."""
        if payload is None:
            payload = {"test": "data"}

        now = datetime.now(timezone.utc).isoformat()
        return {
            "event_id": event_id,
            "connection_id": connection_id,
            "event_type": event_type,
            "status": status,
            "payload": payload,
            "created_at": now,
            "updated_at": now,
        }

    @staticmethod
    def create_batch_events(count: int, connection_id: str = "conn_batch") -> list[dict]:
        """Create a batch of test events."""
        return [
            EventFactory.create_event(
                event_id=f"evt_batch_{i:03d}",
                connection_id=connection_id,
                event_type=f"batch.event.{i}",
            )
            for i in range(count)
        ]


@pytest.fixture
def event_factory():
    """Provide EventFactory for tests."""
    return EventFactory


# Pytest markers
def pytest_configure(config):
    """Register custom pytest markers."""
    config.addinivalue_line(
        "markers", "unit: mark test as a unit test"
    )
    config.addinivalue_line(
        "markers", "integration: mark test as an integration test"
    )
    config.addinivalue_line(
        "markers", "slow: mark test as slow running"
    )
    config.addinivalue_line(
        "markers", "aws: mark test as requiring AWS services (mocked)"
    )
