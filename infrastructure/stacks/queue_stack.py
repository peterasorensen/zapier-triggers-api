"""Queue Stack - SQS FIFO queues with DLQ, processor Lambda, and monitoring."""

from aws_cdk import (
    Stack,
    Duration,
    Tags,
    aws_sqs as sqs,
    aws_lambda as lambda_,
    aws_lambda_event_sources as lambda_events,
    aws_dynamodb as dynamodb,
    aws_logs as logs,
    aws_cloudwatch as cloudwatch,
    aws_cloudwatch_actions as cw_actions,
    aws_sns as sns,
    aws_sns_subscriptions as sns_subscriptions,
    aws_iam as iam,
)
from constructs import Construct


class QueueStack(Stack):
    """Stack for SQS queues and event processor with monitoring."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        events_table: dynamodb.Table,
        environment: str = "dev",
        alarm_email: str = None,
        **kwargs
    ) -> None:
        """Initialize the Queue Stack.

        Args:
            scope: CDK app or parent construct
            construct_id: Stack identifier
            events_table: DynamoDB table for storing events
            environment: Deployment environment (dev/staging/prod)
            alarm_email: Email address for CloudWatch alarm notifications
            **kwargs: Additional stack arguments
        """
        super().__init__(scope, construct_id, **kwargs)

        # Create Dead Letter Queue (FIFO)
        self.dlq = sqs.Queue(
            self,
            "EventsDLQ",
            queue_name=f"zapier-triggers-events-dlq-{environment}.fifo",
            fifo=True,
            content_based_deduplication=True,
            retention_period=Duration.days(14),
            visibility_timeout=Duration.seconds(300),
        )

        # Create main SQS FIFO queue
        self.events_queue = sqs.Queue(
            self,
            "EventsQueue",
            queue_name=f"zapier-triggers-events-{environment}.fifo",
            fifo=True,
            content_based_deduplication=True,
            visibility_timeout=Duration.seconds(30),
            retention_period=Duration.days(4),
            dead_letter_queue=sqs.DeadLetterQueue(
                max_receive_count=5, queue=self.dlq
            ),
        )

        # Create Lambda function for event processing
        self.processor_function = lambda_.Function(
            self,
            "EventProcessor",
            function_name=f"zapier-triggers-event-processor-{environment}",
            runtime=lambda_.Runtime.PYTHON_3_11,
            handler="index.handler",
            code=lambda_.Code.from_inline(
                """
import json
import os
import boto3
from datetime import datetime
from decimal import Decimal

dynamodb = boto3.resource('dynamodb')
table_name = os.environ['EVENTS_TABLE_NAME']
table = dynamodb.Table(table_name)

def handler(event, context):
    \"\"\"Process events from SQS and persist to DynamoDB.\"\"\"
    print(f"Processing {len(event['Records'])} records")

    for record in event['Records']:
        try:
            # Parse message body
            body = json.loads(record['body'])

            # Extract event data
            event_id = body.get('event_id')
            connection_id = body.get('connection_id')
            idempotency_key = body.get('idempotency_key')
            payload = body.get('payload', {})

            # Prepare item for DynamoDB
            item = {
                'event_id': event_id,
                'connection_id': connection_id,
                'idempotency_key': idempotency_key,
                'status': 'pending',
                'payload': payload,
                'created_at': datetime.utcnow().isoformat(),
                'updated_at': datetime.utcnow().isoformat(),
                'sqs_message_id': record['messageId'],
            }

            # Conditional write for idempotency
            try:
                table.put_item(
                    Item=item,
                    ConditionExpression='attribute_not_exists(event_id)'
                )
                print(f"Successfully processed event: {event_id}")
            except dynamodb.meta.client.exceptions.ConditionalCheckFailedException:
                print(f"Event already exists (idempotent): {event_id}")

        except Exception as e:
            print(f"Error processing record: {str(e)}")
            print(f"Record: {json.dumps(record)}")
            raise  # Re-raise to send to DLQ after retries

    return {
        'statusCode': 200,
        'body': json.dumps({'processed': len(event['Records'])})
    }
