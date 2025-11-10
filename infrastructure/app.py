#!/usr/bin/env python3
"""CDK Application entry point for Zapier Triggers API."""

import os
from aws_cdk import App, Environment, Tags
from stacks import StorageStack, QueueStack, ApiStack

# Configuration
ENVIRONMENT = os.getenv("ENVIRONMENT", "dev")
AWS_ACCOUNT = os.getenv("CDK_DEFAULT_ACCOUNT")
AWS_REGION = os.getenv("CDK_DEFAULT_REGION", "us-east-1")
ALARM_EMAIL = os.getenv("ALARM_EMAIL")  # Optional

app = App()

# Define AWS environment
env = Environment(account=AWS_ACCOUNT, region=AWS_REGION)

# Create Storage Stack (DynamoDB)
storage_stack = StorageStack(
    app,
    f"ZapierTriggersStorageStack-{ENVIRONMENT}",
    environment=ENVIRONMENT,
    alarm_email=ALARM_EMAIL,
    env=env,
    description="DynamoDB tables and storage layer for Zapier Triggers API",
)

# Create Queue Stack (SQS + Processor Lambda)
queue_stack = QueueStack(
    app,
    f"ZapierTriggersQueueStack-{ENVIRONMENT}",
    events_table=storage_stack.events_table,
    environment=ENVIRONMENT,
    alarm_email=ALARM_EMAIL,
    env=env,
    description="SQS queues and event processor for Zapier Triggers API",
)

# Create API Stack (API Gateway + API Lambda)
api_stack = ApiStack(
    app,
    f"ZapierTriggersApiStack-{ENVIRONMENT}",
    events_queue=queue_stack.events_queue,
    events_table=storage_stack.events_table,
    environment=ENVIRONMENT,
    alarm_email=ALARM_EMAIL,
    env=env,
    description="API Gateway and Lambda function for Zapier Triggers API",
)

# Add stack dependencies
queue_stack.add_dependency(storage_stack)
api_stack.add_dependency(storage_stack)
api_stack.add_dependency(queue_stack)

# Global tags
Tags.of(app).add("Project", "zapier-triggers-api")
Tags.of(app).add("ManagedBy", "AWS-CDK")
Tags.of(app).add("Environment", ENVIRONMENT)

app.synth()
