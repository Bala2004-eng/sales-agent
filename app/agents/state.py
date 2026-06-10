"""
app/agents/state.py
────────────────────
Defines the shared state that flows through the LangGraph pipeline.
Every agent node reads from and writes to this state.
"""
from typing import TypedDict, Optional, Annotated
from operator import add


class AgentState(TypedDict):
    """
    Shared state for the entire LangGraph sales pipeline.

    This state is passed between each agent node and persisted
    in the database for fault tolerance and resumption.
    """

    # ── Lead Identity ────────────────────────────────────────────
    lead_id: int
    lead_data: dict           # Full lead dict from DB

    # ── Qualification Results ────────────────────────────────────
    qualification_score: int          # 0-100
    lead_category: str                # HOT | WARM | COLD
    qualification_reasoning: str
    budget_score: int
    authority_score: int
    need_score: int
    timeline_score: int

    # ── Email State ──────────────────────────────────────────────
    email_subject: str
    email_body: str
    email_sent: bool
    email_type: str                   # INITIAL | FOLLOWUP_1 | FOLLOWUP_2

    # ── Booking State ────────────────────────────────────────────
    booking_status: str               # PENDING | BOOKED | FOLLOWUP_1 | FOLLOWUP_2 | COLD_NURTURE
    booking_url: str
    followup_count: int               # Number of follow-up emails sent

    # ── Meeting State ────────────────────────────────────────────
    meeting_id: Optional[int]
    google_event_id: Optional[str]
    meet_link: Optional[str]
    scheduled_at: Optional[str]       # ISO format datetime

    # ── Reminder State ───────────────────────────────────────────
    reminder_24h_sent: bool
    reminder_1h_sent: bool

    # ── Post-Meeting State ───────────────────────────────────────
    meeting_outcome: Optional[str]    # WON | LOST | FOLLOW_UP | NO_SHOW
    meeting_notes: Optional[str]
    post_meeting_email_sent: bool

    # ── Follow-Up State ──────────────────────────────────────────
    follow_up_sequence_complete: bool
    follow_up_tasks_created: int

    # ── Error Tracking ───────────────────────────────────────────
    errors: Annotated[list[str], add]   # Accumulates errors across nodes
    current_step: str                    # Current pipeline step (for logging)
