"""
Inbox endpoints for the Triggers API.

Handles retrieval and acknowledgment of events.
"""
from typing import Dict, Any, List, Optional
from datetime import datetime

from fastapi import APIRouter, status, Request, Query, HTTPException
from pydantic import BaseModel, Field
from aws_lambda_powertools import Logger, Tracer, Metrics
from aws_lambda_powertools.metrics import MetricUnit

logger = Logger(child=True)
tracer = Tracer()
metrics = Metrics()

router = APIRouter()


class InboxEvent(BaseModel):
    """Inbox event model."""

    event_id: str = Field(..., description="Unique event identifier")
    connection_id: str = Field(..., description="Connection identifier")
    status: str = Field(..., description="Event status (pending, delivered, dead)")
    event_data: Dict[str, Any] = Field(..., description="Event payload data")
    created_at: str = Field(..., description="ISO 8601 creation timestamp")
    updated_at: str = Field(..., description="ISO 8601 last update timestamp")


class InboxResponse(BaseModel):
    """Inbox listing response model."""

    events: List[InboxEvent] = Field(..., description="List of events in inbox")
    total: int = Field(..., description="Total number of events")
    limit: int = Field(..., description="Limit applied to the query")
    offset: int = Field(..., description="Offset applied to the query")
    has_more: bool = Field(..., description="Whether more events are available")


class AckRequest(BaseModel):
    """Acknowledgment request model."""

    event_ids: List[str] = Field(
        ...,
        description="List of event IDs to acknowledge",
        min_items=1,
        max_items=100,
    )


class AckResponse(BaseModel):
    """Acknowledgment response model."""

    status: str = Field(..., description="Status of the acknowledgment")
    acknowledged: int = Field(..., description="Number of events acknowledged")
    failed: List[str] = Field(..., description="List of event IDs that failed")
    timestamp: str = Field(..., description="ISO 8601 timestamp")


@router.get(
    "",
    status_code=status.HTTP_200_OK,
    response_model=InboxResponse,
    summary="List Inbox Events",
    description="Retrieve undelivered events for a connection",
    responses={
        200: {"description": "Events retrieved successfully"},
        400: {"description": "Invalid request parameters"},
        500: {"description": "Internal server error"},
    },
)
@tracer.capture_method
async def list_inbox_events(
    request: Request,
    connection_id: str = Query(
        ...,
        description="Connection ID to filter events",
        min_length=1,
        max_length=255,
    ),
    status_filter: Optional[str] = Query(
        "pending",
        alias="status",
        description="Filter by event status (pending, delivered, dead)",
        regex="^(pending|delivered|dead|all)$",
    ),
    limit: int = Query(
        50,
        description="Maximum number of events to return",
        ge=1,
        le=100,
    ),
    offset: int = Query(
        0,
        description="Number of events to skip",
        ge=0,
    ),
) -> InboxResponse:
    """
    List events in the inbox for a specific connection.

    This endpoint retrieves undelivered events that are ready to be
    consumed by Zaps or other integrations.

    Args:
        request: FastAPI request object with app state
        connection_id: Connection ID to filter events
        status_filter: Filter by event status
        limit: Maximum number of events to return
        offset: Number of events to skip (pagination)

    Returns:
        InboxResponse with list of events

    Raises:
        HTTPException: If query fails or validation error
    """
    logger.info(
        "Inbox list requested",
        extra={
            "connection_id": connection_id,
            "status_filter": status_filter,
            "limit": limit,
            "offset": offset,
        },
    )

    metrics.add_metric(name="InboxListRequests", unit=MetricUnit.Count, value=1)

    try:
        # Get storage service from app state
        storage_service = request.app.state.storage_service

        # Query events from storage
        events, total, has_more = await storage_service.list_events(
            connection_id=connection_id,
            status_filter=status_filter if status_filter != "all" else None,
            limit=limit,
            offset=offset,
        )

        logger.info(
            "Inbox events retrieved",
            extra={
                "connection_id": connection_id,
                "count": len(events),
                "total": total,
                "has_more": has_more,
            },
        )

        metrics.add_metric(name="InboxEventsRetrieved", unit=MetricUnit.Count, value=len(events))

        # Convert to response model
        inbox_events = [
            InboxEvent(
                event_id=event["event_id"],
                connection_id=event["connection_id"],
                status=event["status"],
                event_data=event["event_data"],
                created_at=event["created_at"],
                updated_at=event["updated_at"],
            )
            for event in events
        ]

        return InboxResponse(
            events=inbox_events,
            total=total,
            limit=limit,
            offset=offset,
            has_more=has_more,
        )

    except Exception as e:
        logger.exception(
            "Error retrieving inbox events",
            extra={
                "connection_id": connection_id,
                "error_type": type(e).__name__,
            },
        )

        metrics.add_metric(name="InboxListErrors", unit=MetricUnit.Count, value=1)

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve inbox events",
        )


