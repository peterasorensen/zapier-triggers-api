# Zapier Triggers API - AWS CDK Infrastructure

This directory contains AWS CDK infrastructure code for deploying the Zapier Triggers API.

## Architecture

The infrastructure is organized into three main stacks:

1. **Storage Stack** (`stacks/storage_stack.py`)
   - DynamoDB table for events with composite key (connection_id, event_id)
   - Global Secondary Indexes (GSIs) for querying by status, connection, and idempotency key
   - Point-in-time recovery enabled
   - CloudWatch alarms for throttling and system errors

2. **Queue Stack** (`stacks/queue_stack.py`)
   - SQS FIFO queue for event ingestion with content-based deduplication
   - Dead Letter Queue (DLQ) with MaxReceiveCount = 5
   - Lambda function for processing events from SQS
   - Event source mapping with batch processing
   - CloudWatch alarms for DLQ depth, oldest message age, and Lambda errors

3. **API Stack** (`stacks/api_stack.py`)
   - Lambda function with Powertools layer (Python 3.11)
   - API Gateway HTTP API with routes: POST /events, GET /inbox, POST /ack, GET /health
   - API key authentication via Secrets Manager
   - CloudWatch alarms for 4xx/5xx errors, P99 latency, Lambda errors/throttles
   - CORS configuration

## Prerequisites

- AWS CLI configured with credentials
- Python 3.11 or later
- Node.js and npm (for AWS CDK CLI)
- AWS CDK CLI installed: `npm install -g aws-cdk`

## Installation

1. Install Python CDK dependencies:
   ```bash
   pip install -r requirements-cdk.txt
   ```

2. Bootstrap your AWS account (first time only):
   ```bash
   cdk bootstrap aws://ACCOUNT-ID/REGION
   ```

## Configuration

Set environment variables:

```bash
export ENVIRONMENT=dev  # or staging, prod
export CDK_DEFAULT_ACCOUNT=your-aws-account-id
export CDK_DEFAULT_REGION=us-east-1
export ALARM_EMAIL=your-email@example.com  # Optional: for CloudWatch alarms
```

## Deployment

### Deploy all stacks

```bash
cdk deploy --all
```

### Deploy individual stacks

```bash
# Deploy in order due to dependencies
cdk deploy ZapierTriggersStorageStack-dev
cdk deploy ZapierTriggersQueueStack-dev
cdk deploy ZapierTriggersApiStack-dev
```

### View changes before deploying

```bash
cdk diff
```

### Synthesize CloudFormation templates

```bash
cdk synth
```

## Stack Outputs

After deployment, the API stack will output:

- **ApiEndpoint**: The API Gateway endpoint URL
- **ApiKeySecretArn**: ARN of the API key secret in Secrets Manager
- **ApiFunctionName**: Name of the API Lambda function

### Retrieve API Key

```bash
aws secretsmanager get-secret-value \
  --secret-id zapier-triggers-api-key-dev \
  --query SecretString \
  --output text
```

## Monitoring

All stacks include CloudWatch alarms:

### Storage Stack
- DynamoDB read/write throttling
- DynamoDB system errors

### Queue Stack
- Dead Letter Queue depth
- Oldest message age (processing lag)
- Queue depth (backlog)
- Lambda processor errors/throttles

### API Stack
- API Gateway 4xx/5xx errors
- P99 latency exceeding 100ms
- Lambda function errors/throttles

## Testing

Test the API endpoint:

```bash
# Get the API endpoint
API_ENDPOINT=$(aws cloudformation describe-stacks \
  --stack-name ZapierTriggersApiStack-dev \
  --query 'Stacks[0].Outputs[?OutputKey==`ApiEndpoint`].OutputValue' \
  --output text)

# Get the API key
API_KEY=$(aws secretsmanager get-secret-value \
  --secret-id zapier-triggers-api-key-dev \
  --query SecretString \
  --output text)

# Health check
curl -H "X-Api-Key: $API_KEY" ${API_ENDPOINT}/health

# Post an event
curl -X POST \
  -H "X-Api-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: test-key-123" \
  -d '{"connection_id":"conn-123","payload":{"test":"data"}}' \
  ${API_ENDPOINT}/events

# Get inbox
curl -H "X-Api-Key: $API_KEY" \
  "${API_ENDPOINT}/inbox?connection_id=conn-123"
```

## Cleanup

To destroy all resources:

```bash
cdk destroy --all
```

Note: DynamoDB table has `RETAIN` removal policy and will need manual deletion.

## Stack Dependencies

```
StorageStack (DynamoDB)
    ├── QueueStack (SQS + Processor Lambda)
    └── ApiStack (API Gateway + API Lambda)
```

## Cost Optimization

- DynamoDB uses on-demand billing (pay per request)
- SQS FIFO queues charged per million requests
- Lambda reserved concurrency limits prevent runaway costs
- CloudWatch log retention set to 7 days
- All resources tagged for cost allocation

## Security Features

- API authentication via API keys stored in Secrets Manager
- IAM least-privilege policies for Lambda functions
- DynamoDB encryption at rest (default)
- SQS encryption at rest (default)
- VPC deployment (optional - not included in this basic setup)

## Customization

### Adjusting Lambda Configuration

Edit the Lambda function configuration in the respective stack files:
- Memory size
- Timeout
- Reserved concurrency
- Environment variables

### Modifying Alarms

Adjust alarm thresholds in each stack:
- `threshold`: The value to trigger the alarm
- `evaluation_periods`: Number of periods to evaluate
- `datapoints_to_alarm`: Number of datapoints that must breach

### Adding Custom Routes

In `api_stack.py`, add new routes to the HTTP API:

```python
self.http_api.add_routes(
    path="/your-route",
    methods=[apigw.HttpMethod.GET],
    integration=lambda_integration,
)
```

## Troubleshooting

### View Lambda logs

```bash
aws logs tail /aws/lambda/zapier-triggers-api-dev --follow
aws logs tail /aws/lambda/zapier-triggers-event-processor-dev --follow
```

### Check DynamoDB table

```bash
aws dynamodb describe-table --table-name zapier-triggers-events-dev
```

### Monitor SQS queue

```bash
aws sqs get-queue-attributes \
  --queue-url $(aws sqs get-queue-url --queue-name zapier-triggers-events-dev.fifo --query QueueUrl --output text) \
  --attribute-names All
```

## References

- [AWS CDK Documentation](https://docs.aws.amazon.com/cdk/)
- [AWS Lambda Powertools Python](https://docs.powertools.aws.dev/lambda/python/)
- [API Gateway HTTP API](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api.html)
- [DynamoDB Best Practices](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/best-practices.html)
- [SQS FIFO Queues](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/FIFO-queues.html)
