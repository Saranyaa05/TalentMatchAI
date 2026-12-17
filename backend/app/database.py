from __future__ import annotations

import time
from typing import Any, Dict, Generator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    """SQLAlchemy declarative base for all database models."""


def build_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy engine tuned for PostgreSQL (Neon) or SQLite."""
    if database_url.startswith("sqlite"):
        return create_engine(
            database_url,
            connect_args={"check_same_thread": False},
            future=True,
        )
    return create_engine(
        database_url,
        pool_pre_ping=True,
        pool_recycle=300,
        pool_size=5,
        max_overflow=10,
        future=True,
    )


settings = get_settings()
engine = build_engine(settings.DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_connection(target_engine: Engine | None = None) -> Dict[str, Any]:
    """Run a lightweight connectivity check against the configured database."""
    eng = target_engine or engine
    start = time.perf_counter()
    try:
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
            dialect = eng.dialect.name
            version = None
            if dialect == "postgresql":
                version = conn.execute(text("SELECT version()")).scalar_one_or_none()
            elif dialect == "sqlite":
                version = conn.execute(text("SELECT sqlite_version()")).scalar_one_or_none()
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        return {
            "connected": True,
            "dialect": dialect,
            "version": version,
            "latency_ms": latency_ms,
            "error": None,
        }
    except Exception as exc:  # noqa: BLE001
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        return {
            "connected": False,
            "dialect": eng.dialect.name,
            "version": None,
            "latency_ms": latency_ms,
            "error": str(exc),
        }
