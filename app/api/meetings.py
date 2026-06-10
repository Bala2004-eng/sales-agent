"""
app/api/meetings.py
────────────────────
GET  /meetings          — List all meetings (Jinja2 admin view)
POST /meeting-outcome   — Log meeting outcome (triggers PostMeetingAgent)
"""
import threading

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.booking import MeetingOutcomeRequest, MeetingOutcomeResponse
from app.repositories.meeting_repository import MeetingRepository
from app.repositories.lead_repository import LeadRepository
from app.core.logging import logger

router = APIRouter(tags=["Meetings"])
templates = Jinja2Templates(directory="app/templates")


@router.get(
    "/meetings",
    response_class=HTMLResponse,
    summary="Admin: List all meetings",
)
def list_meetings(
    request: Request,
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
) -> HTMLResponse:
    """
    Render the meetings admin dashboard.
    Sales rep uses this to log meeting outcomes.
    """
    meeting_repo = MeetingRepository(db)
    meetings, total = meeting_repo.get_all_meetings(skip=skip, limit=limit)

    return templates.TemplateResponse(
        "meetings.html",
        {
            "request": request,
            "meetings": meetings,
            "total": total,
        },
    )


@router.post(
    "/meeting-outcome",
    response_model=MeetingOutcomeResponse,
    status_code=status.HTTP_200_OK,
    summary="Log meeting outcome and trigger follow-up",
)
def log_meeting_outcome(
    payload: MeetingOutcomeRequest,
    db: Session = Depends(get_db),
) -> MeetingOutcomeResponse:
    """
    Called by sales rep after a meeting to log the outcome.

    1. Update meeting record with outcome and notes
    2. Get lead data for the meeting
    3. Trigger PostMeetingAgent + FollowUpAgent pipeline
    4. Return success with follow-up info
    """
    meeting_repo = MeetingRepository(db)
    lead_repo = LeadRepository(db)

    # Get the meeting
    meeting = meeting_repo.get_meeting_by_id(payload.meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    # Update outcome in DB
    meeting_repo.update_meeting_outcome(
        meeting_id=payload.meeting_id,
        outcome=payload.outcome.value,
        notes=payload.notes,
    )
    db.commit()

    # Get lead data
    lead = lead_repo.get_lead_by_id(meeting.lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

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

    # Run post-meeting pipeline in background
    def run_pipeline():
        try:
            from app.agents.graph import run_post_meeting_pipeline
            run_post_meeting_pipeline(
                lead_id=lead.id,
                lead_data=lead_data,
                meeting_outcome=payload.outcome.value,
                meeting_notes=payload.notes or "",
                meeting_id=payload.meeting_id,
            )
        except Exception as e:
            logger.error(f"Post-meeting pipeline error: {e}")

    thread = threading.Thread(target=run_pipeline, daemon=True)
    thread.start()

    logger.info(f"Meeting outcome logged: meeting_id={payload.meeting_id} outcome={payload.outcome}")

    return MeetingOutcomeResponse(
        success=True,
        message=f"Outcome '{payload.outcome.value}' logged. Follow-up sequence triggered.",
        follow_up_scheduled=True,
    )
