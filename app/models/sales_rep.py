"""
app/models/sales_rep.py
────────────────────────
SQLAlchemy model for the `sales_reps` table.
Represents a human sales representative.
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, func
from sqlalchemy.orm import relationship
from app.core.database import Base


class SalesRep(Base):
    __tablename__ = "sales_reps"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    email = Column(String(255), nullable=False, unique=True, index=True)

    # Google Calendar ID (usually the rep's email or 'primary')
    calendar_id = Column(String(255), nullable=True, default="primary")

    # Timezone string e.g. "Asia/Kolkata", "America/New_York"
    timezone = Column(String(100), default="Asia/Kolkata")

    is_active = Column(Boolean, default=True)

    # ── Timestamps ──────────────────────────────────────────────
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # ── Relationships ───────────────────────────────────────────
    meetings = relationship("Meeting", back_populates="sales_rep")

    def __repr__(self) -> str:
        return f"<SalesRep id={self.id} name={self.name} email={self.email}>"
