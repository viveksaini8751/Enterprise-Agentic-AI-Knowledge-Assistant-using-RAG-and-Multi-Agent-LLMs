"""Database engine creation with PostgreSQL support and SQLite local fallback."""

from __future__ import annotations

import threading
from contextlib import contextmanager
from typing import Any, Dict, Generator, Optional

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from backend.core.config import get_settings
from backend.core.logging import get_logger
from backend.database.models import Base

logger = get_logger(__name__)

_DB_LOCK = threading.Lock()
_ENGINE: Optional[Engine] = None
_SESSION_FACTORY: Optional[sessionmaker[Session]] = None
_BACKEND_KIND: str = "sqlite"


def _create_resilient_engine() -> tuple[Engine, str]:
    settings = get_settings()
    primary_url = settings.database_url.strip()

    if primary_url:
        try:
            engine = create_engine(primary_url, pool_pre_ping=True, future=True)
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            logger.info("Connected to primary database")
            return engine, "postgresql" if "postgres" in primary_url else "custom"
        except Exception as exc:
            logger.warning("Primary database unavailable (%s); falling back to SQLite", exc)

    settings.sqlite_fallback_path.parent.mkdir(parents=True, exist_ok=True)
    sqlite_url = f"sqlite:///{settings.sqlite_fallback_path.resolve().as_posix()}"
    engine = create_engine(
        sqlite_url,
        connect_args={"check_same_thread": False, "timeout": 30},
        future=True,
    )
    with engine.connect() as conn:
        conn.execute(text("PRAGMA journal_mode=WAL;"))
        conn.commit()
    logger.info("Connected to SQLite database at %s", settings.sqlite_fallback_path)
    return engine, "sqlite"


def get_engine() -> Engine:
    """Return the cached SQLAlchemy engine."""
    global _ENGINE, _SESSION_FACTORY, _BACKEND_KIND
    with _DB_LOCK:
        if _ENGINE is None:
            _ENGINE, _BACKEND_KIND = _create_resilient_engine()
            Base.metadata.create_all(bind=_ENGINE)
            _SESSION_FACTORY = sessionmaker(
                bind=_ENGINE,
                autocommit=False,
                autoflush=False,
                expire_on_commit=False,
            )
        return _ENGINE


def get_session_factory() -> sessionmaker[Session]:
    """Return the cached sessionmaker, initializing tables if needed."""
    get_engine()
    assert _SESSION_FACTORY is not None
    return _SESSION_FACTORY


def init_db() -> None:
    """Initialize database schema."""
    get_engine()


@contextmanager
def get_db_session() -> Generator[Session, None, None]:
    """Provide a transactional SQLAlchemy session scope."""
    factory = get_session_factory()
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a SQLAlchemy session."""
    factory = get_session_factory()
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def check_database_health() -> Dict[str, Any]:
    """Return relational database health and backend type."""
    try:
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "healthy", "backend": _BACKEND_KIND, "connected": True}
    except Exception as exc:
        return {"status": "unhealthy", "backend": _BACKEND_KIND, "connected": False, "error": str(exc)}
