#!/usr/bin/env python3
"""
Real-time monitoring of Zapier Triggers API metrics during load testing
"""
import boto3
import time
from datetime import datetime, timedelta
from typing import Dict, List


def get_cloudwatch_metrics(namespace: str, metric_name: str, dimensions: List[Dict],
                           start_time: datetime, end_time: datetime, stat: str = "Sum") -> float:
    """Get CloudWatch metric value"""
    cloudwatch = boto3.client('cloudwatch', region_name='us-east-1')

    response = cloudwatch.get_metric_statistics(
        Namespace=namespace,
        MetricName=metric_name,
        Dimensions=dimensions,
        StartTime=start_time,
        EndTime=end_time,
        Period=60,  # 1 minute
        Statistics=[stat]
    )

    if response['Datapoints']:
        return response['Datapoints'][-1][stat]
    return 0


def monitor_api_metrics(duration_seconds: int = 300):
    """Monitor API metrics in real-time"""
    print("\n" + "="*70)
    print("REAL-TIME METRICS MONITORING")
    print("="*70)
    print(f"Duration: {duration_seconds}s")
    print(f"Refresh: Every 30s")
    print("="*70 + "\n")

    # Find API Gateway and Lambda function names
    apigw = boto3.client('apigatewayv2', region_name='us-east-1')
    apis = apigw.get_apis()
    api_id = None
    for api in apis['Items']:
        if 'zapier-triggers-api-dev' in api['Name']:
            api_id = api['ApiId']
            break

    lambda_client = boto3.client('lambda', region_name='us-east-1')
    functions = lambda_client.list_functions()
    api_function = None
    processor_function = None
    for func in functions['Functions']:
        if 'triggers-api-function' in func['FunctionName']:
            api_function = func['FunctionName']
        elif 'triggers-processor' in func['FunctionName']:
            processor_function = func['FunctionName']

    # DynamoDB table
    dynamodb = boto3.client('dynamodb', region_name='us-east-1')
    tables = dynamodb.list_tables()
    events_table = None
    for table in tables['TableNames']:
        if 'events' in table.lower() and 'dev' in table.lower():
            events_table = table
            break

    # SQS queue
    sqs = boto3.client('sqs', region_name='us-east-1')
    queues = sqs.list_queues(QueueNamePrefix='zapier-triggers')
    queue_name = None
    if 'QueueUrls' in queues:
        queue_name = queues['QueueUrls'][0].split('/')[-1]

    print(f"📍 Resources Found:")
    print(f"  API Gateway:    {api_id or 'Not found'}")
    print(f"  API Lambda:     {api_function or 'Not found'}")
    print(f"  Processor Lambda: {processor_function or 'Not found'}")
    print(f"  DynamoDB Table: {events_table or 'Not found'}")
    print(f"  SQS Queue:      {queue_name or 'Not found'}")
    print()

    start_time = time.time()

    try:
        while time.time() - start_time < duration_seconds:
            now = datetime.utcnow()
            five_min_ago = now - timedelta(minutes=5)

            print(f"⏰ {now.strftime('%H:%M:%S')} " + "─" * 50)

            # API Gateway metrics
            if api_id:
                try:
                    count = get_cloudwatch_metrics(
                        'AWS/ApiGateway',
                        'Count',
                        [{'Name': 'ApiId', 'Value': api_id}],
                        five_min_ago, now, 'Sum'
                    )
                    print(f"  🌐 API Gateway:")
                    print(f"     Requests (5min):  {int(count)}")

                    error_4xx = get_cloudwatch_metrics(
                        'AWS/ApiGateway',
                        '4XXError',
                        [{'Name': 'ApiId', 'Value': api_id}],
                        five_min_ago, now, 'Sum'
                    )
                    error_5xx = get_cloudwatch_metrics(
                        'AWS/ApiGateway',
                        '5XXError',
                        [{'Name': 'ApiId', 'Value': api_id}],
                        five_min_ago, now, 'Sum'
                    )
                    print(f"     4XX Errors:       {int(error_4xx)}")
                    print(f"     5XX Errors:       {int(error_5xx)}")

                    latency = get_cloudwatch_metrics(
                        'AWS/ApiGateway',
                        'Latency',
                        [{'Name': 'ApiId', 'Value': api_id}],
                        five_min_ago, now, 'Average'
                    )
                    print(f"     Avg Latency:      {latency:.0f}ms")
                except Exception as e:
                    print(f"  🌐 API Gateway: Error - {e}")

            # Lambda metrics (API function)
            if api_function:
                try:
                    invocations = get_cloudwatch_metrics(
                        'AWS/Lambda',
                        'Invocations',
                        [{'Name': 'FunctionName', 'Value': api_function}],
                        five_min_ago, now, 'Sum'
                    )
                    errors = get_cloudwatch_metrics(
                        'AWS/Lambda',
                        'Errors',
                        [{'Name': 'FunctionName', 'Value': api_function}],
                        five_min_ago, now, 'Sum'
                    )
                    duration = get_cloudwatch_metrics(
                        'AWS/Lambda',
                        'Duration',
                        [{'Name': 'FunctionName', 'Value': api_function}],
                        five_min_ago, now, 'Average'
                    )
                    print(f"  ⚡ API Lambda:")
                    print(f"     Invocations:      {int(invocations)}")
                    print(f"     Errors:           {int(errors)}")
                    print(f"     Avg Duration:     {duration:.0f}ms")
                except Exception as e:
                    print(f"  ⚡ API Lambda: Error - {e}")

            # Lambda metrics (Processor function)
            if processor_function:
                try:
                    invocations = get_cloudwatch_metrics(
                        'AWS/Lambda',
                        'Invocations',
                        [{'Name': 'FunctionName', 'Value': processor_function}],
                        five_min_ago, now, 'Sum'
                    )
                    errors = get_cloudwatch_metrics(
                        'AWS/Lambda',
                        'Errors',
                        [{'Name': 'FunctionName', 'Value': processor_function}],
                        five_min_ago, now, 'Sum'
                    )
                    print(f"  ⚙️  Processor Lambda:")
                    print(f"     Invocations:      {int(invocations)}")
                    print(f"     Errors:           {int(errors)}")
                except Exception as e:
                    print(f"  ⚙️  Processor Lambda: Error - {e}")

            # SQS metrics
            if queue_name:
                try:
                    # Get queue URL first
                    queue_url = sqs.get_queue_url(QueueName=queue_name)['QueueUrl']
                    attrs = sqs.get_queue_attributes(
                        QueueUrl=queue_url,
                        AttributeNames=['ApproximateNumberOfMessages',
                                       'ApproximateNumberOfMessagesNotVisible']
                    )
                    visible = int(attrs['Attributes'].get('ApproximateNumberOfMessages', 0))
                    in_flight = int(attrs['Attributes'].get('ApproximateNumberOfMessagesNotVisible', 0))

                    print(f"  📬 SQS Queue:")
                    print(f"     Messages:         {visible}")
                    print(f"     In-Flight:        {in_flight}")
                except Exception as e:
                    print(f"  📬 SQS Queue: Error - {e}")

            # DynamoDB metrics
            if events_table:
                try:
                    consumed_read = get_cloudwatch_metrics(
                        'AWS/DynamoDB',
                        'ConsumedReadCapacityUnits',
                        [{'Name': 'TableName', 'Value': events_table}],
                        five_min_ago, now, 'Sum'
                    )
                    consumed_write = get_cloudwatch_metrics(
                        'AWS/DynamoDB',
                        'ConsumedWriteCapacityUnits',
                        [{'Name': 'TableName', 'Value': events_table}],
                        five_min_ago, now, 'Sum'
                    )
                    print(f"  💾 DynamoDB:")
                    print(f"     Read Capacity:    {consumed_read:.0f}")
                    print(f"     Write Capacity:   {consumed_write:.0f}")
                except Exception as e:
                    print(f"  💾 DynamoDB: Error - {e}")

            print()
            time.sleep(30)  # Refresh every 30 seconds

    except KeyboardInterrupt:
        print("\n\n⏹️  Monitoring stopped by user")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Monitor Zapier Triggers API metrics")
    parser.add_argument("--duration", type=int, default=300,
                        help="Monitoring duration in seconds (default: 300)")
    args = parser.parse_args()

    monitor_api_metrics(args.duration)
