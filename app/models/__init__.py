"""
app/models/__init__.py
───────────────────────
Exports all SQLAlchemy models so Alembic can discover them.
IMPORTANT: All models must be imported here for Alembic autogenerate to work.
"""
from app.models.lead import Lead
from app.models.lead_score import LeadScore
from app.models.sales_rep import SalesRep
from app.models.meeting import Meeting
from app.models.email_log import EmailLog
from app.models.meeting_reminder import MeetingReminder
from app.models.follow_up_task import FollowUpTask

__all__ = [
    "Lead",
    "LeadScore",
    "SalesRep",
    "Meeting",
    "EmailLog",
    "MeetingReminder",
    "FollowUpTask",
]
