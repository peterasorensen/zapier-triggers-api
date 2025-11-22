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

        # Create CloudWatch Dashboard for Storage Stack
        storage_dashboard = cloudwatch.Dashboard(
            self,
            "StorageDashboard",
            dashboard_name=f"zapier-triggers-storage-{environment}",
        )

        # Row 1: DynamoDB Operations
        storage_dashboard.add_widgets(
            cloudwatch.GraphWidget(
                title="DynamoDB - Read Operations",
                left=[
                    self.events_table.metric_consumed_read_capacity_units(
                        statistic="Sum",
                        period=Duration.minutes(1),
                        label="Consumed RCUs",
                        color=cloudwatch.Color.BLUE,
                    ),
                ],
                width=12,
                height=6,
            ),
            cloudwatch.GraphWidget(
                title="DynamoDB - Write Operations",
                left=[
                    self.events_table.metric_consumed_write_capacity_units(
                        statistic="Sum",
                        period=Duration.minutes(1),
                        label="Consumed WCUs",
                        color=cloudwatch.Color.GREEN,
                    ),
                ],
                width=12,
                height=6,
            ),
        )

        # Row 2: DynamoDB Latency
        storage_dashboard.add_widgets(
            cloudwatch.GraphWidget(
                title="DynamoDB - GetItem Latency",
                left=[
                    self.events_table.metric_successful_request_latency(
                        dimensions_map={"TableName": self.events_table.table_name, "Operation": "GetItem"},
                        statistic="Average",
                        period=Duration.minutes(1),
                        label="Avg Latency",
                        color=cloudwatch.Color.BLUE,
                    ),
                    self.events_table.metric_successful_request_latency(
                        dimensions_map={"TableName": self.events_table.table_name, "Operation": "GetItem"},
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
            cloudwatch.GraphWidget(
                title="DynamoDB - PutItem Latency",
                left=[
                    self.events_table.metric_successful_request_latency(
                        dimensions_map={"TableName": self.events_table.table_name, "Operation": "PutItem"},
                        statistic="Average",
                        period=Duration.minutes(1),
                        label="Avg Latency",
                        color=cloudwatch.Color.BLUE,
                    ),
                    self.events_table.metric_successful_request_latency(
                        dimensions_map={"TableName": self.events_table.table_name, "Operation": "PutItem"},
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
            cloudwatch.GraphWidget(
                title="DynamoDB - Query Latency",
                left=[
                    self.events_table.metric_successful_request_latency(
                        dimensions_map={"TableName": self.events_table.table_name, "Operation": "Query"},
                        statistic="Average",
                        period=Duration.minutes(1),
                        label="Avg Latency",
                        color=cloudwatch.Color.BLUE,
                    ),
                    self.events_table.metric_successful_request_latency(
                        dimensions_map={"TableName": self.events_table.table_name, "Operation": "Query"},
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

        # Row 3: DynamoDB Errors
        storage_dashboard.add_widgets(
            cloudwatch.GraphWidget(
                title="DynamoDB - User Errors (Throttling)",
                left=[
                    self.events_table.metric_user_errors(
                        dimensions_map={"TableName": self.events_table.table_name, "Operation": "GetItem"},
                        statistic="Sum",
                        period=Duration.minutes(1),
                        label="GetItem Throttles",
                        color=cloudwatch.Color.ORANGE,
                    ),
                    self.events_table.metric_user_errors(
                        dimensions_map={"TableName": self.events_table.table_name, "Operation": "PutItem"},
                        statistic="Sum",
                        period=Duration.minutes(1),
                        label="PutItem Throttles",
                        color=cloudwatch.Color.RED,
                    ),
                    self.events_table.metric_user_errors(
                        dimensions_map={"TableName": self.events_table.table_name, "Operation": "Query"},
                        statistic="Sum",
                        period=Duration.minutes(1),
                        label="Query Throttles",
                        color=cloudwatch.Color.PURPLE,
                    ),
                ],
                width=12,
                height=6,
            ),
            cloudwatch.GraphWidget(
                title="DynamoDB - System Errors",
                left=[
                    self.events_table.metric_system_errors_for_operations(
                        operations=[
                            dynamodb.Operation.GET_ITEM,
                            dynamodb.Operation.PUT_ITEM,
                            dynamodb.Operation.QUERY,
                            dynamodb.Operation.UPDATE_ITEM,
                        ],
                        statistic="Sum",
                        period=Duration.minutes(1),
                        label="System Errors",
                        color=cloudwatch.Color.RED,
                    ),
                ],
                width=12,
                height=6,
            ),
        )

        # Row 4: Alarm Status
        storage_dashboard.add_widgets(
            cloudwatch.AlarmStatusWidget(
                title="Alarm Status - DynamoDB",
                alarms=[
                    read_throttle_alarm,
                    write_throttle_alarm,
                    system_errors_alarm,
                ],
                width=24,
                height=3,
            ),
        )

        # Apply tags
        Tags.of(self).add("Environment", environment)
        Tags.of(self).add("Service", "zapier-triggers-api")
        Tags.of(self).add("Component", "storage")
