"""
app/schemas/meeting.py
───────────────────────
Pydantic schemas for meeting-related response models.
"""
from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class MeetingResponse(BaseModel):
    id: int
    lead_id: int
    lead_name: str
    lead_email: str
    lead_company: str
    sales_rep_name: Optional[str]
    google_event_id: Optional[str]
    meet_link: Optional[str]
    title: Optional[str]
    scheduled_at: Optional[datetime]
    duration_minutes: int
    status: str
    outcome: Optional[str]
    notes: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class MeetingListResponse(BaseModel):
    total: int
    meetings: list[MeetingResponse]
