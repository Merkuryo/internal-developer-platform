"""
Seed the IDP database with example services.
Usage: python seed.py
Env: DATABASE_URL (defaults to postgresql+asyncpg://idp:idppassword@localhost:5432/idpdb)
"""

from __future__ import annotations

import asyncio
import os
import sys
import uuid
from datetime import datetime, timedelta
import random

# Allow importing from parent api/ directory
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "api"))

import catalog
from models import HealthStatus, ServiceCreate

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://idp:idppassword@localhost:5432/idpdb"
)

SEED_SERVICES = [
    ServiceCreate(
        name="api-gateway",
        description="Central API gateway routing traffic to all backend services. Handles auth, rate limiting, and observability.",
        team="platform",
        tech_stack=["python", "fastapi", "redis", "nginx"],
        repo_url="https://github.com/example/api-gateway",
        runbook_url="https://wiki.example.com/runbooks/api-gateway",
        tags={"tier": "1", "pci": "true"},
    ),
    ServiceCreate(
        name="user-service",
        description="Manages user accounts, authentication, and authorization. Integrates with OAuth providers.",
        team="identity",
        tech_stack=["python", "fastapi", "postgresql", "redis"],
        repo_url="https://github.com/example/user-service",
        runbook_url="https://wiki.example.com/runbooks/user-service",
        tags={"tier": "1", "pii": "true"},
    ),
    ServiceCreate(
        name="payment-processor",
        description="Handles payment transactions via Stripe. PCI-DSS compliant, isolated network segment.",
        team="payments",
        tech_stack=["python", "fastapi", "postgresql", "stripe"],
        repo_url="https://github.com/example/payment-processor",
        runbook_url="https://wiki.example.com/runbooks/payments",
        tags={"tier": "1", "pci": "true", "compliance": "pci-dss"},
    ),
    ServiceCreate(
        name="notification-service",
        description="Sends email, SMS, and push notifications. Uses templated messages with multi-language support.",
        team="platform",
        tech_stack=["nodejs", "typescript", "redis", "sendgrid"],
        repo_url="https://github.com/example/notification-service",
        runbook_url="https://wiki.example.com/runbooks/notifications",
        tags={"tier": "2"},
    ),
    ServiceCreate(
        name="product-catalog",
        description="Manages the product catalog with search, filtering, and recommendation features.",
        team="commerce",
        tech_stack=["python", "fastapi", "postgresql", "elasticsearch"],
        repo_url="https://github.com/example/product-catalog",
        runbook_url="https://wiki.example.com/runbooks/catalog",
        tags={"tier": "1"},
    ),
    ServiceCreate(
        name="inventory-service",
        description="Real-time inventory tracking and warehouse management. Integrates with shipping providers.",
        team="commerce",
        tech_stack=["java", "spring-boot", "postgresql", "kafka"],
        repo_url="https://github.com/example/inventory-service",
        runbook_url="https://wiki.example.com/runbooks/inventory",
        tags={"tier": "1"},
    ),
    ServiceCreate(
        name="analytics-pipeline",
        description="Data pipeline ingesting events into the data warehouse. Powers dashboards and ML models.",
        team="data",
        tech_stack=["python", "apache-kafka", "bigquery", "dbt"],
        repo_url="https://github.com/example/analytics-pipeline",
        runbook_url="https://wiki.example.com/runbooks/analytics",
        tags={"tier": "2", "data-classification": "internal"},
    ),
    ServiceCreate(
        name="ml-inference-api",
        description="Serves machine learning models for product recommendations and fraud detection.",
        team="data",
        tech_stack=["python", "fastapi", "pytorch", "redis"],
        repo_url="https://github.com/example/ml-inference",
        runbook_url="https://wiki.example.com/runbooks/ml",
        tags={"tier": "2", "gpu": "true"},
    ),
    ServiceCreate(
        name="frontend-web",
        description="Main customer-facing web application. React SPA served via CDN.",
        team="frontend",
        tech_stack=["typescript", "react", "nextjs", "tailwind"],
        repo_url="https://github.com/example/frontend-web",
        runbook_url="https://wiki.example.com/runbooks/frontend",
        tags={"tier": "1", "cdn": "cloudfront"},
    ),
    ServiceCreate(
        name="admin-dashboard",
        description="Internal admin tooling for customer support, order management, and operations.",
        team="platform",
        tech_stack=["typescript", "react", "nodejs", "postgresql"],
        repo_url="https://github.com/example/admin-dashboard",
        runbook_url="https://wiki.example.com/runbooks/admin",
        tags={"tier": "2", "internal": "true"},
    ),
]

HEALTH_STATUSES = [HealthStatus.HEALTHY] * 6 + [HealthStatus.DEGRADED] * 2 + [HealthStatus.UNKNOWN] * 2


async def seed() -> None:
    """Seed the database with example services."""
    print(f"Connecting to: {DATABASE_URL}")
    await catalog.init_db(DATABASE_URL)
    print("Database initialized.")

    seeded = 0
    for i, svc in enumerate(SEED_SERVICES):
        existing = await catalog.get_service(svc.name)
        if existing:
            print(f"  skip  {svc.name} (already exists)")
            continue

        service_id = str(uuid.uuid4())
        created = await catalog.create_service(service_id, svc)

        # Assign random health status and last_deployed
        from sqlalchemy import update
        from catalog import ServiceRecord, get_session

        async with await get_session() as session:
            days_ago = random.randint(0, 30)
            await session.execute(
                update(ServiceRecord)
                .where(ServiceRecord.name == svc.name)
                .values(
                    health=HEALTH_STATUSES[i % len(HEALTH_STATUSES)].value,
                    last_deployed=datetime.utcnow() - timedelta(days=days_ago),
                )
            )
            await session.commit()

        print(f"  ✅ seeded {svc.name} (team: {svc.team})")
        seeded += 1

    print(f"\nDone. {seeded} services seeded.")


if __name__ == "__main__":
    asyncio.run(seed())
