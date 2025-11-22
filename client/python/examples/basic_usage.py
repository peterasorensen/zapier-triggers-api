"""
Basic usage examples for the Zapier Triggers API Python client.

This script demonstrates common use cases including:
- Sending events
- Retrieving inbox events
- Acknowledging events
- Error handling
- Batch processing

Prerequisites:
    pip install zapier-triggers

Usage:
    export ZAPIER_API_KEY="your-api-key-here"
    export ZAPIER_BASE_URL="https://api.zapier.com/v1/triggers"
    python basic_usage.py
"""

import os
import sys
import time
from datetime import datetime
from typing import List

# Import the Zapier Triggers client
try:
    from zapier_triggers import (
        ZapierTriggersClient,
        AuthenticationError,
        ValidationError,
        RateLimitError,
        NotFoundError,
        ServerError,
        NetworkError,
    )
except ImportError:
    print("Error: zapier-triggers package not installed")
    print("Install it with: pip install zapier-triggers")
    sys.exit(1)


def example_send_event():
    """Example: Send a single event to Zapier."""
    print("\n=== Example 1: Send Event ===")

    client = ZapierTriggersClient(
        api_key=os.getenv("ZAPIER_API_KEY"),
        base_url=os.getenv("ZAPIER_BASE_URL", "https://api.zapier.com/v1/triggers"),
    )

    try:
        # Send a user.created event
        event_id = client.send_event(
            connection_id="conn_example_123",
            event_type="user.created",
            data={
                "user_id": "user_12345",
                "email": "newuser@example.com",
                "name": "John Doe",
                "created_at": datetime.utcnow().isoformat(),
                "plan": "pro",
            },
            idempotency_key=f"user-created-{int(time.time())}",
        )

        print(f"✓ Event sent successfully!")
        print(f"  Event ID: {event_id}")
        return event_id

    except AuthenticationError as e:
        print(f"✗ Authentication failed: {e.message}")
        print("  Please check your API key")
    except ValidationError as e:
        print(f"✗ Validation error: {e.message}")
        print(f"  Details: {e.response_data}")
    except RateLimitError as e:
        print(f"✗ Rate limit exceeded")
        print(f"  Retry after {e.retry_after} seconds")
    except Exception as e:
        print(f"✗ Error: {e}")
    finally:
        client.close()


def example_send_event_with_hmac():
    """Example: Send event with HMAC signature verification."""
    print("\n=== Example 2: Send Event with HMAC Signature ===")

    hmac_secret = os.getenv("ZAPIER_HMAC_SECRET")
    if not hmac_secret:
        print("Skipping: ZAPIER_HMAC_SECRET not set")
        return

    client = ZapierTriggersClient(
        api_key=os.getenv("ZAPIER_API_KEY"),
        base_url=os.getenv("ZAPIER_BASE_URL", "https://api.zapier.com/v1/triggers"),
        hmac_secret=hmac_secret,  # Enable HMAC signatures
    )

    try:
        event_id = client.send_event(
            connection_id="conn_example_123",
            event_type="order.created",
            data={
                "order_id": "ORD-98765",
                "customer_email": "customer@example.com",
                "total": 199.99,
                "items_count": 3,
            },
        )

        print(f"✓ Event sent with HMAC signature!")
        print(f"  Event ID: {event_id}")

    except Exception as e:
        print(f"✗ Error: {e}")
    finally:
        client.close()


def example_get_inbox_events():
    """Example: Retrieve inbox events with pagination."""
    print("\n=== Example 3: Get Inbox Events ===")

    client = ZapierTriggersClient(
        api_key=os.getenv("ZAPIER_API_KEY"),
        base_url=os.getenv("ZAPIER_BASE_URL", "https://api.zapier.com/v1/triggers"),
    )

    try:
        print("Fetching pending events...")

        event_count = 0
        for event in client.get_inbox("conn_example_123", status="pending", limit=10):
            event_count += 1
            print(f"\n  Event #{event_count}:")
            print(f"    ID: {event.event_id}")
            print(f"    Status: {event.status}")
            print(f"    Created: {event.created_at}")
            print(f"    Data: {event.event_data}")

            # Stop after showing 5 events
            if event_count >= 5:
                print("\n  (Showing first 5 events only...)")
                break

        if event_count == 0:
            print("  No pending events found")
        else:
            print(f"\n✓ Retrieved {event_count} events")

    except Exception as e:
        print(f"✗ Error: {e}")
    finally:
        client.close()


