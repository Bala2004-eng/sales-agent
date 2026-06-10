"""
app/utils/helpers.py
─────────────────────
Shared utility functions used across the application.
"""
import re
from datetime import datetime
from zoneinfo import ZoneInfo
from typing import Optional


def format_datetime_display(dt: datetime, timezone: str = "Asia/Kolkata") -> str:
    """
    Format a datetime for human-readable display in emails and UI.
    
    Example: "Tuesday, June 16 at 2:00 PM IST"
    """
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZoneInfo("UTC"))
    local_dt = dt.astimezone(ZoneInfo(timezone))
    return (
        f"{local_dt.strftime('%A, %B')} {local_dt.day} "
        f"at {local_dt.strftime('%I:%M %p').lstrip('0')} {local_dt.strftime('%Z')}"
    )


def sanitize_lead_input(text: Optional[str]) -> Optional[str]:
    """
    Clean user-provided text input — remove excessive whitespace and control chars.
    """
    if not text:
        return text
    # Remove non-printable characters
    text = re.sub(r"[^\x20-\x7E\n\r\t]", "", text)
    # Collapse multiple whitespace
    text = re.sub(r"[ \t]+", " ", text)
    # Trim
    return text.strip() or None


def build_booking_url(base_url: str, lead_id: int) -> str:
    """Build the booking page URL to embed in outreach emails."""
    return f"{base_url.rstrip('/')}/book/{lead_id}"


def lead_dict_from_orm(lead) -> dict:
    """
    Convert a Lead ORM object to a plain dict for passing into agent functions.
    Avoids passing SQLAlchemy objects across thread boundaries.
    """
    return {
        "first_name": lead.first_name,
        "last_name": lead.last_name,
        "email": lead.email,
        "company": lead.company,
        "role": lead.role,
        "team_size": lead.team_size,
        "pain_point": lead.pain_point,
        "budget": lead.budget,
        "timeline": lead.timeline,
        "source": lead.source,
        "status": lead.status,
    }


def truncate(text: str, max_length: int = 200) -> str:
    """Truncate a string and add ellipsis if over max_length."""
    if len(text) <= max_length:
        return text
    return text[:max_length - 3] + "..."