@router.post(
    "/ack",
    status_code=status.HTTP_200_OK,
    response_model=AckResponse,
    summary="Acknowledge Events",
    description="Acknowledge delivery of events",
    responses={
        200: {"description": "Events acknowledged successfully"},
        400: {"description": "Invalid request"},
        500: {"description": "Internal server error"},
    },
)
@tracer.capture_method
async def acknowledge_events(
    payload: AckRequest,
    request: Request,
) -> AckResponse:
    """
    Acknowledge delivery of events.

    This endpoint marks events as delivered, indicating they have been
    successfully consumed by a Zap or integration.

    Args:
        payload: Acknowledgment request with list of event IDs
        request: FastAPI request object with app state

    Returns:
        AckResponse with acknowledgment status

    Raises:
        HTTPException: If acknowledgment fails
    """
    logger.info(
        "Event acknowledgment requested",
        extra={
            "event_count": len(payload.event_ids),
            "event_ids": payload.event_ids[:10],  # Log first 10
        },
    )

    metrics.add_metric(name="AckRequests", unit=MetricUnit.Count, value=1)
    metrics.add_metric(name="EventsToAck", unit=MetricUnit.Count, value=len(payload.event_ids))

    try:
        # Get storage service from app state
        storage_service = request.app.state.storage_service

        # Acknowledge events in storage
        acknowledged, failed = await storage_service.acknowledge_events(
            event_ids=payload.event_ids
        )

        logger.info(
            "Events acknowledged",
            extra={
                "acknowledged": acknowledged,
                "failed_count": len(failed),
                "failed_ids": failed[:10],  # Log first 10 failures
            },
        )

        metrics.add_metric(name="EventsAcknowledged", unit=MetricUnit.Count, value=acknowledged)
        metrics.add_metric(name="EventsAckFailed", unit=MetricUnit.Count, value=len(failed))

        return AckResponse(
            status="success" if not failed else "partial_success",
            acknowledged=acknowledged,
            failed=failed,
            timestamp=datetime.utcnow().isoformat(),
        )

    except Exception as e:
        logger.exception(
            "Error acknowledging events",
            extra={
                "event_count": len(payload.event_ids),
                "error_type": type(e).__name__,
            },
        )

        metrics.add_metric(name="AckErrors", unit=MetricUnit.Count, value=1)

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to acknowledge events",
        )


@router.delete(
    "/{event_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete Event",
    description="Delete a specific event from the inbox",
    responses={
        204: {"description": "Event deleted successfully"},
        404: {"description": "Event not found"},
        500: {"description": "Internal server error"},
    },
)
@tracer.capture_method
async def delete_event(
    event_id: str,
    request: Request,
) -> None:
    """
    Delete a specific event from the inbox.

    Args:
        event_id: Unique event identifier
        request: FastAPI request object with app state

    Raises:
        HTTPException: If deletion fails or event not found
    """
    logger.info("Event deletion requested", extra={"event_id": event_id})

    metrics.add_metric(name="EventDeleteRequests", unit=MetricUnit.Count, value=1)

    try:
        # Get storage service from app state
        storage_service = request.app.state.storage_service

        # Delete event from storage
        deleted = await storage_service.delete_event(event_id)

        if not deleted:
            logger.warning("Event not found for deletion", extra={"event_id": event_id})
            metrics.add_metric(name="EventDeleteNotFound", unit=MetricUnit.Count, value=1)

            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Event {event_id} not found",
            )

        logger.info("Event deleted successfully", extra={"event_id": event_id})
        metrics.add_metric(name="EventsDeleted", unit=MetricUnit.Count, value=1)

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(
            "Error deleting event",
            extra={"event_id": event_id, "error_type": type(e).__name__},
        )

        metrics.add_metric(name="EventDeleteErrors", unit=MetricUnit.Count, value=1)

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete event",
        )
