"""
Health check endpoints for the Triggers API.

Provides endpoints to check the health and readiness of the service.
"""
from typing import Dict, Any
from datetime import datetime

from fastapi import APIRouter, status, Request
from aws_lambda_powertools import Logger, Tracer

logger = Logger(child=True)
tracer = Tracer()

router = APIRouter()


@router.get(
    "",
    status_code=status.HTTP_200_OK,
    summary="Health Check",
    description="Check if the API is healthy and operational",
)
@tracer.capture_method
async def health_check() -> Dict[str, Any]:
    """
    Health check endpoint.

    Returns:
        Dictionary with health status information
    """
    logger.info("Health check requested")

    return {
        "status": "healthy",
        "service": "triggers-api",
        "timestamp": datetime.utcnow().isoformat(),
    }


@router.get(
    "/ready",
    status_code=status.HTTP_200_OK,
    summary="Readiness Check",
    description="Check if the API is ready to accept requests",
)
@tracer.capture_method
async def readiness_check(request: Request) -> Dict[str, Any]:
    """
    Readiness check endpoint.

    Checks if all required services are initialized and ready.

    Args:
        request: FastAPI request object with app state

    Returns:
        Dictionary with readiness status information
    """
    logger.info("Readiness check requested")

    # Check if services are initialized
    services_ready = {
        "storage_service": hasattr(request.app.state, "storage_service"),
        "queue_service": hasattr(request.app.state, "queue_service"),
        "event_processor": hasattr(request.app.state, "event_processor"),
    }

    all_ready = all(services_ready.values())

    if all_ready:
        logger.info("All services ready")
        return {
            "status": "ready",
            "service": "triggers-api",
            "services": services_ready,
            "timestamp": datetime.utcnow().isoformat(),
        }
    else:
        logger.warning("Some services not ready", extra={"services": services_ready})
        return {
            "status": "not_ready",
            "service": "triggers-api",
            "services": services_ready,
            "timestamp": datetime.utcnow().isoformat(),
        }


@router.get(
    "/live",
    status_code=status.HTTP_200_OK,
    summary="Liveness Check",
    description="Check if the API is alive (for Kubernetes-style probes)",
)
@tracer.capture_method
async def liveness_check() -> Dict[str, Any]:
    """
    Liveness check endpoint.

    Simple check to verify the application is running.

    Returns:
        Dictionary with liveness status
    """
    return {
        "status": "alive",
        "timestamp": datetime.utcnow().isoformat(),
    }
