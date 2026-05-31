"""
Internal Developer Platform — FastAPI application.

Endpoints:
  GET  /health                     — liveness check
  GET  /services                   — list service catalog
  POST /services                   — register a service
  GET  /services/{name}            — get service details
  PUT  /services/{name}            — update a service
  DELETE /services/{name}          — remove a service
  POST /services/{name}/deploy     — trigger a deployment (mocked)
  GET  /jobs/{job_id}              — check deployment job status
  GET  /templates                  — list golden-path templates
  POST /scaffold                   — scaffold a new service (returns zip)
"""

from __future__ import annotations

import io
import json
import logging
import os
import uuid
import zipfile
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Annotated

import redis.asyncio as aioredis
from fastapi import FastAPI, HTTPException, Query, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

import catalog
from models import (
    DeployJob,
    DeployRequest,
    DeployStatus,
    HealthCheck,
    ScaffoldRequest,
    ServiceCreate,
    ServiceResponse,
    ServiceUpdate,
    Template,
    TemplateVariable,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s — %(message)s")
logger = logging.getLogger(__name__)

# ── Configuration ─────────────────────────────────────────────────

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://idp:idppassword@postgres:5432/idpdb"
)
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
API_VERSION = "1.0.0"

_redis: aioredis.Redis | None = None

TEMPLATES: list[Template] = [
    Template(
        id="python-microservice",
        name="Python Microservice",
        description="FastAPI microservice with health check, structured logging, Docker, and GitHub Actions CI.",
        tech_stack=["python", "fastapi", "docker", "postgresql"],
        variables=[
            TemplateVariable(name="service_name", description="Service name (kebab-case)", required=True),
            TemplateVariable(name="team", description="Owning team", required=True),
            TemplateVariable(name="port", description="Service port", default="8080", required=False),
            TemplateVariable(name="python_version", description="Python version", default="3.12", required=False),
        ],
    ),
    Template(
        id="node-microservice",
        name="Node.js Microservice",
        description="Express.js microservice with TypeScript, Jest tests, Docker, and GitHub Actions CI.",
        tech_stack=["nodejs", "typescript", "express", "jest"],
        variables=[
            TemplateVariable(name="service_name", description="Service name (kebab-case)", required=True),
            TemplateVariable(name="team", description="Owning team", required=True),
            TemplateVariable(name="port", description="Service port", default="3000", required=False),
            TemplateVariable(name="node_version", description="Node.js version", default="20", required=False),
        ],
    ),
    Template(
        id="terraform-module",
        name="Terraform Module",
        description="Reusable Terraform module with variables, outputs, examples, and automated validation.",
        tech_stack=["terraform", "hcl"],
        variables=[
            TemplateVariable(name="module_name", description="Module name (kebab-case)", required=True),
            TemplateVariable(name="team", description="Owning team", required=True),
            TemplateVariable(name="cloud_provider", description="Target cloud: aws|gcp|azure", default="aws", required=False),
            TemplateVariable(name="terraform_version", description="Minimum Terraform version", default="1.5", required=False),
        ],
    ),
]

TEMPLATES_BY_ID = {t.id: t for t in TEMPLATES}

# ── Lifespan ──────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database and Redis connections on startup."""
    global _redis

    logger.info("Starting IDP API v%s", API_VERSION)

    try:
        await catalog.init_db(DATABASE_URL)
        logger.info("Database connected")
    except Exception as exc:
        logger.error("Database connection failed: %s", exc)

    try:
        _redis = aioredis.from_url(REDIS_URL, encoding="utf-8", decode_responses=True)
        await _redis.ping()
        logger.info("Redis connected")
    except Exception as exc:
        logger.warning("Redis connection failed (jobs will not persist): %s", exc)
        _redis = None

    yield

    if _redis:
        await _redis.aclose()
    logger.info("IDP API shutdown complete")


# ── App ───────────────────────────────────────────────────────────

