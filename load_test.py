#!/usr/bin/env python3
"""
Zapier Triggers API - Load Test Script
Tests API at scale with concurrent requests
"""
import hashlib
import hmac
import json
import time
import threading
import statistics
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Tuple
import sys

import requests


# Configuration
API_URL = "https://pcsr3qmse0.execute-api.us-east-1.amazonaws.com"
API_KEY = "test-api-key-12345"
HMAC_SECRET = "test-hmac-secret-67890"

# Load test parameters
NUM_REQUESTS = 1000  # Total number of requests
CONCURRENT_USERS = 50  # Number of concurrent threads
RAMP_UP_TIME = 5  # Seconds to ramp up to full load


class LoadTestMetrics:
    """Track and calculate load test metrics"""

    def __init__(self):
        self.response_times: List[float] = []
        self.status_codes: Dict[int, int] = {}
        self.errors: List[str] = []
        self.start_time = None
        self.end_time = None
        self.lock = threading.Lock()

    def add_result(self, status_code: int, response_time: float, error: str = None):
        with self.lock:
            self.response_times.append(response_time)
            self.status_codes[status_code] = self.status_codes.get(status_code, 0) + 1
            if error:
                self.errors.append(error)

    def print_summary(self):
        """Print load test summary statistics"""
        total_requests = len(self.response_times)
        duration = self.end_time - self.start_time

        print("\n" + "="*70)
        print("LOAD TEST RESULTS")
        print("="*70)

        print(f"\n📊 Test Configuration:")
        print(f"  Total Requests:     {NUM_REQUESTS}")
        print(f"  Concurrent Users:   {CONCURRENT_USERS}")
        print(f"  Test Duration:      {duration:.2f}s")
        print(f"  Throughput:         {total_requests / duration:.2f} req/s")

        print(f"\n⏱️  Response Times (ms):")
        if self.response_times:
            print(f"  Min:       {min(self.response_times) * 1000:.2f}ms")
            print(f"  Max:       {max(self.response_times) * 1000:.2f}ms")
            print(f"  Mean:      {statistics.mean(self.response_times) * 1000:.2f}ms")
            print(f"  Median:    {statistics.median(self.response_times) * 1000:.2f}ms")
            sorted_times = sorted(self.response_times)
            p95_idx = int(len(sorted_times) * 0.95)
            p99_idx = int(len(sorted_times) * 0.99)
            print(f"  P95:       {sorted_times[p95_idx] * 1000:.2f}ms")
            print(f"  P99:       {sorted_times[p99_idx] * 1000:.2f}ms")

            # Check SLA (target <100ms)
            sla_target = 0.100  # 100ms
            below_sla = sum(1 for t in self.response_times if t < sla_target)
            sla_percentage = (below_sla / total_requests) * 100
            print(f"\n🎯 SLA Compliance (<100ms): {sla_percentage:.1f}% ({below_sla}/{total_requests})")

        print(f"\n📈 HTTP Status Codes:")
        for status, count in sorted(self.status_codes.items()):
            percentage = (count / total_requests) * 100
            emoji = "✅" if 200 <= status < 300 else "⚠️" if 400 <= status < 500 else "❌"
            print(f"  {emoji} {status}: {count:4d} ({percentage:5.1f}%)")

        success_count = sum(count for status, count in self.status_codes.items() if 200 <= status < 300)
        success_rate = (success_count / total_requests) * 100
        print(f"\n✨ Success Rate: {success_rate:.2f}% ({success_count}/{total_requests})")

        if self.errors:
            print(f"\n❌ Errors ({len(self.errors)}):")
            error_counts = {}
            for error in self.errors:
                error_counts[error] = error_counts.get(error, 0) + 1
            for error, count in sorted(error_counts.items(), key=lambda x: -x[1])[:10]:
                print(f"  {count:4d}x {error[:80]}")

        print("="*70 + "\n")


def generate_hmac_signature(body: str, secret: str) -> Tuple[str, str]:
    """Generate HMAC-SHA256 signature"""
    timestamp = str(int(datetime.utcnow().timestamp()))
    signature_payload = f"{timestamp}.{body}"
    signature = hmac.new(
        secret.encode(),
        signature_payload.encode(),
        hashlib.sha256
    ).hexdigest()
    return timestamp, signature


def send_event(request_num: int) -> Tuple[int, float, str]:
    """Send a single event to the API"""
    payload = {
        "connection_id": f"conn_load_test_{request_num % 100}",  # Distribute across 100 connections
        "event_type": "load_test.event",
        "data": {
            "request_num": request_num,
            "timestamp": datetime.utcnow().isoformat(),
            "user_id": f"user_{request_num % 1000}",
            "test_data": "x" * 100  # Some payload
        }
    }

    body = json.dumps(payload, separators=(',', ':'))
    timestamp, signature = generate_hmac_signature(body, HMAC_SECRET)

    headers = {
        "Content-Type": "application/json",
        "X-API-Key": API_KEY,
        "X-Signature": f"t={timestamp},v1={signature}",
        "Idempotency-Key": f"load-test-{request_num}-{int(time.time() * 1000)}"
    }

    start_time = time.time()
    try:
        response = requests.post(f"{API_URL}/events", headers=headers, data=body, timeout=10)
        response_time = time.time() - start_time
        return response.status_code, response_time, None
    except Exception as e:
        response_time = time.time() - start_time
        return 0, response_time, str(e)


