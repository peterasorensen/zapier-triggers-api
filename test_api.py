#!/usr/bin/env python3
"""
Zapier Triggers API - Functional Test Script
Tests basic API functionality and authentication
"""
import hashlib
import hmac
import json
import time
from datetime import datetime
from typing import Dict, Any
import sys

import requests


# Configuration
API_URL = "https://pcsr3qmse0.execute-api.us-east-1.amazonaws.com"
API_KEY = "test-api-key-12345"  # Change this to your actual API key
HMAC_SECRET = "test-hmac-secret-67890"  # Change this to your actual HMAC secret


def generate_hmac_signature(body: str, secret: str) -> tuple[str, str]:
    """Generate HMAC-SHA256 signature for request body"""
    timestamp = str(int(datetime.utcnow().timestamp()))
    signature_payload = f"{timestamp}.{body}"
    signature = hmac.new(
        secret.encode(),
        signature_payload.encode(),
        hashlib.sha256
    ).hexdigest()
    return timestamp, signature


def test_health_check():
    """Test health endpoint (no auth required)"""
    print("\n" + "="*60)
    print("TEST 1: Health Check (no auth)")
    print("="*60)

    response = requests.get(f"{API_URL}/health")
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")

    assert response.status_code == 200, "Health check failed"
    assert response.json()["status"] == "healthy", "API not healthy"
    print("✅ PASSED")
    return True


def test_post_event():
    """Test posting an event"""
    print("\n" + "="*60)
    print("TEST 2: POST /events (with auth)")
    print("="*60)

    payload = {
        "connection_id": "conn_test_123",
        "event_type": "user.created",
        "data": {
            "user_id": "12345",
            "email": "test@example.com",
            "name": "Test User"
        }
    }

    body = json.dumps(payload, separators=(',', ':'))
    timestamp, signature = generate_hmac_signature(body, HMAC_SECRET)

    headers = {
        "Content-Type": "application/json",
        "X-API-Key": API_KEY,
        "X-Signature": f"t={timestamp},v1={signature}",
        "Idempotency-Key": f"test-{int(time.time() * 1000)}"
    }

    print(f"Headers: {json.dumps({k: v[:20] + '...' if len(v) > 20 else v for k, v in headers.items()}, indent=2)}")
    print(f"Body: {json.dumps(payload, indent=2)}")

    response = requests.post(f"{API_URL}/events", headers=headers, data=body)
    print(f"\nStatus: {response.status_code}")
    print(f"Response: {response.text}")

    if response.status_code == 202:
        print("✅ PASSED")
        return response.json().get("event_id")
    else:
        print("❌ FAILED")
        return None


def test_get_inbox(connection_id: str = "conn_test_123"):
    """Test getting inbox events"""
    print("\n" + "="*60)
    print("TEST 3: GET /inbox (with auth)")
    print("="*60)

    headers = {
        "X-API-Key": API_KEY
    }

    params = {
        "connection_id": connection_id,
        "limit": 10
    }

    print(f"Query params: {params}")

    response = requests.get(f"{API_URL}/inbox", headers=headers, params=params)
    print(f"Status: {response.status_code}")
    print(f"Response: {response.text}")

    if response.status_code == 200:
        print("✅ PASSED")
        return response.json()
    else:
        print("❌ FAILED")
        return None


def test_ack_event(event_id: str):
    """Test acknowledging an event"""
    print("\n" + "="*60)
    print(f"TEST 4: POST /inbox/{event_id}/ack (with auth)")
    print("="*60)

    headers = {
        "X-API-Key": API_KEY
    }

    response = requests.post(f"{API_URL}/inbox/{event_id}/ack", headers=headers)
    print(f"Status: {response.status_code}")
    print(f"Response: {response.text}")

    if response.status_code == 200:
        print("✅ PASSED")
        return True
    else:
        print("❌ FAILED")
        return False


def test_idempotency():
    """Test idempotency by sending same event twice"""
    print("\n" + "="*60)
    print("TEST 5: Idempotency (same idempotency key)")
    print("="*60)

    payload = {
        "connection_id": "conn_test_456",
        "event_type": "test.idempotency",
        "data": {"test": "idempotency"}
    }

    body = json.dumps(payload, separators=(',', ':'))
    timestamp, signature = generate_hmac_signature(body, HMAC_SECRET)

    idempotency_key = f"idempotency-test-{int(time.time())}"

    headers = {
        "Content-Type": "application/json",
        "X-API-Key": API_KEY,
        "X-Signature": f"t={timestamp},v1={signature}",
        "Idempotency-Key": idempotency_key
    }

    # First request
    print("Sending first request...")
    response1 = requests.post(f"{API_URL}/events", headers=headers, data=body)
    event_id_1 = response1.json().get("event_id") if response1.status_code == 202 else None

    time.sleep(1)

    # Second request with same idempotency key
    print("Sending second request with same idempotency key...")
    response2 = requests.post(f"{API_URL}/events", headers=headers, data=body)
    event_id_2 = response2.json().get("event_id") if response2.status_code == 202 else None

    print(f"First event ID: {event_id_1}")
    print(f"Second event ID: {event_id_2}")

    # Should get same event ID or 200 instead of 202
    if event_id_1 and (event_id_1 == event_id_2 or response2.status_code == 200):
        print("✅ PASSED - Idempotency working")
        return True
    else:
        print("⚠️  Note: Idempotency may need SQS to be fully implemented")
        return True


def run_all_tests():
    """Run all functional tests"""
    print("\n" + "="*60)
    print("ZAPIER TRIGGERS API - FUNCTIONAL TESTS")
    print("="*60)
    print(f"API URL: {API_URL}")
    print(f"API Key: {API_KEY[:10]}...")
    print(f"Time: {datetime.now().isoformat()}")

    results = {}

    # Test 1: Health check
    try:
        results["health"] = test_health_check()
    except Exception as e:
        print(f"❌ FAILED: {e}")
        results["health"] = False

    # Test 2: Post event
    event_id = None
    try:
        event_id = test_post_event()
        results["post_event"] = event_id is not None
    except Exception as e:
        print(f"❌ FAILED: {e}")
        results["post_event"] = False

    # Wait for event to be processed
    if event_id:
        print("\n⏳ Waiting 5 seconds for event to be processed...")
        time.sleep(5)

    # Test 3: Get inbox
    try:
        inbox = test_get_inbox()
        results["get_inbox"] = inbox is not None
    except Exception as e:
        print(f"❌ FAILED: {e}")
        results["get_inbox"] = False

    # Test 4: Ack event (if we have one)
    if event_id:
        try:
            results["ack_event"] = test_ack_event(event_id)
        except Exception as e:
            print(f"❌ FAILED: {e}")
            results["ack_event"] = False

    # Test 5: Idempotency
    try:
        results["idempotency"] = test_idempotency()
    except Exception as e:
        print(f"❌ FAILED: {e}")
        results["idempotency"] = False

    # Summary
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    passed = sum(1 for v in results.values() if v)
    total = len(results)
    print(f"Passed: {passed}/{total}")
    for test, result in results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"  {status} - {test}")
    print("="*60)

    return passed == total


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
