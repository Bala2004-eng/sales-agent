"""
app/repositories/meeting_repository.py
────────────────────────────────────────
Data access layer for meeting-related DB operations.
"""
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import desc
from typing import Optional
from datetime import datetime
from app.models.meeting import Meeting
from app.models.meeting_reminder import MeetingReminder
from app.models.sales_rep import SalesRep
from app.core.logging import logger


class MeetingRepository:
    """All database operations related to meetings and reminders."""

    def __init__(self, db: Session):
        self.db = db

    def create_meeting(
        self,
        lead_id: int,
        sales_rep_id: Optional[int],
        google_event_id: str,
        meet_link: str,
        title: str,
        scheduled_at: datetime,
        duration_minutes: int = 30,
    ) -> Meeting:
        """Create a new meeting record after Google Calendar event is created."""
        meeting = Meeting(
            lead_id=lead_id,
            sales_rep_id=sales_rep_id,
            google_event_id=google_event_id,
            meet_link=meet_link,
            title=title,
            scheduled_at=scheduled_at,
            duration_minutes=duration_minutes,
            status="SCHEDULED",
        )
        self.db.add(meeting)
        self.db.flush()
        logger.info(f"Created meeting id={meeting.id} for lead_id={lead_id}")
        return meeting

    def get_meeting_by_id(self, meeting_id: int) -> Optional[Meeting]:
        """Fetch a meeting by primary key with related objects."""
        return (
            self.db.query(Meeting)
            .options(
                joinedload(Meeting.lead),
                joinedload(Meeting.sales_rep),
                joinedload(Meeting.reminders),
            )
            .filter(Meeting.id == meeting_id)
            .first()
        )

    def get_meetings_by_lead(self, lead_id: int) -> list[Meeting]:
        """Get all meetings for a specific lead."""
        return (
            self.db.query(Meeting)
            .filter(Meeting.lead_id == lead_id)
            .order_by(desc(Meeting.created_at))
            .all()
        )

    def get_all_meetings(self, skip: int = 0, limit: int = 50) -> tuple[list[Meeting], int]:
        """List all meetings with pagination."""
        query = self.db.query(Meeting).options(
            joinedload(Meeting.lead),
            joinedload(Meeting.sales_rep),
        )
        total = query.count()
        meetings = query.order_by(desc(Meeting.scheduled_at)).offset(skip).limit(limit).all()
        return meetings, total

    def update_meeting_outcome(
        self,
        meeting_id: int,
        outcome: str,
        notes: Optional[str],
    ) -> Optional[Meeting]:
        """Log the outcome of a completed meeting."""
        meeting = self.db.query(Meeting).filter(Meeting.id == meeting_id).first()
        if meeting:
            meeting.outcome = outcome
            meeting.notes = notes
            meeting.status = "COMPLETED"
            meeting.outcome_logged_at = datetime.utcnow()
            self.db.flush()
            logger.info(f"Meeting id={meeting_id} outcome={outcome}")
        return meeting

    def get_upcoming_meetings(self, hours_ahead: int = 25) -> list[Meeting]:
        """Get meetings scheduled within the next N hours (for reminders)."""
        from datetime import timedelta
        now = datetime.utcnow()
        cutoff = now + timedelta(hours=hours_ahead)
        return (
            self.db.query(Meeting)
            .filter(
                Meeting.scheduled_at >= now,
                Meeting.scheduled_at <= cutoff,
                Meeting.status == "SCHEDULED",
            )
            .all()
        )

    def get_default_sales_rep(self) -> Optional[SalesRep]:
        """Return the first active sales rep (MVP: single rep)."""
        return self.db.query(SalesRep).filter(SalesRep.is_active == True).first()

    def create_reminder(
        self,
        meeting_id: int,
        reminder_type: str,
        recipient_email: str,
        scheduled_for: datetime,
    ) -> MeetingReminder:
        """Schedule a reminder for a meeting."""
        reminder = MeetingReminder(
            meeting_id=meeting_id,
            reminder_type=reminder_type,
            recipient_email=recipient_email,
            scheduled_for=scheduled_for,
            status="PENDING",
        )
        self.db.add(reminder)
        self.db.flush()
        return reminder

    def mark_reminder_sent(self, reminder_id: int) -> None:
        """Mark a reminder as sent."""
        reminder = self.db.query(MeetingReminder).filter(MeetingReminder.id == reminder_id).first()
        if reminder:
            reminder.status = "SENT"
            reminder.sent_at = datetime.utcnow()
            self.db.flush()
