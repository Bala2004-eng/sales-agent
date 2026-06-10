"""
app/models/lead.py
───────────────────
SQLAlchemy model for the `leads` table.
Represents an inbound lead from a Google Form submission.
"""
from sqlalchemy import Column, Integer, String, Text, DateTime, func
from sqlalchemy.orm import relationship
from app.core.database import Base


class Lead(Base):
    __tablename__ = "leads"

    id = Column(Integer, primary_key=True, index=True)

    # ── Form Submission Data ────────────────────────────────────
    google_form_id = Column(String(255), nullable=True, unique=True, index=True)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    email = Column(String(255), nullable=False, unique=True, index=True)
    company = Column(String(255), nullable=False)
    role = Column(String(100), nullable=True)
    team_size = Column(Integer, nullable=True)
    pain_point = Column(Text, nullable=True)
    budget = Column(String(100), nullable=True)
    timeline = Column(String(100), nullable=True)
    source = Column(String(100), default="google_form")

    # ── Pipeline Status ─────────────────────────────────────────
    # NEW → QUALIFIED → CONTACTED → BOOKED → MET → CLOSED_WON → CLOSED_LOST
    status = Column(String(50), default="NEW", index=True)

    # ── Agent State Reference ───────────────────────────────────
    # Stores the LangGraph thread_id for state persistence
    agent_thread_id = Column(String(255), nullable=True, unique=True)

    # ── Timestamps ──────────────────────────────────────────────
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # ── Relationships ───────────────────────────────────────────
    scores = relationship("LeadScore", back_populates="lead", cascade="all, delete-orphan")
    meetings = relationship("Meeting", back_populates="lead", cascade="all, delete-orphan")
    email_logs = relationship("EmailLog", back_populates="lead", cascade="all, delete-orphan")
    follow_up_tasks = relationship("FollowUpTask", back_populates="lead", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Lead id={self.id} email={self.email} status={self.status}>"

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"
