"""API Stack - API Gateway, Lambda function with Powertools, and monitoring."""

from aws_cdk import (
    Stack,
    Duration,
    Tags,
    CfnOutput,
    aws_lambda as lambda_,
    aws_apigatewayv2 as apigw,
    aws_apigatewayv2_integrations as apigw_integrations,
    aws_sqs as sqs,
    aws_dynamodb as dynamodb,
    aws_logs as logs,
    aws_cloudwatch as cloudwatch,
    aws_cloudwatch_actions as cw_actions,
    aws_sns as sns,
    aws_sns_subscriptions as sns_subscriptions,
    aws_iam as iam,
    aws_secretsmanager as secretsmanager,
)
from constructs import Construct


class ApiStack(Stack):
    """Stack for API Gateway and Lambda function with monitoring."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        events_queue: sqs.Queue,
        events_table: dynamodb.Table,
        environment: str = "dev",
        alarm_email: str = None,
        **kwargs
    ) -> None:
        """Initialize the API Stack.

        Args:
            scope: CDK app or parent construct
            construct_id: Stack identifier
            events_queue: SQS queue for event ingestion
            events_table: DynamoDB table for event storage
            environment: Deployment environment (dev/staging/prod)
            alarm_email: Email address for CloudWatch alarm notifications
            **kwargs: Additional stack arguments
        """
        super().__init__(scope, construct_id, **kwargs)

        # Create API key secret
        api_key_secret = secretsmanager.Secret(
            self,
            "ApiKeySecret",
            secret_name=f"zapier-triggers-api-key-{environment}",
            description="API key for Zapier Triggers API authentication",
            generate_secret_string=secretsmanager.SecretStringGenerator(
                exclude_punctuation=True, password_length=32
            ),
        )

        # Lambda Powertools layer ARN (update with correct region/version)
        # https://docs.powertools.aws.dev/lambda/python/latest/#lambda-layer
        powertools_layer_arn = (
            f"arn:aws:lambda:{self.region}:017000801446:layer:AWSLambdaPowertoolsPythonV2:59"
        )

        powertools_layer = lambda_.LayerVersion.from_layer_version_arn(
            self, "PowertoolsLayer", powertools_layer_arn
        )

        # Create API Lambda function
        self.api_function = lambda_.Function(
            self,
            "ApiFunction",
            function_name=f"zapier-triggers-api-{environment}",
            runtime=lambda_.Runtime.PYTHON_3_11,
            handler="index.handler",
            code=lambda_.Code.from_inline(
                """
import json
import os
import boto3
import hashlib
import hmac
from datetime import datetime
from uuid import uuid4
from decimal import Decimal

sqs = boto3.client('sqs')
dynamodb = boto3.resource('dynamodb')
secretsmanager = boto3.client('secretsmanager')

QUEUE_URL = os.environ['EVENTS_QUEUE_URL']
TABLE_NAME = os.environ['EVENTS_TABLE_NAME']
API_KEY_SECRET_ARN = os.environ['API_KEY_SECRET_ARN']

# Cache API key
_api_key_cache = None

def convert_decimals(obj):
    \"\"\"Convert DynamoDB Decimal types to native Python types for JSON serialization.\"\"\"
    if isinstance(obj, list):
        return [convert_decimals(i) for i in obj]
    elif isinstance(obj, dict):
        return {k: convert_decimals(v) for k, v in obj.items()}
    elif isinstance(obj, Decimal):
        # Convert to int if it's a whole number, otherwise float
        if obj % 1 == 0:
            return int(obj)
        else:
            return float(obj)
    else:
        return obj

def get_api_key():
    global _api_key_cache
    if _api_key_cache is None:
        response = secretsmanager.get_secret_value(SecretId=API_KEY_SECRET_ARN)
        _api_key_cache = response['SecretString']
    return _api_key_cache

def verify_api_key(event):
    \"\"\"Verify API key from headers.\"\"\"
    headers = event.get('headers', {})
    api_key = headers.get('x-api-key', '')
    expected_key = get_api_key()
    return hmac.compare_digest(api_key, expected_key)

