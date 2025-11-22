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
    aws_events as events,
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

        # Create EventBridge Event Bus for fan-out
        self.event_bus = events.EventBus(
            self,
            "ZapierTriggersEventBus",
            event_bus_name=f"zapier-triggers-{environment}",
        )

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
eventbridge = boto3.client('events')
table_name = os.environ['EVENTS_TABLE_NAME']
event_bus_name = os.environ['EVENT_BUS_NAME']
table = dynamodb.Table(table_name)

def handler(event, context):
    \"\"\"Process events from SQS, persist to DynamoDB, and fan-out to EventBridge.\"\"\"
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
            event_type = payload.get('event_type', 'generic')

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
                print(f"Successfully persisted event to DynamoDB: {event_id}")

                # Fan-out to EventBridge after successful DynamoDB write
                try:
                    eventbridge_entry = {
                        'Time': datetime.utcnow(),
                        'Source': 'zapier.triggers',
                        'DetailType': event_type,
                        'Detail': json.dumps({
                            'connection_id': connection_id,
                            'event_id': event_id,
                            'event_type': event_type,
                            'idempotency_key': idempotency_key,
                            'payload': payload,
                            'created_at': item['created_at'],
                            'status': 'pending',
                        }),
                        'EventBusName': event_bus_name,
                    }

                    eb_response = eventbridge.put_events(Entries=[eventbridge_entry])

                    if eb_response.get('FailedEntryCount', 0) > 0:
                        print(f"EventBridge publish failed for event: {event_id}")
                        print(f"Error: {eb_response.get('Entries', [])}")
                    else:
                        print(f"Successfully published event to EventBridge: {event_id}")

                except Exception as eb_error:
                    # Log but don't fail the entire processing if EventBridge fails
                    print(f"EventBridge fan-out error for event {event_id}: {str(eb_error)}")
                    # Could add metric or alarm here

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
                "EVENT_BUS_NAME": self.event_bus.event_bus_name,
                "ENVIRONMENT": environment,
                "POWERTOOLS_SERVICE_NAME": "event-processor",
                "LOG_LEVEL": "INFO",
            },
            log_retention=logs.RetentionDays.ONE_WEEK,
            reserved_concurrent_executions=10,
        )

        # Grant Lambda permissions to write to DynamoDB
        events_table.grant_read_write_data(self.processor_function)

        # Grant Lambda permissions to publish to EventBridge
        self.event_bus.grant_put_events_to(self.processor_function)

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

        # EventBridge publish success metric
        eventbridge_success_metric = cloudwatch.Metric(
            namespace="ZapierTriggersAPI",
            metric_name="EventBridgeFanoutSuccess",
            statistic="Sum",
            period=Duration.minutes(5),
        )

        # EventBridge publish failure metric
        eventbridge_failure_metric = cloudwatch.Metric(
            namespace="ZapierTriggersAPI",
            metric_name="EventBridgeFanoutFailed",
            statistic="Sum",
            period=Duration.minutes(5),
        )

        # EventBridge failure alarm
        eventbridge_failure_alarm = cloudwatch.Alarm(
            self,
            "EventBridgeFailureAlarm",
            metric=eventbridge_failure_metric,
            threshold=5,
            evaluation_periods=2,
            datapoints_to_alarm=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_description="EventBridge publish failures detected",
            alarm_name=f"zapier-triggers-{environment}-eventbridge-failures",
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )

        # EventBridge failure rate alarm (failures / total attempts)
        eventbridge_failure_rate_metric = cloudwatch.MathExpression(
            expression="(failures / (successes + failures)) * 100",
            using_metrics={
                "failures": eventbridge_failure_metric,
                "successes": eventbridge_success_metric,
            },
            period=Duration.minutes(5),
        )

        eventbridge_failure_rate_alarm = cloudwatch.Alarm(
            self,
            "EventBridgeFailureRateAlarm",
            metric=eventbridge_failure_rate_metric,
            threshold=10,  # 10% failure rate
            evaluation_periods=2,
            datapoints_to_alarm=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_description="EventBridge failure rate exceeds 10%",
            alarm_name=f"zapier-triggers-{environment}-eventbridge-failure-rate",
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )

        # Add alarm actions if topic is available
        if alarm_topic:
            dlq_depth_alarm.add_alarm_action(cw_actions.SnsAction(alarm_topic))
            oldest_message_alarm.add_alarm_action(cw_actions.SnsAction(alarm_topic))
            queue_depth_alarm.add_alarm_action(cw_actions.SnsAction(alarm_topic))
            processor_error_alarm.add_alarm_action(cw_actions.SnsAction(alarm_topic))
            processor_throttle_alarm.add_alarm_action(cw_actions.SnsAction(alarm_topic))
            eventbridge_failure_alarm.add_alarm_action(cw_actions.SnsAction(alarm_topic))
            eventbridge_failure_rate_alarm.add_alarm_action(cw_actions.SnsAction(alarm_topic))

        # Create CloudWatch Dashboard for Queue Stack
        queue_dashboard = cloudwatch.Dashboard(
            self,
            "QueueDashboard",
            dashboard_name=f"zapier-triggers-queue-{environment}",
        )

        # Row 1: SQS Queue Metrics
        queue_dashboard.add_widgets(
            cloudwatch.GraphWidget(
                title="Main Queue - Messages",
                left=[
                    self.events_queue.metric_approximate_number_of_messages_visible(
                        statistic="Average",
                        period=Duration.minutes(1),
                        label="Messages Available",
                        color=cloudwatch.Color.BLUE,
                    ),
                    self.events_queue.metric_approximate_number_of_messages_not_visible(
                        statistic="Average",
                        period=Duration.minutes(1),
                        label="Messages In Flight",
                        color=cloudwatch.Color.ORANGE,
                    ),
                ],
                width=8,
                height=6,
            ),
            cloudwatch.GraphWidget(
                title="Main Queue - Message Age",
                left=[
                    self.events_queue.metric_approximate_age_of_oldest_message(
                        statistic="Maximum",
                        period=Duration.minutes(1),
                        label="Oldest Message Age",
                        color=cloudwatch.Color.RED,
                    ),
                ],
                width=8,
                height=6,
                left_y_axis=cloudwatch.YAxisProps(label="Seconds"),
            ),
            cloudwatch.GraphWidget(
                title="Dead Letter Queue - Messages",
                left=[
                    self.dlq.metric_approximate_number_of_messages_visible(
                        statistic="Average",
                        period=Duration.minutes(1),
                        label="Messages in DLQ",
                        color=cloudwatch.Color.RED,
                    ),
                ],
                width=8,
                height=6,
            ),
        )

        # Row 2: Event Processor Lambda
        queue_dashboard.add_widgets(
            cloudwatch.GraphWidget(
                title="Event Processor - Invocations & Errors",
                left=[
                    self.processor_function.metric_invocations(
                        statistic="Sum",
                        period=Duration.minutes(1),
                        label="Invocations",
                        color=cloudwatch.Color.GREEN,
                    ),
                ],
                right=[
                    self.processor_function.metric_errors(
                        statistic="Sum",
                        period=Duration.minutes(1),
                        label="Errors",
                        color=cloudwatch.Color.RED,
                    ),
                    self.processor_function.metric_throttles(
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
                title="Event Processor - Duration",
                left=[
                    self.processor_function.metric_duration(
                        statistic="Average",
                        period=Duration.minutes(1),
                        label="Avg Duration",
                        color=cloudwatch.Color.BLUE,
                    ),
                    self.processor_function.metric_duration(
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
                title="Event Processor - Concurrent Executions",
                left=[
                    self.processor_function.metric_all_concurrent_executions(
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

        # Row 3: EventBridge Metrics
        queue_dashboard.add_widgets(
            cloudwatch.GraphWidget(
                title="EventBridge - Events Published",
                left=[
                    cloudwatch.Metric(
                        namespace="AWS/Events",
                        metric_name="Invocations",
                        dimensions_map={"EventBusName": self.event_bus.event_bus_name},
                        statistic="Sum",
                        period=Duration.minutes(1),
                        label="Events Published",
                        color=cloudwatch.Color.BLUE,
                    ),
                ],
                width=8,
                height=6,
            ),
            cloudwatch.GraphWidget(
                title="EventBridge - Failed Invocations",
                left=[
                    cloudwatch.Metric(
                        namespace="AWS/Events",
                        metric_name="FailedInvocations",
                        dimensions_map={"EventBusName": self.event_bus.event_bus_name},
                        statistic="Sum",
                        period=Duration.minutes(1),
                        label="Failed Invocations",
                        color=cloudwatch.Color.RED,
                    ),
                ],
                width=8,
                height=6,
            ),
            cloudwatch.GraphWidget(
                title="EventBridge - Custom Metrics",
                left=[
                    eventbridge_success_metric,
                    eventbridge_failure_metric,
                ],
                width=8,
                height=6,
            ),
        )

        # Row 4: Alarm Status
        queue_dashboard.add_widgets(
            cloudwatch.AlarmStatusWidget(
                title="Alarm Status - SQS Queues",
                alarms=[
                    dlq_depth_alarm,
                    oldest_message_alarm,
                    queue_depth_alarm,
                ],
                width=8,
                height=3,
            ),
            cloudwatch.AlarmStatusWidget(
                title="Alarm Status - Event Processor",
                alarms=[
                    processor_error_alarm,
                    processor_throttle_alarm,
                ],
                width=8,
                height=3,
            ),
            cloudwatch.AlarmStatusWidget(
                title="Alarm Status - EventBridge",
                alarms=[
                    eventbridge_failure_alarm,
                    eventbridge_failure_rate_alarm,
                ],
                width=8,
                height=3,
            ),
        )

        # Apply tags
        Tags.of(self).add("Environment", environment)
        Tags.of(self).add("Service", "zapier-triggers-api")
        Tags.of(self).add("Component", "queue")
