"""
app/repositories/email_repository.py
──────────────────────────────────────
Data access layer for email log DB operations.
"""
from sqlalchemy.orm import Session
from sqlalchemy import desc
from typing import Optional
from datetime import datetime
from app.models.email_log import EmailLog
from app.models.follow_up_task import FollowUpTask
from app.core.logging import logger


class EmailRepository:
    """Database operations for email logs and follow-up tasks."""

    def __init__(self, db: Session):
        self.db = db

    def log_email(
        self,
        lead_id: int,
        email_type: str,
        subject: str,
        body: str,
        sent_to: str,
        gmail_message_id: Optional[str] = None,
        status: str = "SENT",
        error_message: Optional[str] = None,
    ) -> EmailLog:
        """Record an email that was sent (or attempted) to a lead."""
        log = EmailLog(
            lead_id=lead_id,
            email_type=email_type,
            subject=subject,
            body=body,
            sent_to=sent_to,
            gmail_message_id=gmail_message_id,
            status=status,
            error_message=error_message,
        )
        self.db.add(log)
        self.db.flush()
        logger.info(f"Logged email type={email_type} to={sent_to} status={status}")
        return log

    def get_emails_for_lead(self, lead_id: int) -> list[EmailLog]:
        """Get all emails sent to a specific lead."""
        return (
            self.db.query(EmailLog)
            .filter(EmailLog.lead_id == lead_id)
            .order_by(desc(EmailLog.sent_at))
            .all()
        )

    def count_emails_by_type(self, lead_id: int, email_type: str) -> int:
        """Count how many emails of a given type were sent to this lead."""
        return (
            self.db.query(EmailLog)
            .filter(EmailLog.lead_id == lead_id, EmailLog.email_type == email_type)
            .count()
        )

    def create_follow_up_task(
        self,
        lead_id: int,
        task_type: str,
        sequence_number: int,
        content: str,
        subject: str,
        scheduled_at: datetime,
    ) -> FollowUpTask:
        """Schedule a follow-up task for a lead."""
        task = FollowUpTask(
            lead_id=lead_id,
            task_type=task_type,
            sequence_number=sequence_number,
            content=content,
            subject=subject,
            scheduled_at=scheduled_at,
            status="PENDING",
        )
        self.db.add(task)
        self.db.flush()
        logger.info(f"Created follow-up task seq={sequence_number} for lead_id={lead_id}")
        return task

    def get_pending_follow_up_tasks(self) -> list[FollowUpTask]:
        """Get all follow-up tasks that are due to be executed."""
        return (
            self.db.query(FollowUpTask)
            .filter(
                FollowUpTask.status == "PENDING",
                FollowUpTask.scheduled_at <= datetime.utcnow(),
            )
            .all()
        )

    def mark_task_completed(self, task_id: int) -> None:
        """Mark a follow-up task as completed."""
        task = self.db.query(FollowUpTask).filter(FollowUpTask.id == task_id).first()
        if task:
            task.status = "COMPLETED"
            task.completed_at = datetime.utcnow()
            self.db.flush()