def handler(event, context):
    \"\"\"FastAPI-style handler for API Gateway HTTP API.\"\"\"
    print(f"Received event: {json.dumps(event)}")

    # Parse request
    path = event.get('rawPath', '')
    method = event.get('requestContext', {}).get('http', {}).get('method', '')

    # Verify API key
    if not verify_api_key(event):
        return {
            'statusCode': 401,
            'headers': {'Content-Type': 'application/json'},
            'body': json.dumps({'error': 'Unauthorized - Invalid API key'})
        }

    # Route: POST /events
    if path == '/events' and method == 'POST':
        return handle_post_events(event)

    # Route: GET /inbox
    elif path == '/inbox' and method == 'GET':
        return handle_get_inbox(event)

    # Route: POST /ack
    elif path == '/ack' and method == 'POST':
        return handle_post_ack(event)

    # Route: GET /health
    elif path == '/health' and method == 'GET':
        return {
            'statusCode': 200,
            'headers': {'Content-Type': 'application/json'},
            'body': json.dumps({'status': 'healthy', 'service': 'zapier-triggers-api'})
        }

    # 404 for unknown routes
    return {
        'statusCode': 404,
        'headers': {'Content-Type': 'application/json'},
        'body': json.dumps({'error': 'Not found'})
    }

def handle_post_events(event):
    \"\"\"Handle POST /events - Ingest event to SQS.\"\"\"
    try:
        # Parse body
        body = json.loads(event.get('body', '{}'))
        headers = event.get('headers', {})

        # Extract data
        connection_id = body.get('connection_id')
        payload = body.get('payload', {})
        idempotency_key = headers.get('idempotency-key', str(uuid4()))

        # Validate required fields
        if not connection_id:
            return {
                'statusCode': 400,
                'headers': {'Content-Type': 'application/json'},
                'body': json.dumps({'error': 'connection_id is required'})
            }

        # Generate event ID
        event_id = str(uuid4())

        # Create message
        message = {
            'event_id': event_id,
            'connection_id': connection_id,
            'idempotency_key': idempotency_key,
            'payload': payload,
            'timestamp': datetime.utcnow().isoformat()
        }

        # Send to SQS FIFO
        sqs.send_message(
            QueueUrl=QUEUE_URL,
            MessageBody=json.dumps(message),
            MessageGroupId=connection_id,
            MessageDeduplicationId=idempotency_key
        )

        # Fast ack with 202 Accepted
        return {
            'statusCode': 202,
            'headers': {'Content-Type': 'application/json'},
            'body': json.dumps({
                'event_id': event_id,
                'status': 'accepted',
                'message': 'Event queued for processing'
            })
        }

    except Exception as e:
        print(f"Error handling POST /events: {str(e)}")
        return {
            'statusCode': 500,
            'headers': {'Content-Type': 'application/json'},
            'body': json.dumps({'error': 'Internal server error'})
        }

def handle_get_inbox(event):
    \"\"\"Handle GET /inbox - List undelivered events with retry information.\"\"\"
    try:
        # Parse query parameters
        query_params = event.get('queryStringParameters', {}) or {}
        connection_id = query_params.get('connection_id')
        status = query_params.get('status')  # Don't default to 'pending'

        if not connection_id:
            return {
                'statusCode': 400,
                'headers': {'Content-Type': 'application/json'},
                'body': json.dumps({'error': 'connection_id is required'})
            }

        # Query DynamoDB
        table = dynamodb.Table(TABLE_NAME)

        # If status is provided, filter by status using GSI
        if status:
            response = table.query(
                IndexName='connection-status-index',
                KeyConditionExpression='connection_id = :conn_id AND #status = :status',
                ExpressionAttributeNames={'#status': 'status'},
                ExpressionAttributeValues={
                    ':conn_id': connection_id,
                    ':status': status
                },
                Limit=100
            )
        else:
            # No status filter - query all events for this connection_id
            response = table.query(
                KeyConditionExpression='connection_id = :conn_id',
                ExpressionAttributeValues={
                    ':conn_id': connection_id
                },
                Limit=100
            )

        events = response.get('Items', [])

        # Ensure retry fields are included in response
        for evt in events:
            # Set default values for retry fields if not present
            if 'retry_count' not in evt:
                evt['retry_count'] = 0
            if 'max_retries' not in evt:
                evt['max_retries'] = 5
            if 'last_retry_at' not in evt:
                evt['last_retry_at'] = None
            if 'retry_errors' not in evt:
                evt['retry_errors'] = []

        # Convert all Decimal types before JSON serialization
        events = convert_decimals(events)

        return {
            'statusCode': 200,
            'headers': {'Content-Type': 'application/json'},
            'body': json.dumps({
                'events': events,
                'count': len(events)
            })
        }

    except Exception as e:
        print(f"Error handling GET /inbox: {str(e)}")
        return {
            'statusCode': 500,
            'headers': {'Content-Type': 'application/json'},
            'body': json.dumps({'error': 'Internal server error'})
        }

