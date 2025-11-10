#!/usr/bin/env python3
"""
AWS Architecture Diagram for Zapier Triggers API
Generates a comprehensive architecture diagram showing all components and data flows
"""

from diagrams import Diagram, Cluster, Edge
from diagrams.aws.network import APIGateway, CloudFront, Route53
from diagrams.aws.compute import Lambda
from diagrams.aws.integration import SQS, Eventbridge
from diagrams.aws.database import Dynamodb
from diagrams.aws.security import WAF, ShieldAdvanced
from diagrams.aws.management import Cloudwatch
from diagrams.aws.devtools import XRay
from diagrams.onprem.client import Users
from diagrams.programming.framework import Fastapi

# Custom graph attributes for better layout
graph_attr = {
    "fontsize": "16",
    "bgcolor": "white",
    "pad": "0.5",
    "nodesep": "0.8",
    "ranksep": "1.2",
    "splines": "ortho",
}

node_attr = {
    "fontsize": "12",
    "height": "1.2",
    "width": "1.2",
}

edge_attr = {
    "fontsize": "10",
}

with Diagram(
    "Zapier Triggers API - AWS Architecture",
    filename="/mnt/user-data/outputs/zapier_triggers_architecture",
    show=False,
    direction="LR",
    graph_attr=graph_attr,
    node_attr=node_attr,
    edge_attr=edge_attr,
):
    
    # External Users/Systems
    external_users = Users("External\nDevelopers/\nIntegrations")
    
    with Cluster("Security & Edge Layer"):
        route53 = Route53("Route 53\nDNS")
        cloudfront = CloudFront("CloudFront\nCDN")
        waf = WAF("AWS WAF\nFirewall Rules")
        shield = ShieldAdvanced("Shield\nDDoS Protection")
        
        route53 >> cloudfront
        cloudfront >> waf
        waf >> shield
    
    with Cluster("API Layer"):
        api_gateway = APIGateway("API Gateway\n(HTTP API)\n• Rate Limiting\n• API Keys\n• Usage Plans")
        
        with Cluster("Lambda - Ingestion"):
            fastapi_lambda = Lambda("FastAPI on Lambda\n(via Mangum)\n• POST /events\n• GET /inbox\n• DELETE /inbox/{id}")
            fastapi_icon = Fastapi("FastAPI\nPydantic Validation")
            fastapi_lambda - fastapi_icon
    
    with Cluster("Queueing Layer"):
        sqs_fifo = SQS("SQS FIFO Queue\n• MessageGroupId: connection_id\n• DeduplicationId: idempotency_key\n• Ordering per sender")
        sqs_dlq = SQS("SQS DLQ\n(Dead Letter Queue)\n• MaxReceiveCount: 5\n• Poison messages")
        
        sqs_fifo >> Edge(label="Max retries\nexceeded", style="dashed", color="red") >> sqs_dlq
    
    with Cluster("Event Processing"):
        with Cluster("Lambda - SQS Consumer"):
            consumer_lambda = Lambda("Event Processor\nsqs_consumer.py\n• Batch processing\n• Partial batch failures\n• Powertools batch processor")
        
        with Cluster("Processing Steps"):
            step1 = Lambda("1. Parse &\nValidate")
            step2 = Lambda("2. Persist\nto DynamoDB")
            step3 = Lambda("3. Fan-out\nEventBridge")
            step4 = Lambda("4. Update\nStatus")
            
            consumer_lambda >> step1 >> step2 >> step3 >> step4
    
    with Cluster("State Management"):
        dynamodb = Dynamodb("DynamoDB\nevents table\n\nPK: connection_id\nSK: event_id\n\nAttributes:\n• status (pending|delivered|dead)\n• payload + payload_hash\n• retry_count\n• timestamps\n• idempotency_key")
    
    with Cluster("Event Distribution"):
        eventbridge = Eventbridge("EventBridge\nEvent Bus\n• Source: zapier.triggers\n• DetailType: TriggerEvent\n• Fan-out pattern")
        
        with Cluster("Downstream Consumers"):
            zap_runner = Lambda("Zap\nRunners")
            webhook_handler = Lambda("Webhook\nHandlers")
            fanout_handler = Lambda("Custom\nHandlers")
            
            eventbridge >> zap_runner
            eventbridge >> webhook_handler
            eventbridge >> fanout_handler
    
    with Cluster("Observability & Monitoring"):
        cloudwatch = Cloudwatch("CloudWatch\n• Logs\n• Metrics\n• Alarms\n\nKey Metrics:\n• EventPersisted\n• EventProcessedSuccessfully\n• ValidationFailed\n• DLQ Depth\n• P99 Latency")
        xray = XRay("X-Ray\nDistributed\nTracing")
    
    # Main flow connections
    external_users >> route53
    shield >> api_gateway
    
    api_gateway >> Edge(label="POST /events\n202 Accepted\n<100ms") >> fastapi_lambda
    api_gateway >> Edge(label="GET /inbox\nDELETE /inbox/{id}", style="dashed") >> fastapi_lambda
    
    fastapi_lambda >> Edge(label="Enqueue\nevent", color="blue") >> sqs_fifo
    
    sqs_fifo >> Edge(label="Batch trigger\n(Lambda ESM)", color="blue") >> consumer_lambda
    
    step2 >> Edge(label="Conditional write\n(idempotency)", color="green") >> dynamodb
    step3 >> Edge(label="Publish event\n(fan-out)", color="purple") >> eventbridge
    step4 >> Edge(label="Update status\nDELIVERED", color="green") >> dynamodb
    
    fastapi_lambda >> Edge(label="Read events\n(inbox endpoint)", style="dashed") >> dynamodb
    
    # Error paths
    step1 >> Edge(label="Validation\nerror", color="red", style="dashed") >> sqs_dlq
    consumer_lambda >> Edge(label="Max retries", color="red", style="dashed") >> sqs_dlq
    
    # Observability connections
    fastapi_lambda >> Edge(style="dotted", color="gray") >> cloudwatch
    consumer_lambda >> Edge(style="dotted", color="gray") >> cloudwatch
    sqs_dlq >> Edge(label="Alarm on\ndepth", style="dotted", color="orange") >> cloudwatch
    
    fastapi_lambda >> Edge(style="dotted", color="gray") >> xray
    consumer_lambda >> Edge(style="dotted", color="gray") >> xray

print("✅ Architecture diagram generated successfully!")
print("📊 Output: /mnt/user-data/outputs/zapier_triggers_architecture.png")
