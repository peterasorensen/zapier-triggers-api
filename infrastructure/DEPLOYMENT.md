# Deployment Guide - Zapier Triggers API

## Quick Start

### 1. Prerequisites

Install required tools:

```bash
# Install AWS CDK CLI globally
npm install -g aws-cdk

# Install Python dependencies
pip install -r requirements-cdk.txt

# Configure AWS credentials
aws configure
```

### 2. Bootstrap AWS Account (First Time Only)

```bash
# Set your AWS account and region
export CDK_DEFAULT_ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
export CDK_DEFAULT_REGION=us-east-1

# Bootstrap CDK
cdk bootstrap aws://${CDK_DEFAULT_ACCOUNT}/${CDK_DEFAULT_REGION}
```

### 3. Deploy Infrastructure

```bash
# Set environment
export ENVIRONMENT=dev

# Optional: Set alarm email for CloudWatch notifications
export ALARM_EMAIL=your-email@example.com

# Deploy all stacks
cd /path/to/zapier-triggers-api
cdk deploy --all --require-approval never
```

### 4. Get API Credentials

After deployment, retrieve your API key:

```bash
# Get API key from Secrets Manager
aws secretsmanager get-secret-value \
  --secret-id zapier-triggers-api-key-${ENVIRONMENT} \
  --query SecretString \
  --output text

# Get API endpoint from CloudFormation output
aws cloudformation describe-stacks \
  --stack-name ZapierTriggersApiStack-${ENVIRONMENT} \
  --query 'Stacks[0].Outputs[?OutputKey==`ApiEndpoint`].OutputValue' \
  --output text
```

## Deployment Environments

### Development Environment

```bash
export ENVIRONMENT=dev
export CDK_DEFAULT_REGION=us-east-1
cdk deploy --all
```

### Staging Environment

```bash
export ENVIRONMENT=staging
export CDK_DEFAULT_REGION=us-west-2
cdk deploy --all
```

### Production Environment

```bash
export ENVIRONMENT=prod
export CDK_DEFAULT_REGION=us-east-1
export ALARM_EMAIL=ops-team@example.com

# Review changes before deploying
cdk diff

# Deploy with manual approval
cdk deploy --all
```

## Stack Deployment Order

Due to dependencies, stacks are automatically deployed in this order:

1. **StorageStack** - DynamoDB table
2. **QueueStack** - SQS queues and processor Lambda (depends on StorageStack)
3. **ApiStack** - API Gateway and API Lambda (depends on both StorageStack and QueueStack)

## Deployment Options

### Deploy Individual Stack

```bash
# Deploy only storage
cdk deploy ZapierTriggersStorageStack-${ENVIRONMENT}

# Deploy only queue
cdk deploy ZapierTriggersQueueStack-${ENVIRONMENT}

# Deploy only API
cdk deploy ZapierTriggersApiStack-${ENVIRONMENT}
```

### Preview Changes

```bash
# See what will change
cdk diff

# Synthesize CloudFormation templates
cdk synth
```

### Hotswap Deployments (Development Only)

For faster Lambda-only updates during development:

```bash
cdk deploy --hotswap
```

Note: Not recommended for production as it bypasses CloudFormation.

## Post-Deployment Validation

### 1. Verify Stack Deployment

```bash
# Check all stacks
aws cloudformation list-stacks \
  --stack-status-filter CREATE_COMPLETE UPDATE_COMPLETE \
  --query "StackSummaries[?contains(StackName, 'ZapierTriggers')].StackName"

# Check specific stack
aws cloudformation describe-stacks \
  --stack-name ZapierTriggersApiStack-${ENVIRONMENT}
```

### 2. Test API Endpoint

```bash
# Set variables
API_KEY=$(aws secretsmanager get-secret-value \
  --secret-id zapier-triggers-api-key-${ENVIRONMENT} \
  --query SecretString --output text)

API_ENDPOINT=$(aws cloudformation describe-stacks \
  --stack-name ZapierTriggersApiStack-${ENVIRONMENT} \
  --query 'Stacks[0].Outputs[?OutputKey==`ApiEndpoint`].OutputValue' \
  --output text)

# Health check
curl -H "X-Api-Key: ${API_KEY}" ${API_ENDPOINT}/health

# Expected response:
# {"status": "healthy", "service": "zapier-triggers-api"}
```

### 3. Verify Resources

```bash
# Check DynamoDB table
aws dynamodb describe-table \
  --table-name zapier-triggers-events-${ENVIRONMENT}

# Check SQS queues
aws sqs list-queues --queue-name-prefix zapier-triggers

# Check Lambda functions
aws lambda list-functions \
  --query "Functions[?contains(FunctionName, 'zapier-triggers')].FunctionName"
```

### 4. Monitor CloudWatch Logs

```bash
# API Lambda logs
aws logs tail /aws/lambda/zapier-triggers-api-${ENVIRONMENT} --follow

# Processor Lambda logs
aws logs tail /aws/lambda/zapier-triggers-event-processor-${ENVIRONMENT} --follow
```

## Updating Infrastructure

### 1. Make Changes

Edit stack files in `infrastructure/stacks/`

### 2. Preview Changes

```bash
cdk diff
```

### 3. Deploy Updates

```bash
cdk deploy --all
```

### 4. Rollback if Needed

```bash
# CloudFormation automatic rollback on failure
# Manual rollback:
aws cloudformation cancel-update-stack \
  --stack-name ZapierTriggersApiStack-${ENVIRONMENT}
```

## Monitoring Setup

### CloudWatch Alarms

If you provided `ALARM_EMAIL`, alarms are automatically created for:

- DynamoDB throttling and errors
- SQS DLQ depth and message age
- Lambda errors and throttles
- API Gateway 4xx/5xx errors
- P99 latency

