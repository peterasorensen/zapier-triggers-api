# Deployment Guide

Comprehensive guide for deploying the Zapier Triggers API to AWS using AWS CDK (Cloud Development Kit).

## Table of Contents

- [Prerequisites](#prerequisites)
- [Initial Setup](#initial-setup)
- [Environment Configuration](#environment-configuration)
- [Deployment Steps](#deployment-steps)
- [Post-Deployment Configuration](#post-deployment-configuration)
- [Monitoring and Observability](#monitoring-and-observability)
- [Troubleshooting](#troubleshooting)
- [Rollback Procedures](#rollback-procedures)
- [Production Checklist](#production-checklist)

## Prerequisites

### Required Software

1. **AWS CLI** (version 2.x or higher)
   ```bash
   # Install AWS CLI
   curl "https://awscli.amazonaws.com/AWSCLIV2.pkg" -o "AWSCLIV2.pkg"
   sudo installer -pkg AWSCLIV2.pkg -target /

   # Verify installation
   aws --version
   ```

2. **AWS CDK** (version 2.x or higher)
   ```bash
   # Install AWS CDK globally
   npm install -g aws-cdk

   # Verify installation
   cdk --version
   ```

3. **Python** (version 3.11 or higher)
   ```bash
   # Verify Python version
   python --version
   ```

4. **Node.js** (version 18.x or higher - required for CDK)
   ```bash
   # Verify Node.js version
   node --version
   ```

### AWS Account Setup

1. **AWS Account**: Active AWS account with appropriate permissions
2. **IAM User/Role**: IAM user with permissions for:
   - CloudFormation
   - Lambda
   - API Gateway
   - DynamoDB
   - SQS
   - CloudWatch
   - IAM (for creating service roles)
   - S3 (for CDK bootstrap)

3. **AWS Credentials**: Configure AWS credentials
   ```bash
   aws configure
   # Enter:
   # - AWS Access Key ID
   # - AWS Secret Access Key
   # - Default region (e.g., us-east-1)
   # - Default output format (json)
   ```

4. **Verify Access**:
   ```bash
   aws sts get-caller-identity
   ```

## Initial Setup

### 1. Clone and Install Dependencies

```bash
# Clone repository
git clone <repository-url>
cd zapier-triggers-api

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install Python dependencies
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

### 2. Bootstrap AWS CDK

Bootstrap CDK in your AWS account (only needed once per account/region):

```bash
# Bootstrap CDK
cdk bootstrap aws://ACCOUNT-ID/REGION

# Example:
cdk bootstrap aws://123456789012/us-east-1
```

This creates an S3 bucket and other resources needed for CDK deployments.

### 3. Verify CDK Installation

```bash
# List available stacks
cdk list

# Synthesize CloudFormation template
cdk synth

# View differences between local and deployed stack
cdk diff
```

## Environment Configuration

### 1. Create Environment File

Create a `.env` file for your environment:

```bash
# Development
cp .env.example .env.dev

# Staging
cp .env.example .env.staging

# Production
cp .env.example .env.prod
```

### 2. Configure Environment Variables

Edit the `.env` file with your configuration:

```bash
# AWS Configuration
AWS_REGION=us-east-1
AWS_ACCOUNT_ID=123456789012

# Environment
ENVIRONMENT=dev  # or staging, prod
API_GATEWAY_STAGE=dev

# Application Configuration
DYNAMODB_TABLE_NAME=zapier-triggers-events-dev
SQS_QUEUE_NAME=zapier-triggers-events-dev.fifo

# Security (generate secure values!)
API_KEY=sk_live_your_secure_api_key_here_32chars_min
HMAC_SECRET=whsec_your_secure_hmac_secret_here_32chars_min

# Monitoring
ALARM_EMAIL=alerts@example.com
LOG_LEVEL=INFO

# CORS
CORS_ORIGINS=https://zapier.com,https://dashboard.zapier.com
```

### 3. Generate Secure Secrets

**Generate API Key:**
```bash
python -c "import secrets; print('sk_live_' + secrets.token_urlsafe(32))"
```

**Generate HMAC Secret:**
```bash
python -c "import secrets; print('whsec_' + secrets.token_urlsafe(32))"
```

### 4. Store Secrets in AWS Secrets Manager (Recommended)

```bash
# Store API key
aws secretsmanager create-secret \
  --name zapier-triggers/dev/api-key \
  --secret-string "your-api-key-here" \
  --region us-east-1

# Store HMAC secret
aws secretsmanager create-secret \
  --name zapier-triggers/dev/hmac-secret \
  --secret-string "your-hmac-secret-here" \
  --region us-east-1
```

## Deployment Steps

### Development Environment

```bash
# Load environment variables
export $(cat .env.dev | xargs)

# Synthesize CloudFormation template
cdk synth

# Review changes
cdk diff

# Deploy to development
cdk deploy --all \
  --context environment=dev \
  --context region=us-east-1 \
  --require-approval never

# Or deploy specific stack
cdk deploy TriggerApiStorageStack-dev
```

### Staging Environment

```bash
# Load staging environment
export $(cat .env.staging | xargs)

# Deploy to staging
cdk deploy --all \
  --context environment=staging \
  --context region=us-east-1 \
  --require-approval broadening
```

### Production Environment

```bash
# Load production environment
export $(cat .env.prod | xargs)

# IMPORTANT: Review changes carefully
cdk diff --context environment=prod

# Deploy to production with manual approval
cdk deploy --all \
  --context environment=prod \
  --context region=us-east-1 \
  --require-approval broadening

# Tag deployment
git tag -a v1.0.0 -m "Production deployment v1.0.0"
git push origin v1.0.0
```

### Multi-Region Deployment

```bash
# Deploy to multiple regions
for region in us-east-1 us-west-2 eu-west-1; do
  echo "Deploying to $region..."
  cdk deploy --all \
    --context environment=prod \
    --context region=$region
done
```

## Post-Deployment Configuration

### 1. Verify Deployment

```bash
# Get stack outputs
aws cloudformation describe-stacks \
  --stack-name TriggerApiStack-dev \
  --query 'Stacks[0].Outputs' \
  --output table

# Test API endpoint
curl https://your-api-id.execute-api.us-east-1.amazonaws.com/dev/health
```

### 2. Configure API Gateway

```bash
# Get API Gateway ID
API_ID=$(aws cloudformation describe-stacks \
  --stack-name TriggerApiStack-dev \
  --query 'Stacks[0].Outputs[?OutputKey==`ApiGatewayId`].OutputValue' \
  --output text)

# Create API key
aws apigateway create-api-key \
  --name zapier-triggers-dev \
  --enabled \
  --region us-east-1

# Associate API key with usage plan (if using)
aws apigateway create-usage-plan-key \
  --usage-plan-id $USAGE_PLAN_ID \
  --key-id $API_KEY_ID \
  --key-type API_KEY
```

### 3. Configure Custom Domain (Optional)

```bash
# Create custom domain name
aws apigateway create-domain-name \
  --domain-name api.zapier.com \
  --certificate-arn arn:aws:acm:us-east-1:123456789012:certificate/xxx \
  --endpoint-configuration types=REGIONAL

# Create base path mapping
aws apigateway create-base-path-mapping \
  --domain-name api.zapier.com \
  --rest-api-id $API_ID \
  --stage dev \
  --base-path v1/triggers
```

### 4. Update DNS Records

Add CNAME record pointing to API Gateway domain:
```
api.zapier.com -> xxxxx.execute-api.us-east-1.amazonaws.com
```

## Monitoring and Observability

### 1. CloudWatch Dashboards

```bash
# Create CloudWatch dashboard
aws cloudwatch put-dashboard \
  --dashboard-name zapier-triggers-dev \
  --dashboard-body file://dashboard.json
```

**Sample dashboard.json:**
```json
{
  "widgets": [
    {
      "type": "metric",
      "properties": {
        "metrics": [
          ["AWS/Lambda", "Invocations", {"stat": "Sum"}],
          [".", "Errors", {"stat": "Sum"}],
          [".", "Duration", {"stat": "Average"}]
        ],
        "period": 300,
        "stat": "Average",
        "region": "us-east-1",
        "title": "Lambda Metrics"
      }
    }
  ]
}
```

### 2. CloudWatch Alarms

```bash
# Create alarm for Lambda errors
aws cloudwatch put-metric-alarm \
  --alarm-name zapier-triggers-lambda-errors \
  --alarm-description "Alert on Lambda errors" \
  --metric-name Errors \
  --namespace AWS/Lambda \
  --statistic Sum \
  --period 300 \
  --evaluation-periods 1 \
  --threshold 10 \
  --comparison-operator GreaterThanThreshold \
  --alarm-actions arn:aws:sns:us-east-1:123456789012:alerts

# Create alarm for API Gateway 5xx errors
aws cloudwatch put-metric-alarm \
  --alarm-name zapier-triggers-api-5xx \
  --alarm-description "Alert on API 5xx errors" \
  --metric-name 5XXError \
  --namespace AWS/ApiGateway \
  --statistic Sum \
  --period 60 \
  --evaluation-periods 2 \
  --threshold 5 \
  --comparison-operator GreaterThanThreshold \
  --alarm-actions arn:aws:sns:us-east-1:123456789012:alerts

# Create alarm for SQS DLQ messages
aws cloudwatch put-metric-alarm \
  --alarm-name zapier-triggers-dlq-messages \
  --alarm-description "Alert on DLQ messages" \
  --metric-name ApproximateNumberOfMessagesVisible \
  --namespace AWS/SQS \
  --statistic Average \
  --period 300 \
  --evaluation-periods 1 \
  --threshold 1 \
  --comparison-operator GreaterThanThreshold \
  --alarm-actions arn:aws:sns:us-east-1:123456789012:alerts
```

### 3. Enable X-Ray Tracing

```bash
# Enable X-Ray for Lambda
aws lambda update-function-configuration \
  --function-name zapier-triggers-api-dev \
  --tracing-config Mode=Active

# Enable X-Ray for API Gateway
aws apigatewayv2 update-stage \
  --api-id $API_ID \
  --stage-name dev \
  --tracing-config Mode=Active
```

### 4. Configure Log Retention

```bash
# Set CloudWatch Logs retention
aws logs put-retention-policy \
  --log-group-name /aws/lambda/zapier-triggers-api-dev \
  --retention-in-days 30

# For production, use longer retention
aws logs put-retention-policy \
  --log-group-name /aws/lambda/zapier-triggers-api-prod \
  --retention-in-days 90
```

### 5. Enable CloudWatch Insights

```bash
# Query Lambda logs
aws logs start-query \
  --log-group-name /aws/lambda/zapier-triggers-api-dev \
  --start-time $(date -u -d '1 hour ago' +%s) \
  --end-time $(date -u +%s) \
  --query-string 'fields @timestamp, @message | filter @message like /ERROR/ | sort @timestamp desc | limit 20'
```

## Troubleshooting

### Common Issues

#### 1. CDK Bootstrap Errors

**Error**: `Need to perform AWS calls for account XXX, but no credentials configured`

**Solution**:
```bash
# Configure AWS credentials
aws configure

# Or use environment variables
export AWS_ACCESS_KEY_ID=your-access-key
export AWS_SECRET_ACCESS_KEY=your-secret-key
export AWS_DEFAULT_REGION=us-east-1
```

#### 2. Stack Already Exists

**Error**: `Stack [name] already exists`

**Solution**:
```bash
# Check existing stack
aws cloudformation describe-stacks --stack-name TriggerApiStack-dev

# Delete existing stack if needed
cdk destroy TriggerApiStack-dev

# Redeploy
cdk deploy TriggerApiStack-dev
```

#### 3. Lambda Deployment Package Too Large

**Error**: `Unzipped size must be smaller than 262144000 bytes`

**Solution**:
```bash
# Use Lambda layers for dependencies
# Or exclude unnecessary files in cdk.json
```

#### 4. API Gateway Throttling

**Error**: `Rate exceeded` or `Too Many Requests`

**Solution**:
```bash
# Increase throttling limits
aws apigateway update-stage \
  --rest-api-id $API_ID \
  --stage-name dev \
  --patch-operations \
    op=replace,path=/throttle/rateLimit,value=10000 \
    op=replace,path=/throttle/burstLimit,value=5000
```

#### 5. DynamoDB Throttling

**Error**: `ProvisionedThroughputExceededException`

**Solution**:
```bash
# Switch to on-demand billing mode
aws dynamodb update-table \
  --table-name zapier-triggers-events-dev \
  --billing-mode PAY_PER_REQUEST

# Or increase provisioned capacity
aws dynamodb update-table \
  --table-name zapier-triggers-events-dev \
  --provisioned-throughput ReadCapacityUnits=100,WriteCapacityUnits=100
```

### Debug Commands

```bash
# View Lambda logs in real-time
aws logs tail /aws/lambda/zapier-triggers-api-dev --follow

# Get Lambda function details
aws lambda get-function --function-name zapier-triggers-api-dev

# List API Gateway stages
aws apigateway get-stages --rest-api-id $API_ID

# Check SQS queue attributes
aws sqs get-queue-attributes \
  --queue-url $QUEUE_URL \
  --attribute-names All

# Query DynamoDB table
aws dynamodb scan \
  --table-name zapier-triggers-events-dev \
  --limit 10
```

## Rollback Procedures

### Automatic Rollback

CDK automatically rolls back failed deployments. To manually rollback:

### 1. Rollback to Previous Version

```bash
# List CloudFormation stack events
aws cloudformation describe-stack-events \
  --stack-name TriggerApiStack-dev

# Rollback stack
aws cloudformation cancel-update-stack \
  --stack-name TriggerApiStack-dev
```

### 2. Deploy Previous Git Version

```bash
# Find previous version
git log --oneline

# Checkout previous version
git checkout v1.0.0

# Deploy previous version
cdk deploy --all --context environment=prod
```

### 3. Lambda Version Rollback

```bash
# List Lambda versions
aws lambda list-versions-by-function \
  --function-name zapier-triggers-api-prod

# Update alias to point to previous version
aws lambda update-alias \
  --function-name zapier-triggers-api-prod \
  --name live \
  --function-version 5  # Previous working version
```

### 4. Blue-Green Deployment

```bash
# Deploy to new stack
cdk deploy TriggerApiStack-prod-v2

# Update DNS to point to new API Gateway
# Monitor for issues

# If successful, delete old stack
cdk destroy TriggerApiStack-prod

# If issues, revert DNS to old stack
```

## Production Checklist

### Pre-Deployment

- [ ] All tests passing (`pytest`)
- [ ] Code review completed
- [ ] Security scan completed
- [ ] Load testing completed
- [ ] Secrets stored in AWS Secrets Manager
- [ ] Environment variables configured
- [ ] CDK diff reviewed and approved
- [ ] Rollback plan documented
- [ ] Monitoring dashboards created
- [ ] Alarms configured
- [ ] On-call team notified

### Deployment

- [ ] Create deployment tag (`git tag v1.x.x`)
- [ ] Deploy to staging first
- [ ] Run smoke tests on staging
- [ ] Deploy to production during maintenance window
- [ ] Verify health endpoint
- [ ] Run smoke tests on production
- [ ] Monitor metrics for 30 minutes
- [ ] Update documentation

### Post-Deployment

- [ ] Verify all endpoints responding
- [ ] Check CloudWatch metrics
- [ ] Review CloudWatch logs for errors
- [ ] Test event ingestion
- [ ] Verify SQS queue processing
- [ ] Check DynamoDB writes
- [ ] Monitor alarm status
- [ ] Update runbook if needed
- [ ] Notify stakeholders of completion

### Production Settings

**Lambda Configuration:**
- Memory: 512-1024 MB
- Timeout: 30 seconds
- Reserved concurrency: Set based on load
- Environment: Production

**API Gateway:**
- Rate limit: Based on expected traffic
- Burst limit: 2x rate limit
- Throttling: Enabled
- CORS: Specific origins only
- API key required: Yes

**DynamoDB:**
- Billing mode: On-demand (or provisioned with auto-scaling)
- Point-in-time recovery: Enabled
- Backup: Daily automated backups
- Encryption: Enabled with KMS

**SQS:**
- Message retention: 14 days
- Visibility timeout: 5 minutes
- Dead letter queue: Configured
- Max receive count: 5-8

**CloudWatch:**
- Log retention: 90 days
- Alarms: All critical metrics
- Dashboard: Created and shared
- X-Ray: Enabled

## Cost Optimization

### 1. Right-Size Resources

```bash
# Monitor Lambda memory usage
aws cloudwatch get-metric-statistics \
  --namespace AWS/Lambda \
  --metric-name MemoryUtilization \
  --dimensions Name=FunctionName,Value=zapier-triggers-api-prod \
  --start-time $(date -u -d '7 days ago' --iso-8601) \
  --end-time $(date -u --iso-8601) \
  --period 86400 \
  --statistics Average
```

### 2. Enable Cost Allocation Tags

```bash
# Tag resources
aws resourcegroupstaggingapi tag-resources \
  --resource-arn-list $LAMBDA_ARN \
  --tags Environment=prod,Service=triggers-api,CostCenter=engineering
```

### 3. Set Up Budget Alerts

```bash
# Create budget
aws budgets create-budget \
  --account-id 123456789012 \
  --budget file://budget.json \
  --notifications-with-subscribers file://notifications.json
```

## Security Hardening

### 1. Enable VPC for Lambda (if needed)

```bash
# Update Lambda VPC configuration
aws lambda update-function-configuration \
  --function-name zapier-triggers-api-prod \
  --vpc-config SubnetIds=subnet-xxx,subnet-yyy,SecurityGroupIds=sg-zzz
```

### 2. Rotate Secrets Regularly

```bash
# Rotate API key (example script)
NEW_KEY=$(python -c "import secrets; print('sk_live_' + secrets.token_urlsafe(32))")

aws secretsmanager update-secret \
  --secret-id zapier-triggers/prod/api-key \
  --secret-string "$NEW_KEY"

# Update Lambda environment variable
aws lambda update-function-configuration \
  --function-name zapier-triggers-api-prod \
  --environment "Variables={API_KEY=$NEW_KEY}"
```

### 3. Enable WAF

```bash
# Create WAF Web ACL
aws wafv2 create-web-acl \
  --name zapier-triggers-waf \
  --scope REGIONAL \
  --default-action Allow={} \
  --rules file://waf-rules.json

# Associate with API Gateway
aws wafv2 associate-web-acl \
  --web-acl-arn $WAF_ARN \
  --resource-arn $API_GATEWAY_ARN
```

## Maintenance

### Regular Tasks

**Daily:**
- Review CloudWatch dashboards
- Check alarm status
- Review error logs

**Weekly:**
- Review cost reports
- Check DLQ messages
- Update dependencies

**Monthly:**
- Rotate secrets
- Review IAM policies
- Update CDK and dependencies
- Review and optimize costs

**Quarterly:**
- Security audit
- Load testing
- Disaster recovery drill
- Update documentation

## Support

For deployment issues:
- Check CloudWatch Logs
- Review CDK documentation
- Contact DevOps team
- Email: devops@zapier.com
