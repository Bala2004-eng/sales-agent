"""
Integration and deep health diagnostics.
"""
from fastapi import APIRouter
from pydantic import BaseModel, EmailStr
from sqlalchemy import text

from app.core.config import settings
from app.core.database import SessionLocal
from app.services import calendar_service, gemini_service, gmail_service
import app.services.scheduler_service as scheduler_service


router = APIRouter(prefix="/health", tags=["Health"])


class GmailHealthRequest(BaseModel):
    to: EmailStr | None = None


def _status(ok: bool) -> str:
    return "healthy" if ok else "unhealthy"


def check_database() -> dict:
    """Run a lightweight PostgreSQL connectivity check."""
    db = SessionLocal()
    try:
        db.execute(text("SELECT 1"))
        return {"success": True, "status": "healthy"}
    except Exception as exc:
        return {"success": False, "status": "unhealthy", "error": str(exc)}
    finally:
        db.close()


def check_scheduler() -> dict:
    """Report APScheduler state."""
    scheduler = scheduler_service.scheduler
    if scheduler is None:
        return {"success": False, "status": "unhealthy", "error": "Scheduler not initialized"}
    return {
        "success": scheduler.running,
        "status": _status(scheduler.running),
        "running": scheduler.running,
        "jobs": [job.id for job in scheduler.get_jobs()],
    }


def get_basic_health() -> dict:
    """Return compact health status for the core dependencies."""
    db = check_database()
    gmail = gmail_service.inspect_gmail_configuration()
    calendar = calendar_service.inspect_calendar_configuration()
    gemini_ok = bool(settings.GEMINI_API_KEY)
    dependencies = {
        "database": db["status"],
        "gmail": _status(gmail.get("configured", False)),
        "calendar": _status(calendar.get("configured", False)),
        "gemini": _status(gemini_ok),
    }

    return {
        "status": db["status"],
        **dependencies,
    }


def get_deep_health() -> dict:
    """Run live health checks for infrastructure and external services."""
    db = check_database()
    gmail = gmail_service.verify_gmail_access()
    calendar = calendar_service.verify_calendar_access()
    gemini = gemini_service.verify_gemini_access()
    scheduler = check_scheduler()

    return {
        "success": all([
            db["success"],
            gmail.get("success", False),
            calendar.get("success", False),
            gemini.get("success", False),
            scheduler.get("success", False),
        ]),
        "database": db,
        "gmail": gmail,
        "calendar": calendar,
        "gemini": gemini,
        "scheduler": scheduler,
    }


@router.post("/gmail")
def health_gmail(payload: GmailHealthRequest | None = None) -> dict:
    """Send a diagnostic email through Gmail."""
    recipient = (
        payload.to
        if payload and payload.to
        else settings.HEALTHCHECK_EMAIL_TO
        or settings.SALES_REP_EMAIL
    )
    return gmail_service.send_test_email(str(recipient))


@router.get("/calendar")
def health_calendar() -> dict:
    """Verify Calendar read/write access."""
    return calendar_service.verify_calendar_access()


@router.post("/meet")
def health_meet() -> dict:
    """Verify Google Meet link generation with a temporary event."""
    return calendar_service.verify_meet_creation()


@router.get("/deep")
def health_deep() -> dict:
    """Run deep diagnostics for PostgreSQL, Gmail, Calendar, Gemini, and Scheduler."""
    return get_deep_health()