def example_acknowledge_events():
    """Example: Acknowledge events after processing."""
    print("\n=== Example 4: Acknowledge Events ===")

    client = ZapierTriggersClient(
        api_key=os.getenv("ZAPIER_API_KEY"),
        base_url=os.getenv("ZAPIER_BASE_URL", "https://api.zapier.com/v1/triggers"),
    )

    try:
        # Get pending events
        print("Fetching events to acknowledge...")
        event_ids: List[str] = []

        for event in client.get_inbox("conn_example_123", status="pending", limit=5):
            event_ids.append(event.event_id)
            print(f"  - {event.event_id}")

        if not event_ids:
            print("  No events to acknowledge")
            return

        # Acknowledge events
        print(f"\nAcknowledging {len(event_ids)} events...")
        result = client.acknowledge_events(event_ids)

        print(f"✓ Acknowledgment complete!")
        print(f"  Acknowledged: {result.acknowledged}")
        print(f"  Failed: {len(result.failed)}")

        if result.failed:
            print(f"  Failed IDs: {result.failed}")

    except Exception as e:
        print(f"✗ Error: {e}")
    finally:
        client.close()


def example_get_event_details():
    """Example: Get detailed information about an event."""
    print("\n=== Example 5: Get Event Details ===")

    client = ZapierTriggersClient(
        api_key=os.getenv("ZAPIER_API_KEY"),
        base_url=os.getenv("ZAPIER_BASE_URL", "https://api.zapier.com/v1/triggers"),
    )

    try:
        # First, get an event ID from the inbox
        print("Finding an event...")
        event_id = None

        for event in client.get_inbox("conn_example_123", limit=1):
            event_id = event.event_id
            break

        if not event_id:
            print("  No events found in inbox")
            return

        # Get detailed information
        print(f"Fetching details for event: {event_id}")
        event = client.get_event_details(event_id)

        print(f"\n✓ Event Details:")
        print(f"  Event ID: {event.event_id}")
        print(f"  Connection ID: {event.connection_id}")
        print(f"  Status: {event.status}")
        print(f"  Created: {event.created_at}")
        print(f"  Updated: {event.updated_at}")
        print(f"  Data: {event.event_data}")

        if event.idempotency_key:
            print(f"  Idempotency Key: {event.idempotency_key}")

    except NotFoundError:
        print(f"✗ Event not found: {event_id}")
    except Exception as e:
        print(f"✗ Error: {e}")
    finally:
        client.close()


def example_batch_processing():
    """Example: Process and acknowledge events in batches."""
    print("\n=== Example 6: Batch Processing ===")

    client = ZapierTriggersClient(
        api_key=os.getenv("ZAPIER_API_KEY"),
        base_url=os.getenv("ZAPIER_BASE_URL", "https://api.zapier.com/v1/triggers"),
    )

    batch_size = 10
    batch: List[str] = []
    total_processed = 0

    try:
        print(f"Processing events in batches of {batch_size}...")

        for event in client.get_inbox("conn_example_123", status="pending", limit=batch_size):
            # Simulate processing the event
            print(f"  Processing event: {event.event_id}")
            process_event(event)

            # Add to batch
            batch.append(event.event_id)
            total_processed += 1

            # Acknowledge when batch is full
            if len(batch) >= batch_size:
                print(f"  Acknowledging batch of {len(batch)} events...")
                result = client.acknowledge_events(batch)
                print(f"    Acknowledged: {result.acknowledged}")
                batch = []

        # Acknowledge remaining events
        if batch:
            print(f"  Acknowledging final batch of {len(batch)} events...")
            result = client.acknowledge_events(batch)
            print(f"    Acknowledged: {result.acknowledged}")

        print(f"\n✓ Batch processing complete!")
        print(f"  Total processed: {total_processed} events")

    except Exception as e:
        print(f"✗ Error: {e}")
    finally:
        client.close()


