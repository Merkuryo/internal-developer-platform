"""Pydantic models for the Internal Developer Platform API."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, HttpUrl


class HealthStatus(str, Enum):
    """Health status of a service."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    DOWN = "down"
    UNKNOWN = "unknown"


class DeployStatus(str, Enum):
    """Deployment job status."""
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"


class ServiceCreate(BaseModel):
    """Payload to register a new service in the catalog."""

    name: str = Field(..., min_length=2, max_length=64, pattern=r"^[a-z][a-z0-9-]+$",
                      description="Service name (lowercase, hyphens allowed)")
    description: str = Field(..., max_length=500)
    team: str = Field(..., max_length=64, description="Owning team name")
    tech_stack: list[str] = Field(default_factory=list, description="e.g. ['python', 'fastapi', 'postgres']")
    repo_url: str = Field(default="", description="Source repository URL")
    runbook_url: str = Field(default="", description="Runbook or documentation URL")
    tags: dict[str, str] = Field(default_factory=dict, description="Arbitrary key-value metadata")


class ServiceResponse(ServiceCreate):
    """Service as returned by the API (includes server-generated fields)."""

    id: str
    health: HealthStatus = HealthStatus.UNKNOWN
    last_deployed: datetime | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ServiceUpdate(BaseModel):
    """Partial update payload for a service."""

    description: str | None = None
    team: str | None = None
    tech_stack: list[str] | None = None
    repo_url: str | None = None
    runbook_url: str | None = None
    tags: dict[str, str] | None = None
    health: HealthStatus | None = None


class DeployRequest(BaseModel):
    """Request to trigger a deployment for a service."""

    image_tag: str = Field(default="latest", description="Docker image tag to deploy")
    environment: str = Field(default="staging", description="Target environment")
    triggered_by: str = Field(default="api", description="Who triggered the deploy")
    config_overrides: dict[str, Any] = Field(
        default_factory=dict,
        description="Optional runtime config overrides"
    )


class DeployJob(BaseModel):
    """A deployment job (mock implementation)."""

    job_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    service_name: str
    image_tag: str
    environment: str
    triggered_by: str
    status: DeployStatus = DeployStatus.PENDING
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    logs: list[str] = Field(default_factory=list)
    error: str | None = None

    model_config = {"from_attributes": True}


class TemplateVariable(BaseModel):
    """A variable in a scaffold template."""

    name: str
    description: str
    default: str | None = None
    required: bool = True


class Template(BaseModel):
    """A golden-path scaffold template."""

    id: str
    name: str
    description: str
    tech_stack: list[str]
    variables: list[TemplateVariable]
    author: str = "platform-team"
    version: str = "1.0.0"


class ScaffoldRequest(BaseModel):
    """Request to scaffold a new service from a template."""

    template_id: str = Field(..., description="Template ID to use")
    service_name: str = Field(..., min_length=2, max_length=64, pattern=r"^[a-z][a-z0-9-]+$")
    team: str
    variables: dict[str, str] = Field(
        default_factory=dict,
        description="Template variable values"
    )


class HealthCheck(BaseModel):
    """API health check response."""

    status: str = "ok"
    version: str = "1.0.0"
    services: dict[str, str] = Field(default_factory=dict)
