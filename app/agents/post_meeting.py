"""
app/agents/post_meeting.py
───────────────────────────
PostMeetingAgent node.
Triggered after a sales rep logs a meeting outcome.
Generates and sends outcome-appropriate follow-up email.
"""
from app.agents.state import AgentState
from app.services import gemini_service, gmail_service
from app.repositories.lead_repository import LeadRepository
from app.repositories.email_repository import EmailRepository
from app.core.database import SessionLocal
from app.core.logging import logger


# Map outcomes to lead status updates
OUTCOME_STATUS_MAP = {
    "WON": "CLOSED_WON",
    "LOST": "CLOSED_LOST",
    "FOLLOW_UP": "MET",
    "NO_SHOW": "CONTACTED",
}


def post_meeting_agent(state: AgentState) -> AgentState:
    """
    NODE: PostMeetingAgent

    Triggered when: POST /meeting-outcome is called by sales rep.

    Responsibilities:
    1. Generate outcome-specific follow-up email using Gemini
    2. Send email to lead
    3. Update lead status based on outcome
    4. Return updated state for FollowUpAgent to use

    Outcomes handled:
    - WON: Celebratory email with onboarding next steps
    - LOST: Gracious goodbye, door-open message
    - FOLLOW_UP: Helpful summary email addressing questions raised
    - NO_SHOW: Brief, understanding reschedule offer
    """
    lead_id = state["lead_id"]
    lead_data = state["lead_data"]
    outcome = state.get("meeting_outcome", "FOLLOW_UP")
    notes = state.get("meeting_notes")

    logger.info(f"[PostMeetingAgent] Processing outcome={outcome} for lead_id={lead_id}")

    try:
        # Generate outcome-specific email
        email_result = gemini_service.generate_post_meeting_email(
            lead_data=lead_data,
            outcome=outcome,
            notes=notes,
        )

        subject = email_result["subject"]
        body = email_result["body"]
        lead_email = lead_data["email"]

        # Send email
        gmail_id = gmail_service.send_email(
            to=lead_email,
            subject=subject,
            body=body,
        )

        # Update DB
        db = SessionLocal()
        try:
            email_repo = EmailRepository(db)
            lead_repo = LeadRepository(db)

            email_repo.log_email(
                lead_id=lead_id,
                email_type="POST_MEETING",
                subject=subject,
                body=body,
                sent_to=lead_email,
                gmail_message_id=gmail_id,
            )

            new_status = OUTCOME_STATUS_MAP.get(outcome, "MET")
            lead_repo.update_lead_status(lead_id, new_status)
            db.commit()
        finally:
            db.close()

        logger.info(f"[PostMeetingAgent] Post-meeting email sent for outcome={outcome}")

        return {
            **state,
            "post_meeting_email_sent": True,
            "current_step": f"POST_MEETING_{outcome}",
        }

    except Exception as e:
        logger.error(f"[PostMeetingAgent] Error for lead_id={lead_id}: {e}")
        return {
            **state,
            "post_meeting_email_sent": False,
            "errors": [f"Post-meeting agent error: {str(e)}"],
        }
