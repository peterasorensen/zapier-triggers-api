"""
FastAPI application for Zapier Triggers API.

This module sets up the FastAPI application with all necessary routers,
middleware, exception handlers, and lifecycle events.
"""
from contextlib import asynccontextmanager
from typing import Any, Dict

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from aws_lambda_powertools import Logger, Tracer, Metrics
from aws_lambda_powertools.metrics import MetricUnit

from src.api.routers import events, inbox, health
from src.services.event_processor import EventProcessor
from src.services.storage_service import StorageService
from src.services.queue_service import QueueService

# Initialize AWS Lambda Powertools
logger = Logger(service="triggers-api")
tracer = Tracer(service="triggers-api")
metrics = Metrics(namespace="TriggersAPI", service="triggers-api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for FastAPI application.

    Handles startup and shutdown events for the application,
    initializing services and cleaning up resources.
    """
    # Startup
    logger.info("Starting Triggers API application")

    # Initialize services
    storage_service = StorageService()
    queue_service = QueueService()
    event_processor = EventProcessor(
        storage_service=storage_service,
        queue_service=queue_service
    )

    # Store services in app state
    app.state.storage_service = storage_service
    app.state.queue_service = queue_service
    app.state.event_processor = event_processor

    logger.info("Services initialized successfully")
    metrics.add_metric(name="AppStartup", unit=MetricUnit.Count, value=1)

    yield

    # Shutdown
    logger.info("Shutting down Triggers API application")
    metrics.add_metric(name="AppShutdown", unit=MetricUnit.Count, value=1)


# Create FastAPI application
app = FastAPI(
    title="Zapier Triggers API",
    description="Unified API for real-time event-driven automation on Zapier",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)


# Configure CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "X-Trace-ID"],
)


# Exception Handlers
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """
    Handle validation errors from request parsing.

    Args:
        request: The incoming request
        exc: The validation exception

    Returns:
        JSONResponse with error details
    """
    logger.error(
        "Validation error",
        extra={
            "path": request.url.path,
            "errors": exc.errors(),
        },
    )

    metrics.add_metric(name="ValidationErrors", unit=MetricUnit.Count, value=1)

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": "validation_error",
            "message": "Request validation failed",
            "details": exc.errors(),
        },
    )


@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError) -> JSONResponse:
    """
    Handle value errors from business logic.

    Args:
        request: The incoming request
        exc: The value error exception

    Returns:
        JSONResponse with error details
    """
    logger.error(
        "Value error",
        extra={
            "path": request.url.path,
            "error": str(exc),
        },
    )

    metrics.add_metric(name="ValueErrors", unit=MetricUnit.Count, value=1)

    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={
            "error": "bad_request",
            "message": str(exc),
        },
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """
    Handle all uncaught exceptions.

    Args:
        request: The incoming request
        exc: The exception

    Returns:
        JSONResponse with error details
    """
    logger.exception(
        "Unhandled exception",
        extra={
            "path": request.url.path,
            "error_type": type(exc).__name__,
        },
    )

    metrics.add_metric(name="UnhandledErrors", unit=MetricUnit.Count, value=1)

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "internal_server_error",
            "message": "An unexpected error occurred",
        },
    )


# Middleware for request logging and metrics
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """
    Log all incoming requests and add metrics.

    Args:
        request: The incoming request
        call_next: The next middleware or route handler

    Returns:
        Response from the next handler
    """
    logger.info(
        "Incoming request",
        extra={
            "method": request.method,
            "path": request.url.path,
            "client_host": request.client.host if request.client else None,
        },
    )

    metrics.add_metric(name="RequestCount", unit=MetricUnit.Count, value=1)

    response = await call_next(request)

    # Add custom headers
    response.headers["X-API-Version"] = "1.0.0"

    logger.info(
        "Request completed",
        extra={
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
        },
    )

    metrics.add_metric(
        name="ResponseStatusCode",
        unit=MetricUnit.Count,
        value=1,
        dimensions={"StatusCode": str(response.status_code)},
    )

    return response


# Include routers
app.include_router(health.router, prefix="/health", tags=["Health"])
app.include_router(events.router, prefix="/events", tags=["Events"])
app.include_router(inbox.router, prefix="/inbox", tags=["Inbox"])


# Root endpoint
@app.get("/", tags=["Root"])
@tracer.capture_method
async def root() -> Dict[str, Any]:
    """
    Root endpoint providing API information.

    Returns:
        Dictionary with API information
    """
    return {
        "service": "Zapier Triggers API",
        "version": "1.0.0",
        "status": "operational",
        "endpoints": {
            "health": "/health",
            "events": "/events",
            "inbox": "/inbox",
            "docs": "/docs",
        },
    }
