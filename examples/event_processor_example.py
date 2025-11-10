"""
Example usage of the EventProcessor service.

This script demonstrates how to use the EventProcessor to consume
and process events from SQS in different scenarios.
"""

import asyncio
import json
from datetime import datetime

# Mock imports for demonstration (in production these would be real AWS services)
from unittest.mock import MagicMock, AsyncMock

# Actual imports
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from services.storage_service import StorageService
from services.event_processor import EventProcessor
from models.event import Event, EventStatus


async def example_basic_usage():
    """Example 1: Basic event processing."""
    print("\n=== Example 1: Basic Event Processing ===\n")

    # Initialize services
    storage_service = StorageService(table_name="events")
    event_processor = EventProcessor(storage_service)

    # Simulate an SQS message
    sqs_message = {
        "messageId": "abc-123-def-456",
        "body": json.dumps({
            "connection_id": "zapier-connection-789",
            "event_id": "user-created-001",
            "idempotency_key": "zapier-connection-789:user-created-001",
            "payload": {
                "event_type": "user.created",
                "user_id": "usr_987654",
                "email": "newuser@example.com",
                "created_at": datetime.utcnow().isoformat(),
                "metadata": {
                    "source": "web_signup",
                    "ip_address": "192.0.2.1"
                }
            }
        }),
        "attributes": {
            "ApproximateReceiveCount": "1",
            "SentTimestamp": "1699620000000"
        },
        "messageAttributes": {}
    }

    try:
        # Process the event
        await event_processor.process_event(sqs_message)
        print("✓ Event processed successfully!")

    except Exception as e:
        print(f"✗ Error processing event: {e}")


async def example_batch_processing():
    """Example 2: Batch processing with mixed results."""
    print("\n=== Example 2: Batch Processing ===\n")

    storage_service = StorageService(table_name="events")
    event_processor = EventProcessor(storage_service)

    # Create a batch of messages
    messages = [
        # Valid message 1
        {
            "messageId": "msg-001",
            "body": json.dumps({
                "connection_id": "conn-001",
                "event_id": "evt-001",
                "payload": {"action": "order.placed", "order_id": "ORD-123"}
            }),
            "attributes": {"ApproximateReceiveCount": "1"}
        },
        # Valid message 2
        {
            "messageId": "msg-002",
            "body": json.dumps({
                "connection_id": "conn-001",
                "event_id": "evt-002",
                "payload": {"action": "order.shipped", "order_id": "ORD-123"}
            }),
            "attributes": {"ApproximateReceiveCount": "1"}
        },
        # Invalid message (missing required fields)
        {
            "messageId": "msg-003",
            "body": json.dumps({
                "connection_id": "conn-001"
                # Missing event_id and payload
            }),
            "attributes": {"ApproximateReceiveCount": "1"}
        },
        # Valid message 3
        {
            "messageId": "msg-004",
            "body": json.dumps({
                "connection_id": "conn-002",
                "event_id": "evt-003",
                "payload": {"action": "user.login", "user_id": "USR-456"}
            }),
            "attributes": {"ApproximateReceiveCount": "1"}
        },
    ]

    # Process batch
    result = await event_processor.process_batch(messages)

    print(f"Total messages: {len(messages)}")
    print(f"Successful: {len(result['successful'])} - {result['successful']}")
    print(f"Failed: {len(result['failed'])} - {result['failed']}")


async def example_retry_scenario():
    """Example 3: Handling retries and max retries."""
    print("\n=== Example 3: Retry Handling ===\n")

    storage_service = StorageService(table_name="events")
    event_processor = EventProcessor(storage_service)

    # Simulate a message that's been retried multiple times
    retry_scenarios = [
        ("First attempt", 1),
        ("Second attempt (retry)", 2),
        ("Third attempt (retry)", 3),
        ("Fourth attempt (retry)", 4),
        ("Fifth attempt (retry)", 5),
        ("Sixth attempt (exceeds max, moves to DLQ)", 6),
    ]

    for scenario_name, receive_count in retry_scenarios:
        print(f"\n{scenario_name} (Receive count: {receive_count}):")

        message = {
            "messageId": f"retry-msg-{receive_count}",
            "body": json.dumps({
                "connection_id": "conn-retry",
                "event_id": "evt-retry-001",
                "payload": {"action": "test.retry", "attempt": receive_count}
            }),
            "attributes": {
                "ApproximateReceiveCount": str(receive_count)
            }
        }

        try:
            await event_processor.process_event(message)

            if receive_count < event_processor.max_retries:
                print("  → Processing will be retried if failed")
            else:
                print("  → Max retries would be exceeded, event marked as DEAD")

        except Exception as e:
            print(f"  → Error: {e}")