app = FastAPI(
    title="Internal Developer Platform",
    description="Service catalog, golden-path templates, and deployment orchestration.",
    version=API_VERSION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Helpers ───────────────────────────────────────────────────────

async def _store_job(job: DeployJob) -> None:
    """Persist a deploy job to Redis with 24h TTL."""
    if _redis:
        await _redis.setex(
            f"job:{job.job_id}",
            86400,
            job.model_dump_json(),
        )


async def _get_job(job_id: str) -> DeployJob | None:
    """Retrieve a deploy job from Redis."""
    if not _redis:
        return None
    data = await _redis.get(f"job:{job_id}")
    return DeployJob.model_validate_json(data) if data else None


async def _simulate_deployment(job: DeployJob) -> None:
    """
    Background task that simulates a deployment pipeline.
    Updates job status through PENDING → RUNNING → SUCCESS in Redis.
    """
    import asyncio

    job.status = DeployStatus.RUNNING
    job.logs.append(f"[{datetime.utcnow().isoformat()}] Pulling image {job.image_tag}...")
    job.updated_at = datetime.utcnow()
    await _store_job(job)

    await asyncio.sleep(2)

    job.logs.append(f"[{datetime.utcnow().isoformat()}] Running pre-deploy checks...")
    await _store_job(job)

    await asyncio.sleep(2)

    job.logs.append(f"[{datetime.utcnow().isoformat()}] Deploying to {job.environment}...")
    await _store_job(job)

    await asyncio.sleep(3)

    job.status = DeployStatus.SUCCESS
    job.logs.append(f"[{datetime.utcnow().isoformat()}] ✅ Deployment complete.")
    job.updated_at = datetime.utcnow()
    await _store_job(job)

    await catalog.mark_deployed(job.service_name)
    logger.info("Deployment %s completed for %s", job.job_id, job.service_name)


# ── Routes: Health ────────────────────────────────────────────────

@app.get("/health", response_model=HealthCheck, tags=["system"])
async def health_check() -> HealthCheck:
    """Liveness probe. Returns API version and dependency status."""
    services = {}

    try:
        await catalog.list_services(limit=1)
        services["postgres"] = "ok"
    except Exception:
        services["postgres"] = "error"

    if _redis:
        try:
            await _redis.ping()
            services["redis"] = "ok"
        except Exception:
            services["redis"] = "error"
    else:
        services["redis"] = "unavailable"

    return HealthCheck(version=API_VERSION, services=services)


# ── Routes: Service Catalog ───────────────────────────────────────

@app.get("/services", response_model=list[ServiceResponse], tags=["catalog"])
async def list_services(
    team: Annotated[str | None, Query(description="Filter by team")] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ServiceResponse]:
    """List all services in the catalog, with optional team filter."""
    return await catalog.list_services(team=team, limit=limit, offset=offset)


@app.post("/services", response_model=ServiceResponse, status_code=201, tags=["catalog"])
async def register_service(payload: ServiceCreate) -> ServiceResponse:
    """Register a new service in the catalog."""
    existing = await catalog.get_service(payload.name)
    if existing:
        raise HTTPException(status_code=409, detail=f"Service '{payload.name}' already exists.")

    service_id = str(uuid.uuid4())
    return await catalog.create_service(service_id, payload)


@app.get("/services/{name}", response_model=ServiceResponse, tags=["catalog"])
async def get_service(name: str) -> ServiceResponse:
    """Get details for a single service by name."""
    service = await catalog.get_service(name)
    if not service:
        raise HTTPException(status_code=404, detail=f"Service '{name}' not found.")
    return service


@app.put("/services/{name}", response_model=ServiceResponse, tags=["catalog"])
async def update_service(name: str, payload: ServiceUpdate) -> ServiceResponse:
    """Update a service's metadata."""
    service = await catalog.update_service(name, payload)
    if not service:
        raise HTTPException(status_code=404, detail=f"Service '{name}' not found.")
    return service


@app.delete("/services/{name}", status_code=204, tags=["catalog"])
async def delete_service(name: str) -> None:
    """Remove a service from the catalog."""
    deleted = await catalog.delete_service(name)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Service '{name}' not found.")


# ── Routes: Deployments ───────────────────────────────────────────

@app.post("/services/{name}/deploy", response_model=DeployJob, status_code=202, tags=["deployments"])
async def trigger_deploy(
    name: str,
    payload: DeployRequest,
    background_tasks: BackgroundTasks,
) -> DeployJob:
    """
    Trigger a deployment for a service.
    Returns a job_id immediately; poll GET /jobs/{job_id} for status.
    The deployment pipeline is simulated asynchronously.
    """
    service = await catalog.get_service(name)
    if not service:
        raise HTTPException(status_code=404, detail=f"Service '{name}' not found.")

    job = DeployJob(
        service_name=name,
        image_tag=payload.image_tag,
        environment=payload.environment,
        triggered_by=payload.triggered_by,
        logs=[f"[{datetime.utcnow().isoformat()}] Deployment queued for {name}:{payload.image_tag}"],
    )

    await _store_job(job)
    background_tasks.add_task(_simulate_deployment, job)

    logger.info("Deployment triggered: job_id=%s service=%s", job.job_id, name)
    return job


@app.get("/jobs/{job_id}", response_model=DeployJob, tags=["deployments"])
async def get_job(job_id: str) -> DeployJob:
    """Check the status of a deployment job."""
    job = await _get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found (may have expired).")
    return job


# ── Routes: Templates & Scaffolding ──────────────────────────────

@app.get("/templates", response_model=list[Template], tags=["templates"])
async def list_templates() -> list[Template]:
    """List all available golden-path scaffold templates."""
    return TEMPLATES


@app.post("/scaffold", tags=["templates"])
async def scaffold_service(payload: ScaffoldRequest) -> StreamingResponse:
    """
    Scaffold a new service from a template.
    Returns a ZIP file containing all template files with variables substituted.
    """
    template = TEMPLATES_BY_ID.get(payload.template_id)
    if not template:
        raise HTTPException(status_code=404, detail=f"Template '{payload.template_id}' not found.")

    # Validate required variables
    missing = [
        v.name for v in template.variables
        if v.required and v.name not in payload.variables and v.default is None
        and v.name not in ("service_name", "team")  # these come from payload directly
    ]
    if missing:
        raise HTTPException(
            status_code=422,
            detail=f"Missing required template variables: {', '.join(missing)}"
        )

    # Build substitution context
    context = {
        "service_name": payload.service_name,
        "team": payload.team,
        **{v.name: v.default for v in template.variables if v.default},
        **payload.variables,
    }

    # Load template files from disk
    templates_dir = Path(__file__).parent / "templates" / payload.template_id
    zip_buffer = io.BytesIO()

    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        if templates_dir.exists():
            for template_file in templates_dir.rglob("*"):
                if template_file.is_file():
                    content = template_file.read_text(encoding="utf-8")
                    # Simple variable substitution: {{variable_name}}
                    for key, value in context.items():
                        content = content.replace("{{" + key + "}}", str(value))
                    # Relative path inside zip
                    rel_path = f"{payload.service_name}/{template_file.relative_to(templates_dir)}"
                    zf.writestr(rel_path, content)
        else:
            # Fallback: generate a basic README if template dir missing
            readme = f"# {payload.service_name}\n\nGenerated from template: {payload.template_id}\nTeam: {payload.team}\n"
            zf.writestr(f"{payload.service_name}/README.md", readme)

    zip_buffer.seek(0)
    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename={payload.service_name}.zip"},
    )
