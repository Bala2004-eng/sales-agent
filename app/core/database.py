"""
app/core/database.py
─────────────────────
SQLAlchemy engine setup, session management, and Base declarative class.
All models import Base from here to register with Alembic.
"""
from sqlalchemy import create_engine, event
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from typing import Generator
from app.core.config import settings
from app.core.logging import logger

# ── Engine ──────────────────────────────────────────────────────
engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,          # Reconnect if connection drops
    pool_size=10,                # Connection pool size
    max_overflow=20,             # Extra connections allowed beyond pool_size
    pool_timeout=30,             # Seconds to wait for a connection
    echo=(settings.ENVIRONMENT == "development"),  # Log SQL in dev
)

# ── Session Factory ─────────────────────────────────────────────
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

# ── Declarative Base ────────────────────────────────────────────
Base = declarative_base()


# ── Dependency ──────────────────────────────────────────────────
def get_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency that provides a database session per request.
    Automatically rolls back on error and closes the session.

    Usage:
        @router.get("/leads")
        def get_leads(db: Session = Depends(get_db)):
            ...
    """
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.error(f"Database session error: {exc}")
        raise
    finally:
        db.close()


def create_tables() -> None:
    """Create all tables defined in models (used for initial setup / testing)."""
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables created successfully")
