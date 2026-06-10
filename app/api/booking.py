"""
app/api/booking.py
───────────────────
GET  /book/{lead_id}          — Booking page (Jinja2 HTML)
POST /book/{lead_id}/confirm  — Confirm a time slot (JSON API)
"""
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.config import settings
from app.schemas.booking import BookingConfirmRequest, BookingConfirmResponse, BookingSlotsResponse
from app.repositories.lead_repository import LeadRepository
from app.repositories.meeting_repository import MeetingRepository
from app.services import calendar_service
from app.core.logging import logger

router = APIRouter(tags=["Booking"])
templates = Jinja2Templates(directory="app/templates")


@router.get(
    "/book/{lead_id}",
    response_class=HTMLResponse,
    summary="Show booking page for a lead",
)
def get_booking_page(
    lead_id: int,
    request: Request,
    db: Session = Depends(get_db),
) -> HTMLResponse:
    """
    Render the booking page showing available time slots.
    Lead clicks this link from the initial outreach email.
    """
    lead_repo = LeadRepository(db)
    lead = lead_repo.get_lead_by_id(lead_id)

    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    # Fetch available calendar slots
    try:
        slots = calendar_service.get_available_slots(days_ahead=7)
    except Exception as e:
        logger.warning(f"Could not fetch calendar slots: {e}")
        slots = []

    return templates.TemplateResponse(
        "booking.html",
        {
            "request": request,
            "lead": lead,
            "slots": slots,
            "sales_rep_name": settings.SALES_REP_NAME,
        },
    )


@router.get(
    "/book/{lead_id}/slots",
    response_model=BookingSlotsResponse,
    summary="Get available booking slots for a lead",
)
def get_booking_slots(
    lead_id: int,
    db: Session = Depends(get_db),
) -> BookingSlotsResponse:
    """Return available Calendar slots as JSON for API clients."""
    lead_repo = LeadRepository(db)
    lead = lead_repo.get_lead_by_id(lead_id)

    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    try:
        slots = calendar_service.get_available_slots(days_ahead=7)
    except Exception as e:
        logger.warning(f"Could not fetch calendar slots: {e}")
        slots = []

    return BookingSlotsResponse(
        lead_id=lead.id,
        lead_name=lead.full_name,
        company=lead.company,
        slots=slots,
    )


@router.post(
    "/book/{lead_id}/confirm",
    response_model=BookingConfirmResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Confirm a booking slot",
)
def confirm_booking(
    lead_id: int,
    payload: BookingConfirmRequest,
    db: Session = Depends(get_db),
) -> BookingConfirmResponse:
    """
    Confirm a meeting slot for a lead.

    1. Validate the lead exists
    2. Call MeetingSchedulerAgent to create Calendar event + Meet link
    3. Return confirmation with Meet link
    """
    lead_repo = LeadRepository(db)
    lead = lead_repo.get_lead_by_id(lead_id)

    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    # Check lead hasn't already booked
    if lead.status == "BOOKED":
        # Find their existing meeting
        meeting_repo = MeetingRepository(db)
        meetings = meeting_repo.get_meetings_by_lead(lead_id)
        if meetings:
            m = meetings[0]
            return BookingConfirmResponse(
                success=True,
                message="You already have a meeting scheduled!",
                meet_link=m.meet_link or "",
                scheduled_at=m.scheduled_at,
                duration_minutes=m.duration_minutes,
                sales_rep_name=settings.SALES_REP_NAME,
            )

    # Build lead_data dict for agent
    lead_data = {
        "first_name": lead.first_name,
        "last_name": lead.last_name,
        "email": lead.email,
        "company": lead.company,
        "role": lead.role,
        "team_size": lead.team_size,
        "pain_point": lead.pain_point,
        "budget": lead.budget,
        "timeline": lead.timeline,
    }

    # Run the meeting scheduler agent
    try:
        from app.agents.meeting_scheduler import meeting_scheduler_agent

        # Build minimal state for the scheduler node
        state = {
            "lead_id": lead_id,
            "lead_data": lead_data,
            "scheduled_at": payload.slot_datetime.isoformat(),
            "qualification_score": 0,
            "lead_category": "WARM",
            "qualification_reasoning": "",
            "budget_score": 0,
            "authority_score": 0,
            "need_score": 0,
            "timeline_score": 0,
            "email_subject": "",
            "email_body": "",
            "email_sent": True,
            "email_type": "INITIAL",
            "booking_status": "PENDING",
            "booking_url": f"{settings.APP_BASE_URL}/book/{lead_id}",
            "followup_count": 0,
            "meeting_id": None,
            "google_event_id": None,
            "meet_link": None,
            "reminder_24h_sent": False,
            "reminder_1h_sent": False,
            "meeting_outcome": None,
            "meeting_notes": None,
            "post_meeting_email_sent": False,
            "follow_up_sequence_complete": False,
            "follow_up_tasks_created": 0,
            "errors": [],
            "current_step": "BOOKING_CONFIRMED",
        }

        result_state = meeting_scheduler_agent(state, slot_datetime=payload.slot_datetime)
        db.commit()

        if result_state.get("errors"):
            raise HTTPException(
                status_code=500,
                detail=f"Meeting creation failed: {result_state['errors']}"
            )

        return BookingConfirmResponse(
            success=True,
            message="Meeting confirmed! Check your email for the Google Meet link.",
            meet_link=result_state.get("meet_link", ""),
            scheduled_at=payload.slot_datetime,
            duration_minutes=30,
            sales_rep_name=settings.SALES_REP_NAME,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Booking confirmation error for lead_id={lead_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))
