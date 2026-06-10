"""
app/main.py
────────────
FastAPI application factory.
Configures middleware, routers, lifespan (startup/shutdown), and health check.
"""
import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.core.config import settings
from app.core.database import create_tables
from app.core.logging import logger
from app.api import webhooks, booking, meetings, leads, health
from app.services.scheduler_service import create_scheduler, scheduler as _scheduler_module
import app.services.scheduler_service as scheduler_service_module


# ── Lifespan ────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator:
    """
    Startup and shutdown lifecycle for the FastAPI app.
    - Creates DB tables (if not using Alembic)
    - Starts APScheduler
    - Registers recurring jobs (follow-up task executor)
    """
    logger.info("🚀 Sales Agent AI starting up...")

    # Create tables (use Alembic in production instead)
    try:
        create_tables()
        logger.info("✅ Database tables ready")
    except Exception as e:
        logger.error(f"❌ Database error: {e}")

    # Initialize and start APScheduler
    try:
        sched = create_scheduler()
        scheduler_service_module.scheduler = sched
        sched.start()
        logger.info("✅ APScheduler started")

        # Register recurring job: execute pending follow-ups every hour
        from app.agents.follow_up import execute_pending_followups
        scheduler_service_module.schedule_recurring(
            job_id="execute_pending_followups",
            func=execute_pending_followups,
            cron_expression="0 * * * *",  # Every hour
        )
        logger.info("✅ Follow-up executor job registered (hourly)")

    except Exception as e:
        logger.error(f"❌ Scheduler error: {e}")

    # Seed default sales rep if not exists
    try:
        _seed_default_sales_rep()
    except Exception as e:
        logger.warning(f"Could not seed sales rep: {e}")

    logger.info(f"✅ Sales Agent AI ready — {settings.APP_BASE_URL}")
    yield  # App runs here

    # ── Shutdown ────────────────────────────────────────────────
    logger.info("🛑 Shutting down...")
    if scheduler_service_module.scheduler:
        scheduler_service_module.scheduler.shutdown(wait=False)
        logger.info("✅ Scheduler stopped")
    try:
        from app.agents.persistence import close_checkpointer
        close_checkpointer()
        logger.info("LangGraph checkpointer closed")
    except Exception as e:
        logger.warning(f"Could not close LangGraph checkpointer: {e}")


def _seed_default_sales_rep() -> None:
    """Create the default sales rep if not already in DB."""
    from app.core.database import SessionLocal
    from app.models.sales_rep import SalesRep
    db = SessionLocal()
    try:
        existing = db.query(SalesRep).filter(SalesRep.email == settings.SALES_REP_EMAIL).first()
        if not existing:
            rep = SalesRep(
                name=settings.SALES_REP_NAME,
                email=settings.SALES_REP_EMAIL,
                calendar_id=settings.GOOGLE_CALENDAR_ID,
                timezone=settings.SCHEDULER_TIMEZONE,
                is_active=True,
            )
            db.add(rep)
            db.commit()
            logger.info(f"✅ Default sales rep seeded: {settings.SALES_REP_EMAIL}")
        else:
            logger.info(f"Sales rep already exists: {settings.SALES_REP_EMAIL}")
    finally:
        db.close()


# ── Application Factory ──────────────────────────────────────────
def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="Agentic AI Sales Follow-Up System",
        description=(
            "Fully automated AI SDR platform that qualifies leads, "
            "sends personalized emails, schedules Google Meet meetings, "
            "and manages the entire sales follow-up pipeline."
        ),
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    # ── Routers ──────────────────────────────────────────────────
    app.include_router(webhooks.router)
    app.include_router(booking.router)
    app.include_router(meetings.router)
    app.include_router(leads.router)
    app.include_router(health.router)

    # ── Templates for root redirect ─────────────────────────────
    templates = Jinja2Templates(directory="app/templates")

    # ── Routes ───────────────────────────────────────────────────
    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    async def root(request: Request):
        """Redirect root to leads dashboard."""
        return HTMLResponse(
            content='<meta http-equiv="refresh" content="0; url=/leads">',
            status_code=200,
        )

    @app.get("/health", tags=["Health"])
    async def health_check():
        """Compact service health endpoint."""
        return health.get_basic_health()

    # ── Global Exception Handler ─────────────────────────────────
    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        logger.opt(exception=True).error("Unhandled exception on {}: {}", request.url, str(exc))
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "error": str(exc)},
        )

    return app


# ── App Instance ─────────────────────────────────────────────────
app = create_app()


# ── Entry Point ──────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=(settings.ENVIRONMENT == "development"),
        log_level="info",
    )
