# Architecture (Triggers API)

![Zapier Triggers Architecture](zapier_triggers_architecture.png)

## Flow
- Dev/integration calls `POST /events`
- API validates + fast-acks `202` → SQS (FIFO)
- DLQ policy for poison messages
- Lambda consume from SQS → persist → fan-out to Zaps
- `/inbox` + `ack` endpoints read/update event status

## Core Guarantees
- **Idempotency** (header `Idempotency-Key`)
- **Durable queueing + retries + DLQ**
- **Low-latency ingest (<100ms)**
- **Auth** (API key + HMAC)

---

## AWS & Open-Source Picks (Python)

### Ingestion Layer
- Amazon API Gateway (HTTP API): throttling, usage plans, API keys
- FastAPI (Python) for routes & schema (Pydantic)
- Mangum (ASGI adapter) to run FastAPI on Lambda
- AWS Lambda Powertools (Python) for logs/metrics/tracing
- HMAC request signing (hashlib/hmac) + API Gateway API Keys (optional)

### Queueing
- Amazon SQS FIFO (ordering per sender):
  - `MessageGroupId` = connection/app id
  - `MessageDeduplicationId` = idempotency key
- SQS DLQ with MaxReceiveCount (5–8) + CloudWatch alarms

### State & Delivery
- DynamoDB **events** table  
  - PK: `connection_id`, SK: `event_id`
  - Attributes: status (`pending|delivered|dead`), timestamps, payload hash
- Conditional writes for idempotency (no dup insert)
- Lambda (SQS trigger)
- On consume: validate → persist/update → dispatch to internal Zap runner
- Fan-out via Amazon EventBridge for multi-consumer routing

---

## Observability & Ops
- CloudWatch Metrics/Logs + Alarms:
  - SQS DLQ depth
  - OldestMessageAge
  - 5xx rate
  - P99 ingest latency
- Powertools metrics & tracing; X-Ray optional

---

## Security & Protection
- **Rate Limiting**: API Gateway throttling (per method/route) + usage plans
- **WAF/Firewall**: AWS WAF rules on API Gateway + CloudFront for edge protection
- **DDoS Protection**: AWS Shield Standard (free) + Shield Advanced (paid)

---

## Testing & Local Dev (Open Source)
- pytest
- moto or localstack for AWS mocking
- ruff/black/mypy/whatever floats your boat
- AWS CDK (Python) for IaC
