"""
app/models/lead_score.py
─────────────────────────
SQLAlchemy model for the `lead_scores` table.
Stores AI qualification scores using the BANT framework.
"""
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Float, func
from sqlalchemy.orm import relationship
from app.core.database import Base


class LeadScore(Base):
    __tablename__ = "lead_scores"

    id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True)

    # ── Overall Score ───────────────────────────────────────────
    score = Column(Integer, nullable=False)            # 0-100
    category = Column(String(20), nullable=False)      # HOT | WARM | COLD

    # ── BANT Component Scores ───────────────────────────────────
    budget_score = Column(Integer, default=0)          # 0-25
    authority_score = Column(Integer, default=0)       # 0-25
    need_score = Column(Integer, default=0)            # 0-25
    timeline_score = Column(Integer, default=0)        # 0-25

    # ── AI Reasoning ────────────────────────────────────────────
    reasoning = Column(Text, nullable=True)            # Full AI explanation

    # ── Timestamps ──────────────────────────────────────────────
    scored_at = Column(DateTime(timezone=True), server_default=func.now())

    # ── Relationships ───────────────────────────────────────────
    lead = relationship("Lead", back_populates="scores")

    def __repr__(self) -> str:
        return f"<LeadScore lead_id={self.lead_id} score={self.score} category={self.category}>"
