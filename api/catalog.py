"""Service catalog CRUD operations backed by PostgreSQL via SQLAlchemy."""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    String,
    Text,
    delete,
    select,
    update,
)
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from models import HealthStatus, ServiceCreate, ServiceResponse, ServiceUpdate

logger = logging.getLogger(__name__)


# ── ORM Model ─────────────────────────────────────────────────────

class Base(DeclarativeBase):
    pass


class ServiceRecord(Base):
    """SQLAlchemy ORM model for a service in the catalog."""

    __tablename__ = "services"

    id = Column(String, primary_key=True)
    name = Column(String, unique=True, nullable=False, index=True)
    description = Column(Text, nullable=False)
    team = Column(String, nullable=False, index=True)
    tech_stack = Column(JSON, nullable=False, default=list)
    repo_url = Column(String, nullable=False, default="")
    runbook_url = Column(String, nullable=False, default="")
    tags = Column(JSON, nullable=False, default=dict)
    health = Column(String, nullable=False, default=HealthStatus.UNKNOWN.value)
    last_deployed = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)


# ── Database Engine ───────────────────────────────────────────────

_engine = None
_session_factory: async_sessionmaker | None = None


async def init_db(database_url: str) -> None:
    """Initialize the async SQLAlchemy engine and create tables."""
    global _engine, _session_factory

    _engine = create_async_engine(database_url, echo=False, pool_pre_ping=True)
    _session_factory = async_sessionmaker(_engine, expire_on_commit=False)

    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    logger.info("Database initialized")


async def get_session() -> AsyncSession:
    """Return a new async database session."""
    if _session_factory is None:
        raise RuntimeError("Database not initialized. Call init_db() first.")
    return _session_factory()


def _record_to_response(record: ServiceRecord) -> ServiceResponse:
    """Convert an ORM record to a Pydantic response model."""
    return ServiceResponse(
        id=record.id,
        name=record.name,
        description=record.description,
        team=record.team,
        tech_stack=record.tech_stack or [],
        repo_url=record.repo_url or "",
        runbook_url=record.runbook_url or "",
        tags=record.tags or {},
        health=HealthStatus(record.health),
        last_deployed=record.last_deployed,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


# ── CRUD ──────────────────────────────────────────────────────────

async def list_services(team: str | None = None, limit: int = 100, offset: int = 0) -> list[ServiceResponse]:
    """Retrieve all services, optionally filtered by team."""
    async with await get_session() as session:
        stmt = select(ServiceRecord).order_by(ServiceRecord.name).limit(limit).offset(offset)
        if team:
            stmt = stmt.where(ServiceRecord.team == team)
        result = await session.execute(stmt)
        return [_record_to_response(r) for r in result.scalars()]


async def get_service(name: str) -> ServiceResponse | None:
    """Retrieve a single service by name. Returns None if not found."""
    async with await get_session() as session:
        stmt = select(ServiceRecord).where(ServiceRecord.name == name)
        result = await session.execute(stmt)
        record = result.scalar_one_or_none()
        return _record_to_response(record) if record else None


async def create_service(service_id: str, payload: ServiceCreate) -> ServiceResponse:
    """Insert a new service into the catalog."""
    async with await get_session() as session:
        now = datetime.utcnow()
        record = ServiceRecord(
            id=service_id,
            name=payload.name,
            description=payload.description,
            team=payload.team,
            tech_stack=payload.tech_stack,
            repo_url=payload.repo_url,
            runbook_url=payload.runbook_url,
            tags=payload.tags,
            health=HealthStatus.UNKNOWN.value,
            created_at=now,
            updated_at=now,
        )
        session.add(record)
        await session.commit()
        await session.refresh(record)
        return _record_to_response(record)


async def update_service(name: str, payload: ServiceUpdate) -> ServiceResponse | None:
    """Partially update a service. Returns None if not found."""
    async with await get_session() as session:
        stmt = select(ServiceRecord).where(ServiceRecord.name == name)
        result = await session.execute(stmt)
        record = result.scalar_one_or_none()
        if not record:
            return None

        updates = payload.model_dump(exclude_none=True)
        if "health" in updates:
            updates["health"] = updates["health"].value
        updates["updated_at"] = datetime.utcnow()

        for key, value in updates.items():
            setattr(record, key, value)

        await session.commit()
        await session.refresh(record)
        return _record_to_response(record)


async def delete_service(name: str) -> bool:
    """Delete a service by name. Returns True if deleted, False if not found."""
    async with await get_session() as session:
        stmt = delete(ServiceRecord).where(ServiceRecord.name == name)
        result = await session.execute(stmt)
        await session.commit()
        return result.rowcount > 0


async def mark_deployed(name: str) -> None:
    """Update last_deployed timestamp for a service."""
    async with await get_session() as session:
        stmt = (
            update(ServiceRecord)
            .where(ServiceRecord.name == name)
            .values(last_deployed=datetime.utcnow(), updated_at=datetime.utcnow())
        )
        await session.execute(stmt)
        await session.commit()
