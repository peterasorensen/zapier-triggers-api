"""
Health check routes for the Triggers API.
"""
from datetime import datetime, timezone
from typing import Dict

from fastapi import APIRouter, status
from aws_lambda_powertools import Logger, Tracer
from pydantic import BaseModel, Field

# Initialize AWS Lambda Powertools
logger = Logger(service="triggers-api", child=True)
tracer = Tracer(service="triggers-api")

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    """Health check response model."""

    status: str = Field(
        ...,
        description="Service status",
        example="healthy"
    )
    timestamp: str = Field(
        ...,
        description="Current server timestamp in ISO 8601 format",
        example="2025-11-10T12:00:00.000Z"
    )
    service: str = Field(
        default="triggers-api",
        description="Service name",
        example="triggers-api"
    )
    version: str = Field(
        default="1.0.0",
        description="API version",
        example="1.0.0"
    )


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Health check endpoint",
    description="""
    Check the health status of the Triggers API.

    This endpoint does not require authentication and can be used by:
    - Load balancers for health checks
    - Monitoring systems for availability checks
    - Developers for quick service verification

    Returns the current service status and timestamp.
    """,
    responses={
        200: {
            "description": "Service is healthy and operational",
            "content": {
                "application/json": {
                    "example": {
                        "status": "healthy",
                        "timestamp": "2025-11-10T12:00:00.000Z",
                        "service": "triggers-api",
                        "version": "1.0.0"
                    }
                }
            }
        }
    }
)
@tracer.capture_method
async def health_check() -> HealthResponse:
    """
    Health check endpoint that returns service status.

    Returns:
        HealthResponse: Service health status and metadata
    """
    logger.info("Health check requested")

    return HealthResponse(
        status="healthy",
        timestamp=datetime.now(timezone.utc).isoformat(),
        service="triggers-api",
        version="1.0.0"
    )
