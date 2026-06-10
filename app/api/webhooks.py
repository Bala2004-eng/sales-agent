"""
app/api/webhooks.py
────────────────────
POST /webhook/google-form

Receives lead data from Google Form via Zapier / Google Apps Script webhook.
Triggers the LangGraph intake pipeline in a background thread.
"""
import threading
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.lead import GoogleFormWebhook, WebhookResponse
from app.repositories.lead_repository import LeadRepository
from app.core.logging import logger

router = APIRouter(prefix="/webhook", tags=["Webhooks"])


def _run_pipeline_in_background(lead_id: int, lead_data: dict) -> None:
    """Run LangGraph intake pipeline in a background thread."""
    try:
        from app.agents.graph import run_intake_pipeline
        run_intake_pipeline(lead_id=lead_id, lead_data=lead_data)
    except Exception as e:
        logger.error(f"Background pipeline error for lead_id={lead_id}: {e}")


@router.post(
    "/google-form",
    response_model=WebhookResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Receive lead from Google Form",
    description=(
        "Webhook endpoint called by Google Apps Script when a new Google Form "
        "is submitted. Creates a lead in the database and triggers the AI "
        "qualification pipeline asynchronously."
    ),
)
def receive_google_form_lead(
    payload: GoogleFormWebhook,
    db: Session = Depends(get_db),
) -> WebhookResponse:
    """
    Process a new lead from Google Form.

    1. Check for duplicate email
    2. Create lead in database
    3. Trigger LangGraph pipeline in background thread
    4. Return 202 Accepted immediately (pipeline runs async)
    """
    repo = LeadRepository(db)

    # ── Duplicate Check ─────────────────────────────────────────
    existing_lead = repo.get_lead_by_email(payload.email)
    if existing_lead:
        logger.info(f"Duplicate lead attempt for email={payload.email}")
        return WebhookResponse(
            success=False,
            message=f"Lead with email {payload.email} already exists (id={existing_lead.id})",
            lead_id=existing_lead.id,
        )

    # ── Create Lead ──────────────────────────────────────────────
    lead = repo.create_lead(payload)
    db.commit()

    logger.info(f"New lead created id={lead.id} email={lead.email}")

    # ── Build lead_data dict for agent pipeline ──────────────────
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
        "source": lead.source,
    }

    # ── Trigger Pipeline (Non-blocking) ─────────────────────────
    # Use a background thread so the webhook returns immediately (< 1 second)
    # The pipeline runs asynchronously and may take 5-15 seconds
    thread = threading.Thread(
        target=_run_pipeline_in_background,
        args=(lead.id, lead_data),
        daemon=True,
        name=f"pipeline-lead-{lead.id}",
    )
    thread.start()

    return WebhookResponse(
        success=True,
        message=f"Lead received and pipeline triggered for {lead.first_name} {lead.last_name}",
        lead_id=lead.id,
    )
