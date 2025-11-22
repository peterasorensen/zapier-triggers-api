"""
Configuration module for Zapier Triggers API.

This module defines the application settings using pydantic-settings,
allowing configuration through environment variables.
"""

from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.

    Attributes:
        AWS_REGION: AWS region for all AWS services.
        DYNAMODB_TABLE_NAME: DynamoDB table name for storing event subscriptions.
        SQS_QUEUE_URL: URL of the main SQS queue for event processing.
        SQS_DLQ_URL: URL of the SQS Dead Letter Queue for failed messages.
        API_GATEWAY_STAGE: API Gateway deployment stage (dev, staging, prod).
        LOG_LEVEL: Application logging level.
        CORS_ORIGINS: Allowed CORS origins (comma-separated).
        API_KEY_HEADER: Header name for API key authentication.
        JWT_SECRET_KEY: Secret key for JWT token signing (optional).
        JWT_ALGORITHM: Algorithm used for JWT token signing.
        ACCESS_TOKEN_EXPIRE_MINUTES: JWT token expiration time in minutes.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # AWS Configuration
    AWS_REGION: str = Field(
        default="us-east-1",
        description="AWS region for all AWS services",
    )

    DYNAMODB_TABLE_NAME: str = Field(
        default="zapier-triggers",
        description="DynamoDB table name for event subscriptions",
    )

    SQS_QUEUE_URL: str = Field(
        default="",
        description="URL of the main SQS queue for event processing",
    )

    SQS_DLQ_URL: str = Field(
        default="",
        description="URL of the SQS Dead Letter Queue for failed messages",
    )

    EVENTBRIDGE_BUS_NAME: str = Field(
        default="default",
        description="EventBridge event bus name for fan-out integration",
    )

    # API Gateway Configuration
    API_GATEWAY_STAGE: Literal["dev", "staging", "prod"] = Field(
        default="dev",
        description="API Gateway deployment stage",
    )

    # Logging Configuration
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default="INFO",
        description="Application logging level",
    )

    # CORS Configuration
    CORS_ORIGINS: str = Field(
        default="*",
        description="Allowed CORS origins (comma-separated)",
    )

    # Authentication Configuration
    API_KEY_HEADER: str = Field(
        default="X-API-Key",
        description="Header name for API key authentication",
    )

    API_KEY: str = Field(
        default="",
        description="API key for authenticating requests",
    )

    HMAC_SECRET: str = Field(
        default="",
        description="Shared secret for HMAC-SHA256 signature verification",
    )

    JWT_SECRET_KEY: str = Field(
        default="",
        description="Secret key for JWT token signing",
    )

    JWT_ALGORITHM: str = Field(
        default="HS256",
        description="Algorithm used for JWT token signing",
    )

    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(
        default=30,
        description="JWT token expiration time in minutes",
        gt=0,
    )

    @property
    def cors_origins_list(self) -> list[str]:
        """
        Parse CORS origins string into a list.

        Returns:
            List of allowed CORS origins.
        """
        if self.CORS_ORIGINS == "*":
            return ["*"]
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        """
        Check if the application is running in production mode.

        Returns:
            True if running in production, False otherwise.
        """
        return self.API_GATEWAY_STAGE == "prod"

    @property
    def is_development(self) -> bool:
        """
        Check if the application is running in development mode.

        Returns:
            True if running in development, False otherwise.
        """
        return self.API_GATEWAY_STAGE == "dev"


# Global settings instance
settings = Settings()