async def example_duplicate_detection():
    """Example 4: Idempotency and duplicate detection."""
    print("\n=== Example 4: Duplicate Detection ===\n")

    storage_service = StorageService(table_name="events")
    event_processor = EventProcessor(storage_service)

    # Same event sent twice (simulating retry or duplicate send)
    message = {
        "messageId": "dup-msg-001",
        "body": json.dumps({
            "connection_id": "conn-dup",
            "event_id": "evt-dup-001",
            "idempotency_key": "unique-key-12345",
            "payload": {"action": "payment.processed", "amount": 99.99}
        }),
        "attributes": {"ApproximateReceiveCount": "1"}
    }

    print("Processing message first time:")
    try:
        await event_processor.process_event(message)
        print("✓ First processing successful\n")
    except Exception as e:
        print(f"✗ Error: {e}\n")

    # Process the same message again
    print("Processing same message again (duplicate):")
    try:
        await event_processor.process_event(message)
        print("✓ Duplicate detected and handled gracefully")
    except Exception as e:
        print(f"✗ Error: {e}")


async def example_error_scenarios():
    """Example 5: Different error scenarios."""
    print("\n=== Example 5: Error Scenarios ===\n")

    storage_service = StorageService(table_name="events")
    event_processor = EventProcessor(storage_service)

    error_cases = [
        ("Empty body", {"messageId": "err-001", "body": ""}),
        ("Invalid JSON", {"messageId": "err-002", "body": "{invalid json}"}),
        ("Missing required fields", {
            "messageId": "err-003",
            "body": json.dumps({"connection_id": "test"}),
            "attributes": {"ApproximateReceiveCount": "1"}
        }),
        ("Invalid payload type", {
            "messageId": "err-004",
            "body": json.dumps({
                "connection_id": "conn-test",
                "event_id": "evt-test",
                "payload": "not a dict"  # Should be dict
            }),
            "attributes": {"ApproximateReceiveCount": "1"}
        }),
    ]

    for error_name, message in error_cases:
        print(f"\nTesting: {error_name}")
        try:
            await event_processor.process_event(message)
            print("  → Unexpected success")
        except Exception as e:
            print(f"  → Expected error caught: {type(e).__name__}")


async def example_storage_operations():
    """Example 6: Direct storage service operations."""
    print("\n=== Example 6: Storage Service Operations ===\n")

    storage_service = StorageService(table_name="events")

    # Create an event
    event = Event(
        connection_id="direct-conn-001",
        event_id="direct-evt-001",
        idempotency_key="direct-key-001",
        payload={
            "action": "data.synced",
            "records_count": 150,
            "sync_time": datetime.utcnow().isoformat()
        }
    )

    print("1. Saving event:")
    saved = await storage_service.save_event(event)
    print(f"   → Saved: {saved}")

    print("\n2. Retrieving event:")
    retrieved = await storage_service.get_event("direct-conn-001", "direct-evt-001")
    if retrieved:
        print(f"   → Found event with status: {retrieved.status}")

    print("\n3. Updating event status:")
    updated = await storage_service.update_event_status(
        connection_id="direct-conn-001",
        event_id="direct-evt-001",
        status=EventStatus.DELIVERED
    )
    print(f"   → Updated: {updated}")

    print("\n4. Listing events for connection:")
    events = await storage_service.list_events_by_connection(
        connection_id="direct-conn-001"
    )
    print(f"   → Found {len(events)} event(s)")

    print("\n5. Listing pending events:")
    pending = await storage_service.list_events_by_connection(
        connection_id="direct-conn-001",
        status=EventStatus.PENDING
    )
    print(f"   → Found {len(pending)} pending event(s)")


async def main():
    """Run all examples."""
    print("\n" + "="*60)
    print("Event Processor Service - Usage Examples")
    print("="*60)

    examples = [
        ("Basic Usage", example_basic_usage),
        ("Batch Processing", example_batch_processing),
        ("Retry Scenarios", example_retry_scenario),
        ("Duplicate Detection", example_duplicate_detection),
        ("Error Scenarios", example_error_scenarios),
        ("Storage Operations", example_storage_operations),
    ]

    for name, example_func in examples:
        try:
            await example_func()
        except Exception as e:
            print(f"\n⚠ Example '{name}' failed: {e}")

    print("\n" + "="*60)
    print("Examples completed!")
    print("="*60 + "\n")


if __name__ == "__main__":
    # Note: These examples assume AWS credentials and resources are configured
    # For testing, you can use localstack or moto for mocking AWS services

    print("\n⚠ NOTE: These examples require AWS credentials and resources.")
    print("For local testing, consider using localstack or moto.\n")

    # Uncomment to run examples:
    # asyncio.run(main())

    print("To run examples, uncomment the asyncio.run(main()) line above.")