def run_load_test():
    """Run the load test with concurrent users"""
    print("\n" + "="*70)
    print("ZAPIER TRIGGERS API - LOAD TEST")
    print("="*70)
    print(f"API URL:           {API_URL}")
    print(f"Total Requests:    {NUM_REQUESTS}")
    print(f"Concurrent Users:  {CONCURRENT_USERS}")
    print(f"Ramp-up Time:      {RAMP_UP_TIME}s")
    print(f"Start Time:        {datetime.now().isoformat()}")
    print("="*70)

    metrics = LoadTestMetrics()
    metrics.start_time = time.time()

    completed = 0
    last_progress = 0

    with ThreadPoolExecutor(max_workers=CONCURRENT_USERS) as executor:
        # Submit all requests
        futures = []
        for i in range(NUM_REQUESTS):
            # Ramp up gradually
            if RAMP_UP_TIME > 0 and i < NUM_REQUESTS:
                delay = (RAMP_UP_TIME * i) / NUM_REQUESTS
                time.sleep(delay / CONCURRENT_USERS)

            future = executor.submit(send_event, i)
            futures.append(future)

        # Collect results
        for future in as_completed(futures):
            try:
                status_code, response_time, error = future.result()
                metrics.add_result(status_code, response_time, error)
            except Exception as e:
                metrics.add_result(0, 0, str(e))

            completed += 1

            # Progress indicator
            progress = int((completed / NUM_REQUESTS) * 100)
            if progress >= last_progress + 10:
                print(f"Progress: {completed}/{NUM_REQUESTS} ({progress}%)")
                last_progress = progress

    metrics.end_time = time.time()

    # Print results
    metrics.print_summary()

    # Return success if >95% success rate
    success_count = sum(count for status, count in metrics.status_codes.items() if 200 <= status < 300)
    success_rate = (success_count / len(metrics.response_times)) * 100
    return success_rate >= 95


def run_sustained_load_test(duration_seconds: int = 60, rps: int = 10):
    """Run a sustained load test at a constant rate"""
    print("\n" + "="*70)
    print("ZAPIER TRIGGERS API - SUSTAINED LOAD TEST")
    print("="*70)
    print(f"API URL:           {API_URL}")
    print(f"Duration:          {duration_seconds}s")
    print(f"Target RPS:        {rps} requests/second")
    print(f"Start Time:        {datetime.now().isoformat()}")
    print("="*70)

    metrics = LoadTestMetrics()
    metrics.start_time = time.time()

    request_num = 0
    interval = 1.0 / rps  # Time between requests

    end_time = time.time() + duration_seconds

    with ThreadPoolExecutor(max_workers=rps * 2) as executor:
        while time.time() < end_time:
            next_request_time = time.time() + interval

            # Submit request
            future = executor.submit(send_event, request_num)
            request_num += 1

            # Callback to record result
            def record_result(fut):
                try:
                    status_code, response_time, error = fut.result()
                    metrics.add_result(status_code, response_time, error)
                except Exception as e:
                    metrics.add_result(0, 0, str(e))

            future.add_done_callback(record_result)

            # Progress
            if request_num % (rps * 10) == 0:
                elapsed = time.time() - metrics.start_time
                print(f"Progress: {request_num} requests in {elapsed:.1f}s ({request_num/elapsed:.1f} req/s)")

            # Sleep until next request
            sleep_time = next_request_time - time.time()
            if sleep_time > 0:
                time.sleep(sleep_time)

    metrics.end_time = time.time()
    metrics.print_summary()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Load test Zapier Triggers API")
    parser.add_argument("--mode", choices=["burst", "sustained"], default="burst",
                        help="Test mode: burst (default) or sustained")
    parser.add_argument("--requests", type=int, default=1000,
                        help="Total requests for burst mode (default: 1000)")
    parser.add_argument("--concurrent", type=int, default=50,
                        help="Concurrent users for burst mode (default: 50)")
    parser.add_argument("--duration", type=int, default=60,
                        help="Duration in seconds for sustained mode (default: 60)")
    parser.add_argument("--rps", type=int, default=10,
                        help="Requests per second for sustained mode (default: 10)")

    args = parser.parse_args()

    # Update configuration
    NUM_REQUESTS = args.requests
    CONCURRENT_USERS = args.concurrent

    if args.mode == "burst":
        success = run_load_test()
        sys.exit(0 if success else 1)
    else:
        run_sustained_load_test(args.duration, args.rps)
        sys.exit(0)
