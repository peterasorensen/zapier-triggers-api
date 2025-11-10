"""
Events endpoints for the Triggers API.

Handles event ingestion and management.
"""
from typing import Dict, Any
from datetime import datetime

from fastapi import APIRouter, status, Request, Header, HTTPException
from pydantic import BaseModel, Field
from aws_lambda_powertools import Logger, Tracer, Metrics
from aws_lambda_powertools.metrics import MetricUnit

logger = Logger(child=True)
tracer = Tracer()
metrics = Metrics()

router = APIRouter()


class EventPayload(BaseModel):
    """Event payload model."""

    event_data: Dict[str, Any] = Field(
        ...,
        description="The event data to be stored and processed",
        example={"user_id": "123", "action": "login", "timestamp": "2025-11-10T12:00:00Z"},
    )
    connection_id: str = Field(
        ...,
        description="Unique identifier for the connection/integration",
        example="conn_abc123",
        min_length=1,
        max_length=255,
    )


class EventResponse(BaseModel):
    """Event ingestion response model."""

    status: str = Field(..., description="Status of the request", example="accepted")
    event_id: str = Field(..., description="Unique event identifier", example="evt_xyz789")
    message: str = Field(..., description="Response message", example="Event queued for processing")
    timestamp: str = Field(..., description="ISO 8601 timestamp", example="2025-11-10T12:00:00Z")


@router.post(
    "",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=EventResponse,
    summary="Ingest Event",
    description="Accept and queue an event for processing",
    responses={
        202: {"description": "Event accepted and queued"},
        400: {"description": "Invalid request"},
        401: {"description": "Unauthorized"},
        422: {"description": "Validation error"},
        429: {"description": "Too many requests"},
        500: {"description": "Internal server error"},
    },
)
@tracer.capture_method
async def ingest_event(
    payload: EventPayload,
    request: Request,
    idempotency_key: str = Header(
        ...,
        alias="Idempotency-Key",
        description="Unique key to ensure idempotent event processing",
        min_length=1,
        max_length=255,
    ),
    x_api_key: str = Header(
        None,
        alias="X-API-Key",
        description="API key for authentication",
    ),
) -> EventResponse:
    """
    Ingest an event for processing.

    This endpoint accepts events, validates them, and queues them for
    asynchronous processing. It returns immediately with a 202 Accepted
    status to ensure low latency (<100ms target).

    Args:
        payload: Event payload containing event_data and connection_id
        request: FastAPI request object with app state
        idempotency_key: Unique key to prevent duplicate processing
        x_api_key: API key for authentication (optional for now)

    Returns:
        EventResponse with event_id and status

    Raises:
        HTTPException: If validation fails or service is unavailable
    """
    logger.info(
        "Event ingestion requested",
        extra={
            "connection_id": payload.connection_id,
            "idempotency_key": idempotency_key,
            "has_api_key": bool(x_api_key),
        },
    )

    metrics.add_metric(name="EventIngestionRequests", unit=MetricUnit.Count, value=1)

    try:
        # Get queue service from app state
        queue_service = request.app.state.queue_service

        # Queue the event to SQS
        message_id = await queue_service.send_event(
            event_data=payload.event_data,
            connection_id=payload.connection_id,
            idempotency_key=idempotency_key,
        )

        logger.info(
            "Event queued successfully",
            extra={
                "connection_id": payload.connection_id,
                "idempotency_key": idempotency_key,
                "message_id": message_id,
            },
        )

        metrics.add_metric(name="EventsQueued", unit=MetricUnit.Count, value=1)

        # Return fast acknowledgment
        return EventResponse(
            status="accepted",
            event_id=message_id,
            message="Event queued for processing",
            timestamp=datetime.utcnow().isoformat(),
        )

    except Exception as e:
        logger.exception(
            "Error queueing event",
            extra={
                "connection_id": payload.connection_id,
                "idempotency_key": idempotency_key,
                "error_type": type(e).__name__,
            },
        )

        metrics.add_metric(name="EventIngestionErrors", unit=MetricUnit.Count, value=1)

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to queue event for processing",
        )


@router.get(
    "/{event_id}",
    status_code=status.HTTP_200_OK,
    summary="Get Event Status",
    description="Retrieve the status of a specific event",
    responses={
        200: {"description": "Event found"},
        404: {"description": "Event not found"},
        500: {"description": "Internal server error"},
    },
)
@tracer.capture_method
async def get_event_status(
    event_id: str,
    request: Request,
) -> Dict[str, Any]:
    """
    Get the status of a specific event.

    Args:
        event_id: Unique event identifier
        request: FastAPI request object with app state

    Returns:
        Dictionary with event status information

    Raises:
        HTTPException: If event not found or service error
    """
    logger.info("Event status requested", extra={"event_id": event_id})

    metrics.add_metric(name="EventStatusRequests", unit=MetricUnit.Count, value=1)

    try:
        # Get storage service from app state
        storage_service = request.app.state.storage_service

        # Retrieve event from storage
        event = await storage_service.get_event(event_id)

        if not event:
            logger.warning("Event not found", extra={"event_id": event_id})
            metrics.add_metric(name="EventNotFound", unit=MetricUnit.Count, value=1)

            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Event {event_id} not found",
            )

        logger.info("Event status retrieved", extra={"event_id": event_id})
        metrics.add_metric(name="EventStatusRetrieved", unit=MetricUnit.Count, value=1)

        return event

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(
            "Error retrieving event status",
            extra={"event_id": event_id, "error_type": type(e).__name__},
        )

        metrics.add_metric(name="EventStatusErrors", unit=MetricUnit.Count, value=1)

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve event status",
        )
