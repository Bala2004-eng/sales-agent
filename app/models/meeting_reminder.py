"""
app/models/meeting_reminder.py
───────────────────────────────
SQLAlchemy model for the `meeting_reminders` table.
Tracks reminder emails sent before meetings.
"""
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship
from app.core.database import Base


class MeetingReminder(Base):
    __tablename__ = "meeting_reminders"

    id = Column(Integer, primary_key=True, index=True)
    meeting_id = Column(Integer, ForeignKey("meetings.id", ondelete="CASCADE"), nullable=False, index=True)

    # ── Reminder Type ───────────────────────────────────────────
    # 24H | 1H | 15MIN
    reminder_type = Column(String(10), nullable=False)

    # ── Recipient ───────────────────────────────────────────────
    recipient_email = Column(String(255), nullable=False)

    # ── Status ──────────────────────────────────────────────────
    # PENDING | SENT | FAILED
    status = Column(String(20), default="PENDING")

    sent_at = Column(DateTime(timezone=True), nullable=True)
    scheduled_for = Column(DateTime(timezone=True), nullable=True)

    # ── Timestamps ──────────────────────────────────────────────
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # ── Relationships ───────────────────────────────────────────
    meeting = relationship("Meeting", back_populates="reminders")

    def __repr__(self) -> str:
        return f"<MeetingReminder id={self.id} meeting_id={self.meeting_id} type={self.reminder_type}>"
