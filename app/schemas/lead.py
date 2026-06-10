"""
app/schemas/lead.py
────────────────────
Pydantic schemas for lead-related request and response models.
"""
from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Optional
from datetime import datetime
from enum import Enum


class LeadStatus(str, Enum):
    NEW = "NEW"
    QUALIFIED = "QUALIFIED"
    CONTACTED = "CONTACTED"
    BOOKED = "BOOKED"
    MET = "MET"
    CLOSED_WON = "CLOSED_WON"
    CLOSED_LOST = "CLOSED_LOST"


class LeadCategory(str, Enum):
    HOT = "HOT"
    WARM = "WARM"
    COLD = "COLD"


# ── Request Schemas ─────────────────────────────────────────────

class GoogleFormWebhook(BaseModel):
    """
    Payload received from Google Form via webhook (Zapier / Apps Script).
    Maps Google Form field names to our internal schema.
    """
    google_form_id: Optional[str] = None
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    company: str = Field(..., min_length=1, max_length=255)
    role: Optional[str] = Field(None, max_length=100)
    team_size: Optional[int] = Field(None, ge=1, le=100000)
    pain_point: Optional[str] = None
    budget: Optional[str] = None
    timeline: Optional[str] = None
    source: str = "google_form"

    @field_validator("first_name", "last_name", "company")
    @classmethod
    def strip_whitespace(cls, v: str) -> str:
        return v.strip()


# ── Response Schemas ─────────────────────────────────────────────

class LeadScoreResponse(BaseModel):
    score: int
    category: str
    budget_score: int
    authority_score: int
    need_score: int
    timeline_score: int
    reasoning: Optional[str]
    scored_at: datetime

    model_config = {"from_attributes": True}


class LeadResponse(BaseModel):
    id: int
    first_name: str
    last_name: str
    email: str
    company: str
    role: Optional[str]
    team_size: Optional[int]
    pain_point: Optional[str]
    budget: Optional[str]
    timeline: Optional[str]
    status: str
    source: str
    created_at: datetime
    scores: list[LeadScoreResponse] = []

    model_config = {"from_attributes": True}


class LeadListResponse(BaseModel):
    total: int
    leads: list[LeadResponse]


class WebhookResponse(BaseModel):
    success: bool
    message: str
    lead_id: int