def handle_post_ack(event):
    \"\"\"Handle POST /ack - Acknowledge event delivery.\"\"\"
    try:
        # Parse body
        body = json.loads(event.get('body', '{}'))
        event_id = body.get('event_id')
        connection_id = body.get('connection_id')

        if not event_id or not connection_id:
            return {
                'statusCode': 400,
                'headers': {'Content-Type': 'application/json'},
                'body': json.dumps({'error': 'event_id and connection_id are required'})
            }

        # Update event status in DynamoDB
        table = dynamodb.Table(TABLE_NAME)
        table.update_item(
            Key={
                'connection_id': connection_id,
                'event_id': event_id
            },
            UpdateExpression='SET #status = :status, updated_at = :updated',
            ExpressionAttributeNames={'#status': 'status'},
            ExpressionAttributeValues={
                ':status': 'delivered',
                ':updated': datetime.utcnow().isoformat()
            }
        )

        return {
            'statusCode': 200,
            'headers': {'Content-Type': 'application/json'},
            'body': json.dumps({
                'event_id': event_id,
                'status': 'acknowledged'
            })
        }

    except Exception as e:
        print(f"Error handling POST /ack: {str(e)}")
        return {
            'statusCode': 500,
            'headers': {'Content-Type': 'application/json'},
            'body': json.dumps({'error': 'Internal server error'})
        }
