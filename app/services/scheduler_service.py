"""
app/services/scheduler_service.py
───────────────────────────────────
APScheduler setup for background job scheduling.
Handles meeting reminders and follow-up task execution.
"""
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.executors.pool import ThreadPoolExecutor
from apscheduler.events import EVENT_JOB_ERROR, EVENT_JOB_EXECUTED
from datetime import datetime
from typing import Optional

from app.core.config import settings
from app.core.logging import logger


def _job_listener(event):
    """Log job execution results."""
    if event.exception:
        logger.error(f"Scheduled job {event.job_id} FAILED: {event.exception}")
    else:
        logger.info(f"Scheduled job {event.job_id} completed successfully")


def create_scheduler() -> BackgroundScheduler:
    """
    Create and configure the APScheduler instance.

    Uses SQLAlchemy job store so jobs survive app restarts.
    Thread pool executor runs jobs in background threads.
    """
    jobstores = {
        "default": SQLAlchemyJobStore(url=settings.DATABASE_URL),
    }
    executors = {
        "default": ThreadPoolExecutor(max_workers=5),
    }
    job_defaults = {
        "coalesce": True,        # If multiple triggers fire at once, run once
        "max_instances": 1,      # Don't run same job concurrently
        "misfire_grace_time": 60 * 5,  # 5-minute grace window for misfired jobs
    }

    scheduler = BackgroundScheduler(
        jobstores=jobstores,
        executors=executors,
        job_defaults=job_defaults,
        timezone=settings.SCHEDULER_TIMEZONE,
    )
    scheduler.add_listener(_job_listener, EVENT_JOB_ERROR | EVENT_JOB_EXECUTED)
    return scheduler


# Global scheduler instance (initialized in main.py lifespan)
scheduler: Optional[BackgroundScheduler] = None


def get_scheduler() -> BackgroundScheduler:
    """Return the global scheduler instance."""
    global scheduler
    if scheduler is None:
        raise RuntimeError("Scheduler not initialized. Call create_scheduler() first.")
    return scheduler


def schedule_reminder(
    job_id: str,
    func,
    run_at: datetime,
    kwargs: dict,
) -> None:
    """
    Schedule a one-time job (e.g., meeting reminder).

    Args:
        job_id: Unique identifier for this job
        func: The function to call
        run_at: When to run it (datetime)
        kwargs: Arguments to pass to the function
    """
    sched = get_scheduler()
    sched.add_job(
        func=func,
        trigger="date",
        run_date=run_at,
        id=job_id,
        kwargs=kwargs,
        replace_existing=True,
    )
    logger.info(f"Scheduled job={job_id} at {run_at}")


def schedule_recurring(
    job_id: str,
    func,
    cron_expression: str,
) -> None:
    """
    Schedule a recurring job using cron expression.

    Example: cron_expression="0 * * * *" runs every hour.
    """
    sched = get_scheduler()
    minute, hour, day, month, dow = cron_expression.split()
    sched.add_job(
        func=func,
        trigger="cron",
        minute=minute,
        hour=hour,
        day=day,
        month=month,
        day_of_week=dow,
        id=job_id,
        replace_existing=True,
    )
    logger.info(f"Scheduled recurring job={job_id} cron='{cron_expression}'")