### Subscribe to Alarm Notifications

```bash
# Confirm SNS subscription from email
# Check SNS topics
aws sns list-topics --query "Topics[?contains(TopicArn, 'Alarm')]"

# List subscriptions
aws sns list-subscriptions
```

### Custom Dashboards

Create a CloudWatch dashboard:

```bash
aws cloudwatch put-dashboard \
  --dashboard-name zapier-triggers-${ENVIRONMENT} \
  --dashboard-body file://dashboard.json
```

## Troubleshooting

### Stack Deployment Failed

```bash
# View stack events
aws cloudformation describe-stack-events \
  --stack-name ZapierTriggersApiStack-${ENVIRONMENT} \
  --max-items 20

# Delete failed stack
cdk destroy ZapierTriggersApiStack-${ENVIRONMENT}

# Retry deployment
cdk deploy ZapierTriggersApiStack-${ENVIRONMENT}
```

### Lambda Function Errors

```bash
# Check function configuration
aws lambda get-function \
  --function-name zapier-triggers-api-${ENVIRONMENT}

# Invoke function directly for testing
aws lambda invoke \
  --function-name zapier-triggers-api-${ENVIRONMENT} \
  --payload '{"test": "data"}' \
  response.json

# View recent errors
aws logs filter-log-events \
  --log-group-name /aws/lambda/zapier-triggers-api-${ENVIRONMENT} \
  --filter-pattern "ERROR"
```

### SQS Message Processing Issues

```bash
# Check queue attributes
QUEUE_URL=$(aws sqs get-queue-url \
  --queue-name zapier-triggers-events-${ENVIRONMENT}.fifo \
  --query QueueUrl --output text)

aws sqs get-queue-attributes \
  --queue-url ${QUEUE_URL} \
  --attribute-names All

# Check DLQ
DLQ_URL=$(aws sqs get-queue-url \
  --queue-name zapier-triggers-events-dlq-${ENVIRONMENT}.fifo \
  --query QueueUrl --output text)

aws sqs get-queue-attributes \
  --queue-url ${DLQ_URL} \
  --attribute-names ApproximateNumberOfMessages
```

### DynamoDB Issues

```bash
# Check table status
aws dynamodb describe-table \
  --table-name zapier-triggers-events-${ENVIRONMENT} \
  --query 'Table.TableStatus'

# View recent errors
aws cloudwatch get-metric-statistics \
  --namespace AWS/DynamoDB \
  --metric-name UserErrors \
  --dimensions Name=TableName,Value=zapier-triggers-events-${ENVIRONMENT} \
  --start-time $(date -u -d '1 hour ago' +%Y-%m-%dT%H:%M:%S) \
  --end-time $(date -u +%Y-%m-%dT%H:%M:%S) \
  --period 300 \
  --statistics Sum
```

## Cleanup

### Development/Testing Cleanup

```bash
# Destroy all stacks
cdk destroy --all

# Note: DynamoDB table has RETAIN policy
# Delete manually if needed:
aws dynamodb delete-table \
  --table-name zapier-triggers-events-${ENVIRONMENT}
```

### Production Cleanup

```bash
# Delete stacks in reverse order
cdk destroy ZapierTriggersApiStack-${ENVIRONMENT}
cdk destroy ZapierTriggersQueueStack-${ENVIRONMENT}
cdk destroy ZapierTriggersStorageStack-${ENVIRONMENT}

# Clean up Secrets Manager
aws secretsmanager delete-secret \
  --secret-id zapier-triggers-api-key-${ENVIRONMENT} \
  --force-delete-without-recovery
```

## Cost Estimation

Approximate monthly costs for different environments:

### Development (Low Traffic)
- DynamoDB: $1-5 (on-demand, minimal usage)
- SQS: $0-1 (1M requests free tier)
- Lambda: $0-2 (1M requests free tier)
- API Gateway: $1-3 (HTTP API)
- **Total: ~$5-10/month**

### Production (Moderate Traffic)
- DynamoDB: $20-100 (depends on read/write patterns)
- SQS: $5-20
- Lambda: $10-50
- API Gateway: $10-30
- CloudWatch: $5-15
- **Total: ~$50-200/month**

Use AWS Cost Explorer and set up billing alarms.

## Security Best Practices

1. **Rotate API Keys Regularly**
   ```bash
   aws secretsmanager rotate-secret \
     --secret-id zapier-triggers-api-key-${ENVIRONMENT}
   ```

2. **Enable AWS CloudTrail**
   ```bash
   aws cloudtrail create-trail \
     --name zapier-triggers-audit \
     --s3-bucket-name your-audit-bucket
   ```

3. **Review IAM Policies**
   ```bash
   aws iam get-role-policy \
     --role-name ZapierTriggersApiStack-ApiFunction-Role \
     --policy-name default
   ```

4. **Enable VPC Endpoints** (Optional)
   - Add VPC configuration to Lambda functions
   - Create VPC endpoints for DynamoDB and SQS

## CI/CD Integration

### GitHub Actions Example

```yaml
name: Deploy CDK

on:
  push:
    branches: [main]

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: actions/setup-node@v3
      - uses: actions/setup-python@v4

      - name: Install dependencies
        run: |
          npm install -g aws-cdk
          pip install -r requirements-cdk.txt

      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v2
        with:
          aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}
          aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
          aws-region: us-east-1

      - name: Deploy CDK
        run: |
          export ENVIRONMENT=prod
          cdk deploy --all --require-approval never
```

## Support

For issues or questions:
- Check CloudWatch Logs
- Review stack events in CloudFormation console
- Consult AWS CDK documentation
- File issues in project repository