"""
            ),
            timeout=Duration.seconds(30),
            memory_size=512,
            environment={
                "EVENTS_TABLE_NAME": events_table.table_name,
                "ENVIRONMENT": environment,
                "POWERTOOLS_SERVICE_NAME": "event-processor",
                "LOG_LEVEL": "INFO",
            },
            log_retention=logs.RetentionDays.ONE_WEEK,
            reserved_concurrent_executions=10,
        )

        # Grant Lambda permissions to write to DynamoDB
        events_table.grant_read_write_data(self.processor_function)

        # Add SQS event source to Lambda
        # Note: max_batching_window is not supported for FIFO queues
        self.processor_function.add_event_source(
            lambda_events.SqsEventSource(
                self.events_queue,
                batch_size=10,
                report_batch_item_failures=True,
            )
        )

        # Create SNS topic for alarms if email is provided
        alarm_topic = None
        if alarm_email:
            alarm_topic = sns.Topic(
                self, "QueueAlarmTopic", display_name="Zapier Triggers Queue Alarms"
            )
            alarm_topic.add_subscription(
                sns_subscriptions.EmailSubscription(alarm_email)
            )

        # CloudWatch Alarms

        # DLQ depth alarm
        dlq_depth_alarm = cloudwatch.Alarm(
            self,
            "DLQDepthAlarm",
            metric=self.dlq.metric_approximate_number_of_messages_visible(),
            threshold=1,
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            alarm_description="Messages in Dead Letter Queue",
            alarm_name=f"zapier-triggers-{environment}-dlq-depth",
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )

        # Main queue oldest message age alarm
        oldest_message_alarm = cloudwatch.Alarm(
            self,
            "OldestMessageAgeAlarm",
            metric=self.events_queue.metric_approximate_age_of_oldest_message(),
            threshold=300,  # 5 minutes
            evaluation_periods=2,
            datapoints_to_alarm=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_description="Old messages in queue (processing lag)",
            alarm_name=f"zapier-triggers-{environment}-queue-oldest-message",
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )

        # Main queue depth alarm
        queue_depth_alarm = cloudwatch.Alarm(
            self,
            "QueueDepthAlarm",
            metric=self.events_queue.metric_approximate_number_of_messages_visible(),
            threshold=1000,
            evaluation_periods=2,
            datapoints_to_alarm=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_description="High queue depth (backlog)",
            alarm_name=f"zapier-triggers-{environment}-queue-depth",
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )

        # Lambda error rate alarm
        processor_error_alarm = cloudwatch.Alarm(
            self,
            "ProcessorErrorAlarm",
            metric=self.processor_function.metric_errors(statistic="Sum"),
            threshold=5,
            evaluation_periods=2,
            datapoints_to_alarm=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_description="Event processor Lambda errors",
            alarm_name=f"zapier-triggers-{environment}-processor-errors",
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )

        # Lambda throttle alarm
        processor_throttle_alarm = cloudwatch.Alarm(
            self,
            "ProcessorThrottleAlarm",
            metric=self.processor_function.metric_throttles(statistic="Sum"),
            threshold=1,
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_description="Event processor Lambda throttling",
            alarm_name=f"zapier-triggers-{environment}-processor-throttles",
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )

        # Add alarm actions if topic is available
        if alarm_topic:
            dlq_depth_alarm.add_alarm_action(cw_actions.SnsAction(alarm_topic))
            oldest_message_alarm.add_alarm_action(cw_actions.SnsAction(alarm_topic))
            queue_depth_alarm.add_alarm_action(cw_actions.SnsAction(alarm_topic))
            processor_error_alarm.add_alarm_action(cw_actions.SnsAction(alarm_topic))
            processor_throttle_alarm.add_alarm_action(cw_actions.SnsAction(alarm_topic))

        # Apply tags
        Tags.of(self).add("Environment", environment)
        Tags.of(self).add("Service", "zapier-triggers-api")
        Tags.of(self).add("Component", "queue")
