"""
Lambda handler for API Gateway integration.

This module wraps the FastAPI application with Mangum to enable
AWS Lambda proxy integration via API Gateway.
"""
from typing import Any, Dict

from mangum import Mangum
from aws_lambda_powertools import Logger, Tracer, Metrics
from aws_lambda_powertools.metrics import MetricUnit
from aws_lambda_powertools.utilities.typing import LambdaContext

from src.api.main import app

# Initialize AWS Lambda Powertools
logger = Logger(service="triggers-api-handler")
tracer = Tracer(service="triggers-api-handler")
metrics = Metrics(namespace="TriggersAPI", service="triggers-api-handler")

# Wrap FastAPI app with Mangum for Lambda proxy integration
# Mangum handles the conversion between API Gateway events and ASGI
mangum_handler = Mangum(
    app,
    lifespan="auto",  # Automatically manage lifespan events
    api_gateway_base_path=None,  # Use root path
)


@logger.inject_lambda_context(log_event=True)
@tracer.capture_lambda_handler
@metrics.log_metrics(capture_cold_start_metric=True)
def handler(event: Dict[str, Any], context: LambdaContext) -> Dict[str, Any]:
    """
    AWS Lambda handler function for API Gateway events.

    This handler wraps the FastAPI application using Mangum to process
    API Gateway HTTP API or REST API events. It includes comprehensive
    logging, tracing, and metrics collection using AWS Lambda Powertools.

    Args:
        event: API Gateway event dictionary containing:
            - httpMethod: HTTP method (GET, POST, etc.)
            - path: Request path
            - headers: Request headers
            - body: Request body (JSON string)
            - requestContext: API Gateway request context
        context: Lambda context object containing:
            - function_name: Name of the Lambda function
            - function_version: Version of the Lambda function
            - invoked_function_arn: ARN of the invoked function
            - memory_limit_in_mb: Memory limit
            - request_id: Request ID
            - log_group_name: CloudWatch log group
            - log_stream_name: CloudWatch log stream

    Returns:
        API Gateway response dictionary containing:
            - statusCode: HTTP status code
            - headers: Response headers
            - body: Response body (JSON string)
            - isBase64Encoded: Whether body is base64 encoded

    Raises:
        Exception: Any unhandled exceptions are logged and re-raised

    Example:
        >>> event = {
        ...     "httpMethod": "POST",
        ...     "path": "/events",
        ...     "headers": {"Content-Type": "application/json"},
        ...     "body": '{"event": "test"}'
        ... }
        >>> response = handler(event, context)
        >>> print(response["statusCode"])
        202
    """
    try:
        # Log Lambda context information
        logger.info(
            "Processing API Gateway request",
            extra={
                "function_name": context.function_name,
                "request_id": context.request_id,
                "http_method": event.get("httpMethod") or event.get("requestContext", {}).get("http", {}).get("method"),
                "path": event.get("path") or event.get("rawPath"),
                "source_ip": event.get("requestContext", {}).get("identity", {}).get("sourceIp"),
            },
        )

        # Add custom metrics
        metrics.add_metric(name="APIGatewayInvocations", unit=MetricUnit.Count, value=1)

        # Detect API Gateway version
        if "version" in event and event["version"] == "2.0":
            api_type = "HTTP_API"
        elif "requestContext" in event and "elb" in event["requestContext"]:
            api_type = "ALB"
        else:
            api_type = "REST_API"

        logger.debug(f"Detected API Gateway type: {api_type}")
        metrics.add_dimension(name="ApiType", value=api_type)

        # Process request through Mangum
        response = mangum_handler(event, context)

        # Log response information
        logger.info(
            "API Gateway request processed successfully",
            extra={
                "status_code": response.get("statusCode"),
                "request_id": context.request_id,
            },
        )

        # Add response metrics
        metrics.add_metric(
            name="APIGatewayResponses",
            unit=MetricUnit.Count,
            value=1,
            dimensions={"StatusCode": str(response.get("statusCode"))},
        )

        return response

    except Exception as e:
        # Log the error with full context
        logger.exception(
            "Error processing API Gateway request",
            extra={
                "error_type": type(e).__name__,
                "error_message": str(e),
                "function_name": context.function_name,
                "request_id": context.request_id,
            },
        )

        # Add error metrics
        metrics.add_metric(
            name="APIGatewayErrors",
            unit=MetricUnit.Count,
            value=1,
            dimensions={"ErrorType": type(e).__name__},
        )

        # Re-raise the exception to let Lambda handle it
        # This will return a 502 Bad Gateway to API Gateway
        raise


# Expose handler as the default export
__all__ = ["handler"]