"""
            ),
            timeout=Duration.seconds(30),
            memory_size=1024,
            environment={
                "EVENTS_QUEUE_URL": events_queue.queue_url,
                "EVENTS_TABLE_NAME": events_table.table_name,
                "API_KEY_SECRET_ARN": api_key_secret.secret_arn,
                "ENVIRONMENT": environment,
                "POWERTOOLS_SERVICE_NAME": "triggers-api",
                "POWERTOOLS_METRICS_NAMESPACE": "ZapierTriggersAPI",
                "LOG_LEVEL": "INFO",
            },
            log_retention=logs.RetentionDays.ONE_WEEK,
            layers=[powertools_layer],
            reserved_concurrent_executions=50,
        )

        # Grant permissions
        events_queue.grant_send_messages(self.api_function)
        events_table.grant_read_write_data(self.api_function)
        api_key_secret.grant_read(self.api_function)

        # Create HTTP API Gateway
        self.http_api = apigw.HttpApi(
            self,
            "HttpApi",
            api_name=f"zapier-triggers-api-{environment}",
            description="Zapier Triggers API for event ingestion and delivery",
            cors_preflight=apigw.CorsPreflightOptions(
                allow_origins=["*"],
                allow_methods=[apigw.CorsHttpMethod.GET, apigw.CorsHttpMethod.POST],
                allow_headers=["Content-Type", "X-Api-Key", "Idempotency-Key"],
                max_age=Duration.hours(1),
            ),
        )

        # Create Lambda integration
        lambda_integration = apigw_integrations.HttpLambdaIntegration(
            "LambdaIntegration", self.api_function
        )

        # Add routes
        self.http_api.add_routes(
            path="/events",
            methods=[apigw.HttpMethod.POST],
            integration=lambda_integration,
        )

        self.http_api.add_routes(
            path="/inbox",
            methods=[apigw.HttpMethod.GET],
            integration=lambda_integration,
        )

        self.http_api.add_routes(
            path="/ack",
            methods=[apigw.HttpMethod.POST],
            integration=lambda_integration,
        )

        self.http_api.add_routes(
            path="/health",
            methods=[apigw.HttpMethod.GET],
            integration=lambda_integration,
        )

        # Create SNS topic for alarms if email is provided
        alarm_topic = None
        if alarm_email:
            alarm_topic = sns.Topic(
                self, "ApiAlarmTopic", display_name="Zapier Triggers API Alarms"
            )
            alarm_topic.add_subscription(
                sns_subscriptions.EmailSubscription(alarm_email)
            )

        # CloudWatch Alarms

        # 5xx error rate alarm
        error_5xx_alarm = cloudwatch.Alarm(
            self,
            "Api5xxErrorAlarm",
            metric=cloudwatch.Metric(
                namespace="AWS/ApiGateway",
                metric_name="5XXError",
                dimensions_map={"ApiId": self.http_api.http_api_id},
                statistic="Sum",
                period=Duration.minutes(5),
            ),
            threshold=10,
            evaluation_periods=2,
            datapoints_to_alarm=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_description="High 5xx error rate in API Gateway",
            alarm_name=f"zapier-triggers-{environment}-api-5xx-errors",
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )

        # 4xx error rate alarm
        error_4xx_alarm = cloudwatch.Alarm(
            self,
            "Api4xxErrorAlarm",
            metric=cloudwatch.Metric(
                namespace="AWS/ApiGateway",
                metric_name="4XXError",
                dimensions_map={"ApiId": self.http_api.http_api_id},
                statistic="Sum",
                period=Duration.minutes(5),
            ),
            threshold=100,
            evaluation_periods=2,
            datapoints_to_alarm=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_description="High 4xx error rate in API Gateway",
            alarm_name=f"zapier-triggers-{environment}-api-4xx-errors",
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )

        # P99 latency alarm
        latency_p99_alarm = cloudwatch.Alarm(
            self,
            "ApiLatencyP99Alarm",
            metric=cloudwatch.Metric(
                namespace="AWS/ApiGateway",
                metric_name="Latency",
                dimensions_map={"ApiId": self.http_api.http_api_id},
                statistic="p99",
                period=Duration.minutes(5),
            ),
            threshold=100,  # 100ms
            evaluation_periods=2,
            datapoints_to_alarm=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_description="P99 latency exceeds 100ms",
            alarm_name=f"zapier-triggers-{environment}-api-latency-p99",
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )

        # Lambda error alarm
        lambda_error_alarm = cloudwatch.Alarm(
            self,
            "LambdaErrorAlarm",
            metric=self.api_function.metric_errors(statistic="Sum"),
            threshold=5,
            evaluation_periods=2,
            datapoints_to_alarm=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_description="API Lambda function errors",
            alarm_name=f"zapier-triggers-{environment}-api-lambda-errors",
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )

        # Lambda throttle alarm
        lambda_throttle_alarm = cloudwatch.Alarm(
            self,
            "LambdaThrottleAlarm",
            metric=self.api_function.metric_throttles(statistic="Sum"),
            threshold=1,
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_description="API Lambda function throttling",
            alarm_name=f"zapier-triggers-{environment}-api-lambda-throttles",
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )

        # Add alarm actions if topic is available
        if alarm_topic:
            error_5xx_alarm.add_alarm_action(cw_actions.SnsAction(alarm_topic))
            error_4xx_alarm.add_alarm_action(cw_actions.SnsAction(alarm_topic))
            latency_p99_alarm.add_alarm_action(cw_actions.SnsAction(alarm_topic))
            lambda_error_alarm.add_alarm_action(cw_actions.SnsAction(alarm_topic))
            lambda_throttle_alarm.add_alarm_action(cw_actions.SnsAction(alarm_topic))

        # Create CloudWatch Dashboard
        dashboard = cloudwatch.Dashboard(
            self,
            "ZapierTriggersDashboard",
            dashboard_name=f"zapier-triggers-{environment}",
        )

        # Row 1: API Gateway Metrics
        dashboard.add_widgets(
            cloudwatch.GraphWidget(
                title="API Gateway - Request Count",
                left=[
                    cloudwatch.Metric(
                        namespace="AWS/ApiGateway",
                        metric_name="Count",
                        dimensions_map={"ApiId": self.http_api.http_api_id},
                        statistic="Sum",
                        period=Duration.minutes(1),
                        label="Total Requests",
                    )
                ],
                width=8,
                height=6,
            ),
            cloudwatch.GraphWidget(
                title="API Gateway - Error Rates",
                left=[
                    cloudwatch.Metric(
                        namespace="AWS/ApiGateway",
                        metric_name="4XXError",
                        dimensions_map={"ApiId": self.http_api.http_api_id},
                        statistic="Sum",
                        period=Duration.minutes(1),
                        label="4xx Errors",
                        color=cloudwatch.Color.ORANGE,
                    ),
                    cloudwatch.Metric(
                        namespace="AWS/ApiGateway",
                        metric_name="5XXError",
                        dimensions_map={"ApiId": self.http_api.http_api_id},
                        statistic="Sum",
                        period=Duration.minutes(1),
                        label="5xx Errors",
                        color=cloudwatch.Color.RED,
                    ),
                ],
                width=8,
                height=6,
            ),
            cloudwatch.GraphWidget(
                title="API Gateway - Latency",
                left=[
                    cloudwatch.Metric(
                        namespace="AWS/ApiGateway",
                        metric_name="Latency",
                        dimensions_map={"ApiId": self.http_api.http_api_id},
                        statistic="Average",
                        period=Duration.minutes(1),
                        label="Avg Latency",
                        color=cloudwatch.Color.BLUE,
                    ),
                    cloudwatch.Metric(
                        namespace="AWS/ApiGateway",
                        metric_name="Latency",
                        dimensions_map={"ApiId": self.http_api.http_api_id},
                        statistic="p99",
                        period=Duration.minutes(1),
                        label="P99 Latency",
                        color=cloudwatch.Color.PURPLE,
                    ),
                ],
                width=8,
                height=6,
                left_y_axis=cloudwatch.YAxisProps(label="Milliseconds"),
            ),
        )

        # Row 2: Lambda Metrics
        dashboard.add_widgets(
            cloudwatch.GraphWidget(
                title="API Lambda - Invocations & Errors",
                left=[
                    self.api_function.metric_invocations(
                        statistic="Sum",
                        period=Duration.minutes(1),
                        label="Invocations",
                        color=cloudwatch.Color.GREEN,
                    ),
                ],
                right=[
                    self.api_function.metric_errors(
                        statistic="Sum",
                        period=Duration.minutes(1),
                        label="Errors",
                        color=cloudwatch.Color.RED,
                    ),
                    self.api_function.metric_throttles(
                        statistic="Sum",
                        period=Duration.minutes(1),
                        label="Throttles",
                        color=cloudwatch.Color.ORANGE,
                    ),
                ],
                width=8,
                height=6,
            ),
            cloudwatch.GraphWidget(
                title="API Lambda - Duration",
                left=[
                    self.api_function.metric_duration(
                        statistic="Average",
                        period=Duration.minutes(1),
                        label="Avg Duration",
                        color=cloudwatch.Color.BLUE,
                    ),
                    self.api_function.metric_duration(
                        statistic="p99",
                        period=Duration.minutes(1),
                        label="P99 Duration",
                        color=cloudwatch.Color.PURPLE,
                    ),
                ],
                width=8,
                height=6,
                left_y_axis=cloudwatch.YAxisProps(label="Milliseconds"),
            ),
            cloudwatch.GraphWidget(
                title="API Lambda - Concurrent Executions",
                left=[
                    self.api_function.metric_all_concurrent_executions(
                        statistic="Maximum",
                        period=Duration.minutes(1),
                        label="Concurrent Executions",
                        color=cloudwatch.Color.GREEN,
                    ),
                ],
                width=8,
                height=6,
            ),
        )

        # Row 3: Alarm Status
        dashboard.add_widgets(
            cloudwatch.AlarmStatusWidget(
                title="Alarm Status - API Gateway",
                alarms=[
                    error_5xx_alarm,
                    error_4xx_alarm,
                    latency_p99_alarm,
                ],
                width=12,
                height=3,
            ),
            cloudwatch.AlarmStatusWidget(
                title="Alarm Status - Lambda",
                alarms=[
                    lambda_error_alarm,
                    lambda_throttle_alarm,
                ],
                width=12,
                height=3,
            ),
        )

        # Apply tags
        Tags.of(self).add("Environment", environment)
        Tags.of(self).add("Service", "zapier-triggers-api")
        Tags.of(self).add("Component", "api")

        # Outputs
        CfnOutput(
            self,
            "ApiEndpoint",
            value=self.http_api.url or "N/A",
            description="API Gateway endpoint URL",
        )

        CfnOutput(
            self,
            "ApiKeySecretArn",
            value=api_key_secret.secret_arn,
            description="API Key secret ARN (retrieve from Secrets Manager)",
        )

        CfnOutput(
            self,
            "ApiFunctionName",
            value=self.api_function.function_name,
            description="API Lambda function name",
        )
