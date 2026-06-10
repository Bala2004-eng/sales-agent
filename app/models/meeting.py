"""
app/models/meeting.py
──────────────────────
SQLAlchemy model for the `meetings` table.
Stores Google Calendar events and Google Meet links.
"""
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship
from app.core.database import Base


class Meeting(Base):
    __tablename__ = "meetings"

    id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True)
    sales_rep_id = Column(Integer, ForeignKey("sales_reps.id"), nullable=True, index=True)

    # ── Google Calendar Data ────────────────────────────────────
    google_event_id = Column(String(255), nullable=True, unique=True)
    meet_link = Column(String(500), nullable=True)

    # ── Meeting Details ─────────────────────────────────────────
    title = Column(String(500), nullable=True)
    scheduled_at = Column(DateTime(timezone=True), nullable=True, index=True)
    duration_minutes = Column(Integer, default=30)

    # ── Status ──────────────────────────────────────────────────
    # SCHEDULED → COMPLETED | CANCELLED | NO_SHOW
    status = Column(String(50), default="SCHEDULED", index=True)

    # ── Outcome (filled after meeting) ──────────────────────────
    # WON | LOST | FOLLOW_UP | NO_SHOW
    outcome = Column(String(50), nullable=True)
    notes = Column(Text, nullable=True)
    outcome_logged_at = Column(DateTime(timezone=True), nullable=True)

    # ── Timestamps ──────────────────────────────────────────────
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # ── Relationships ───────────────────────────────────────────
    lead = relationship("Lead", back_populates="meetings")
    sales_rep = relationship("SalesRep", back_populates="meetings")
    reminders = relationship("MeetingReminder", back_populates="meeting", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Meeting id={self.id} lead_id={self.lead_id} status={self.status}>"
