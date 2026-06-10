"""
app/models/email_log.py
────────────────────────
SQLAlchemy model for the `email_logs` table.
Tracks every email sent through the system.
"""
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship
from app.core.database import Base


class EmailLog(Base):
    __tablename__ = "email_logs"

    id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True)

    # ── Email Type ──────────────────────────────────────────────
    # INITIAL | FOLLOWUP_1 | FOLLOWUP_2 | BOOKING_CONFIRM |
    # REMINDER_24H | REMINDER_1H | POST_MEETING | RE_ENGAGEMENT
    email_type = Column(String(50), nullable=False)

    # ── Email Content ───────────────────────────────────────────
    subject = Column(String(500), nullable=False)
    body = Column(Text, nullable=False)
    sent_to = Column(String(255), nullable=False)
    gmail_message_id = Column(String(255), nullable=True)

    # ── Engagement Tracking ─────────────────────────────────────
    sent_at = Column(DateTime(timezone=True), server_default=func.now())
    opened_at = Column(DateTime(timezone=True), nullable=True)
    clicked_at = Column(DateTime(timezone=True), nullable=True)

    # ── Status ──────────────────────────────────────────────────
    # SENT | FAILED | BOUNCED
    status = Column(String(20), default="SENT")
    error_message = Column(Text, nullable=True)

    # ── Relationships ───────────────────────────────────────────
    lead = relationship("Lead", back_populates="email_logs")

    def __repr__(self) -> str:
        return f"<EmailLog id={self.id} lead_id={self.lead_id} type={self.email_type}>"
