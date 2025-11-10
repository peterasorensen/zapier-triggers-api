"""Storage Stack - DynamoDB table with alarms and monitoring."""

from aws_cdk import (
    Stack,
    RemovalPolicy,
    Duration,
    Tags,
    aws_dynamodb as dynamodb,
    aws_cloudwatch as cloudwatch,
    aws_cloudwatch_actions as cw_actions,
    aws_sns as sns,
    aws_sns_subscriptions as sns_subscriptions,
)
from constructs import Construct


class StorageStack(Stack):
    """Stack for DynamoDB storage layer with monitoring."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        environment: str = "dev",
        alarm_email: str = None,
        **kwargs
    ) -> None:
        """Initialize the Storage Stack.

        Args:
            scope: CDK app or parent construct
            construct_id: Stack identifier
            environment: Deployment environment (dev/staging/prod)
            alarm_email: Email address for CloudWatch alarm notifications
            **kwargs: Additional stack arguments
        """
        super().__init__(scope, construct_id, **kwargs)

        # Create DynamoDB table for events
        self.events_table = dynamodb.Table(
            self,
            "EventsTable",
            table_name=f"zapier-triggers-events-{environment}",
            partition_key=dynamodb.Attribute(
                name="connection_id", type=dynamodb.AttributeType.STRING
            ),
            sort_key=dynamodb.Attribute(
                name="event_id", type=dynamodb.AttributeType.STRING
            ),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            point_in_time_recovery=True,
            removal_policy=RemovalPolicy.RETAIN,
            stream=dynamodb.StreamViewType.NEW_AND_OLD_IMAGES,
        )

        # Add GSI for querying by status
        self.events_table.add_global_secondary_index(
            index_name="status-timestamp-index",
            partition_key=dynamodb.Attribute(
                name="status", type=dynamodb.AttributeType.STRING
            ),
            sort_key=dynamodb.Attribute(
                name="created_at", type=dynamodb.AttributeType.STRING
            ),
            projection_type=dynamodb.ProjectionType.ALL,
        )

        # Add GSI for querying by connection_id and status
        self.events_table.add_global_secondary_index(
            index_name="connection-status-index",
            partition_key=dynamodb.Attribute(
                name="connection_id", type=dynamodb.AttributeType.STRING
            ),
            sort_key=dynamodb.Attribute(
                name="status", type=dynamodb.AttributeType.STRING
            ),
            projection_type=dynamodb.ProjectionType.ALL,
        )

        # Add GSI for idempotency key lookup
        self.events_table.add_global_secondary_index(
            index_name="idempotency-key-index",
            partition_key=dynamodb.Attribute(
                name="idempotency_key", type=dynamodb.AttributeType.STRING
            ),
            projection_type=dynamodb.ProjectionType.ALL,
        )

        # Create SNS topic for alarms if email is provided
        alarm_topic = None
        if alarm_email:
            alarm_topic = sns.Topic(
                self, "StorageAlarmTopic", display_name="Zapier Triggers Storage Alarms"
            )
            alarm_topic.add_subscription(
                sns_subscriptions.EmailSubscription(alarm_email)
            )

        # CloudWatch Alarms for throttling
        read_throttle_alarm = cloudwatch.Alarm(
            self,
            "ReadThrottleAlarm",
            metric=self.events_table.metric_user_errors(
                dimensions_map={"TableName": self.events_table.table_name,
                                "Operation": "GetItem"},
                statistic="Sum",
            ),
            threshold=10,
            evaluation_periods=2,
            datapoints_to_alarm=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_description="DynamoDB read throttling detected",
            alarm_name=f"zapier-triggers-{environment}-dynamodb-read-throttle",
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )

        write_throttle_alarm = cloudwatch.Alarm(
            self,
            "WriteThrottleAlarm",
            metric=self.events_table.metric_user_errors(
                dimensions_map={"TableName": self.events_table.table_name,
                                "Operation": "PutItem"},
                statistic="Sum",
            ),
            threshold=10,
            evaluation_periods=2,
            datapoints_to_alarm=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_description="DynamoDB write throttling detected",
            alarm_name=f"zapier-triggers-{environment}-dynamodb-write-throttle",
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )

        # Add alarm actions if topic is available
        if alarm_topic:
            read_throttle_alarm.add_alarm_action(cw_actions.SnsAction(alarm_topic))
            write_throttle_alarm.add_alarm_action(cw_actions.SnsAction(alarm_topic))

        # System errors alarm
        system_errors_alarm = cloudwatch.Alarm(
            self,
            "SystemErrorsAlarm",
            metric=self.events_table.metric_system_errors_for_operations(
                operations=[
                    dynamodb.Operation.GET_ITEM,
                    dynamodb.Operation.PUT_ITEM,
                    dynamodb.Operation.QUERY,
                    dynamodb.Operation.UPDATE_ITEM,
                ],
                statistic="Sum",
            ),
            threshold=5,
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_description="DynamoDB system errors detected",
            alarm_name=f"zapier-triggers-{environment}-dynamodb-system-errors",
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )

        if alarm_topic:
            system_errors_alarm.add_alarm_action(cw_actions.SnsAction(alarm_topic))

        # Apply tags
        Tags.of(self).add("Environment", environment)
        Tags.of(self).add("Service", "zapier-triggers-api")
        Tags.of(self).add("Component", "storage")
