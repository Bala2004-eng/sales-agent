"""
app/models/follow_up_task.py
─────────────────────────────
SQLAlchemy model for the `follow_up_tasks` table.
Stores scheduled follow-up actions for leads after meetings.
"""
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship
from app.core.database import Base


class FollowUpTask(Base):
    __tablename__ = "follow_up_tasks"

    id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True)

    # ── Task Details ────────────────────────────────────────────
    # EMAIL_FOLLOWUP | CALL_REMINDER | PROPOSAL_SEND | RE_ENGAGEMENT
    task_type = Column(String(50), nullable=False)
    sequence_number = Column(Integer, default=1)  # Which step in the sequence

    # ── Content ─────────────────────────────────────────────────
    content = Column(Text, nullable=True)          # Email body or call script
    subject = Column(String(500), nullable=True)

    # ── Scheduling ──────────────────────────────────────────────
    scheduled_at = Column(DateTime(timezone=True), nullable=True, index=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # ── Status ──────────────────────────────────────────────────
    # PENDING | COMPLETED | SKIPPED | FAILED
    status = Column(String(20), default="PENDING", index=True)

    # ── Timestamps ──────────────────────────────────────────────
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # ── Relationships ───────────────────────────────────────────
    lead = relationship("Lead", back_populates="follow_up_tasks")

    def __repr__(self) -> str:
        return f"<FollowUpTask id={self.id} lead_id={self.lead_id} type={self.task_type} status={self.status}>"
