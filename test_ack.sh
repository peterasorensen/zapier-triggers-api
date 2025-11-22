#!/bin/bash
curl -X POST https://pcsr3qmse0.execute-api.us-east-1.amazonaws.com/ack \
  -H "X-API-Key: xfujh2P61Rl95ooOUASTRlsewmeFQX6A" \
  -H "Content-Type: application/json" \
  -d '{"event_id":"8f51bfc6-fcb7-4b8e-9f93-793d3ec999ca","connection_id":"conn_test_fixed"}'
