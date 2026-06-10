"""
app/schemas/booking.py
───────────────────────
Pydantic schemas for meeting booking request and response models.
"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from enum import Enum


class BookingSlot(BaseModel):
    """A single available time slot shown on the booking page."""
    start: datetime
    end: datetime
    display: str  # Human-readable: "Tuesday, June 16 at 2:00 PM IST"


class BookingSlotsResponse(BaseModel):
    """Response for GET /book/{lead_id} — available calendar slots."""
    lead_id: int
    lead_name: str
    company: str
    slots: list[BookingSlot]


class BookingConfirmRequest(BaseModel):
    """Request body for POST /book/{lead_id}/confirm."""
    slot_datetime: datetime = Field(..., description="ISO 8601 datetime of the chosen slot")
    timezone: str = Field(default="Asia/Kolkata", description="Lead's timezone")


class BookingConfirmResponse(BaseModel):
    """Response after a meeting is successfully booked."""
    success: bool
    message: str
    meet_link: str
    scheduled_at: datetime
    duration_minutes: int
    sales_rep_name: str


# ── Meeting Outcome ─────────────────────────────────────────────

class MeetingOutcome(str, Enum):
    WON = "WON"
    LOST = "LOST"
    FOLLOW_UP = "FOLLOW_UP"
    NO_SHOW = "NO_SHOW"


class MeetingOutcomeRequest(BaseModel):
    """Request body for POST /meeting-outcome."""
    meeting_id: int
    outcome: MeetingOutcome
    notes: Optional[str] = None


class MeetingOutcomeResponse(BaseModel):
    success: bool
    message: str
    follow_up_scheduled: bool
