"""
app/agents/email_generator.py
──────────────────────────────
EmailGenerationAgent node.
Generates personalized outreach emails using Gemini and sends via Gmail.
"""
from app.agents.state import AgentState
from app.services import gemini_service, gmail_service
from app.repositories.lead_repository import LeadRepository
from app.repositories.email_repository import EmailRepository
from app.core.database import SessionLocal
from app.core.config import settings
from app.core.logging import logger


def email_generation_agent(state: AgentState) -> AgentState:
    """
    NODE: EmailGenerationAgent

    Responsibilities:
    1. Build booking URL for this lead
    2. Call Gemini to generate personalized email copy
    3. Send email via Gmail API
    4. Log email to email_logs table
    5. Update lead status to CONTACTED
    6. Return updated state with email details
    """
    lead_id = state["lead_id"]
    lead_data = state["lead_data"]
    lead_category = state.get("lead_category", "WARM")
    score = state.get("qualification_score", 50)

    logger.info(f"[EmailGenerationAgent] Generating email for lead_id={lead_id} ({lead_category})")

    # Skip email for COLD leads (optional business rule)
    # Uncomment to enable cold lead filtering:
    # if lead_category == "COLD":
    #     logger.info(f"[EmailGenerationAgent] Skipping COLD lead_id={lead_id}")
    #     return {**state, "email_sent": False, "current_step": "EMAIL_SKIPPED"}

    try:
        # Generate booking URL
        booking_url = f"{settings.APP_BASE_URL}/book/{lead_id}"

        score_data = {
            "score": score,
            "category": lead_category,
            "reasoning": state.get("qualification_reasoning", ""),
        }

        # Generate personalized email with Gemini
        email_result = gemini_service.generate_outreach_email(
            lead_data=lead_data,
            score_data=score_data,
            booking_url=booking_url,
        )

        subject = email_result["subject"]
        body = email_result["body"]
        lead_email = lead_data["email"]

        # Send via Gmail API
        gmail_message_id = gmail_service.send_email(
            to=lead_email,
            subject=subject,
            body=body,
        )

        # Log to database
        db = SessionLocal()
        try:
            email_repo = EmailRepository(db)
            email_repo.log_email(
                lead_id=lead_id,
                email_type="INITIAL",
                subject=subject,
                body=body,
                sent_to=lead_email,
                gmail_message_id=gmail_message_id,
                status="SENT",
            )
            lead_repo = LeadRepository(db)
            lead_repo.update_lead_status(lead_id, "CONTACTED")
            db.commit()
        finally:
            db.close()

        logger.info(f"[EmailGenerationAgent] Email sent to {lead_email}")

        return {
            **state,
            "email_subject": subject,
            "email_body": body,
            "email_sent": True,
            "email_type": "INITIAL",
            "booking_url": booking_url,
            "booking_status": "PENDING",
            "followup_count": 0,
            "current_step": "EMAIL_SENT",
        }

    except Exception as e:
        logger.error(f"[EmailGenerationAgent] Error for lead_id={lead_id}: {e}")
        return {
            **state,
            "email_sent": False,
            "current_step": "EMAIL_FAILED",
            "errors": [f"Email generation error: {str(e)}"],
        }


def follow_up_email_agent(state: AgentState) -> AgentState:
    """
    NODE: FollowUpEmailAgent (sub-node for WaitForBooking timeout)

    Sends a follow-up email when the lead hasn't booked within 48h.
    Can be called multiple times (sequence_number increments each time).
    """
    lead_id = state["lead_id"]
    lead_data = state["lead_data"]
    followup_count = state.get("followup_count", 0) + 1

    logger.info(f"[FollowUpEmailAgent] Sending follow-up #{followup_count} for lead_id={lead_id}")

    try:
        email_result = gemini_service.generate_follow_up_email(
            lead_data=lead_data,
            sequence_number=followup_count,
        )

        subject = email_result["subject"]
        body = email_result["body"]
        lead_email = lead_data["email"]

        gmail_message_id = gmail_service.send_email(
            to=lead_email,
            subject=subject,
            body=body,
        )

        db = SessionLocal()
        try:
            email_repo = EmailRepository(db)
            email_repo.log_email(
                lead_id=lead_id,
                email_type=f"FOLLOWUP_{followup_count}",
                subject=subject,
                body=body,
                sent_to=lead_email,
                gmail_message_id=gmail_message_id,
                status="SENT",
            )
            db.commit()
        finally:
            db.close()

        return {
            **state,
            "followup_count": followup_count,
            "booking_status": f"FOLLOWUP_{followup_count}",
            "current_step": f"FOLLOWUP_{followup_count}_SENT",
        }

    except Exception as e:
        logger.error(f"[FollowUpEmailAgent] Error: {e}")
        return {
            **state,
            "errors": [f"Follow-up email error: {str(e)}"],
        }
