"""Pydantic response schemas for root and health endpoints."""

from typing import Literal

from pydantic import BaseModel


class RootResponse(BaseModel):
    """Root API metadata response."""

    name: str
    version: str
    environment: str
    status: str
    docs_url: str
    health_url: str


class HealthServicesStatus(BaseModel):
    """Safe dependency status flags (never exposes credentials or host details)."""

    postgresql: Literal["connected", "unavailable"]
    redis: Literal["connected", "unavailable", "degraded", "uninitialized"]


class HealthResponse(BaseModel):
    """Health check response payload."""

    status: Literal["healthy", "degraded", "unhealthy"]
    application: str
    version: str
    environment: str
    services: HealthServicesStatus