def process_event(event):
    """
    Simulate processing an event.

    In a real application, this would:
    - Transform the data
    - Call external APIs
    - Update databases
    - Send notifications
    - etc.
    """
    # Simulate some processing time
    time.sleep(0.1)


def example_context_manager():
    """Example: Use client as a context manager."""
    print("\n=== Example 7: Context Manager ===")

    try:
        with ZapierTriggersClient(
            api_key=os.getenv("ZAPIER_API_KEY"),
            base_url=os.getenv("ZAPIER_BASE_URL", "https://api.zapier.com/v1/triggers"),
        ) as client:
            event_id = client.send_event(
                connection_id="conn_example_123",
                event_type="test.event",
                data={"message": "Hello from context manager!", "timestamp": time.time()},
            )
            print(f"✓ Event sent: {event_id}")
            print("  Client will be automatically closed")

    except Exception as e:
        print(f"✗ Error: {e}")


def example_error_handling():
    """Example: Comprehensive error handling."""
    print("\n=== Example 8: Error Handling ===")

    client = ZapierTriggersClient(
        api_key=os.getenv("ZAPIER_API_KEY"),
        base_url=os.getenv("ZAPIER_BASE_URL", "https://api.zapier.com/v1/triggers"),
    )

    max_retries = 3
    retry_count = 0

    while retry_count < max_retries:
        try:
            event_id = client.send_event(
                connection_id="conn_example_123",
                event_type="retry.test",
                data={"attempt": retry_count + 1},
            )

            print(f"✓ Event sent successfully: {event_id}")
            break

        except AuthenticationError as e:
            print(f"✗ Authentication failed: {e.message}")
            print("  Cannot retry - check your API key")
            break

        except ValidationError as e:
            print(f"✗ Validation error: {e.message}")
            print("  Cannot retry - fix the request data")
            break

        except RateLimitError as e:
            retry_count += 1
            wait_time = e.retry_after or (2 ** retry_count)
            print(f"✗ Rate limit exceeded (attempt {retry_count}/{max_retries})")
            print(f"  Waiting {wait_time} seconds before retry...")
            time.sleep(wait_time)

        except ServerError as e:
            retry_count += 1
            wait_time = 2 ** retry_count
            print(f"✗ Server error (attempt {retry_count}/{max_retries})")
            print(f"  Waiting {wait_time} seconds before retry...")
            time.sleep(wait_time)

        except NetworkError as e:
            retry_count += 1
            wait_time = 2 ** retry_count
            print(f"✗ Network error (attempt {retry_count}/{max_retries})")
            print(f"  Waiting {wait_time} seconds before retry...")
            time.sleep(wait_time)

        except Exception as e:
            print(f"✗ Unexpected error: {e}")
            break

    if retry_count >= max_retries:
        print(f"✗ Failed after {max_retries} retries")

    client.close()


def main():
    """Run all examples."""
    print("=" * 60)
    print("Zapier Triggers API - Python Client Examples")
    print("=" * 60)

    # Check for required environment variables
    if not os.getenv("ZAPIER_API_KEY"):
        print("\nError: ZAPIER_API_KEY environment variable not set")
        print("Set it with: export ZAPIER_API_KEY='your-api-key-here'")
        sys.exit(1)

    # Run examples
    example_send_event()
    example_send_event_with_hmac()
    example_get_inbox_events()
    example_acknowledge_events()
    example_get_event_details()
    example_batch_processing()
    example_context_manager()
    example_error_handling()

    print("\n" + "=" * 60)
    print("All examples completed!")
    print("=" * 60)


if __name__ == "__main__":
    main()
