"""
app/agents/reminder.py
───────────────────────
ReminderAgent — executed by APScheduler at 24h and 1h before meetings.
Also provides the send_reminder_job function called by the scheduler.
"""
from app.agents.state import AgentState
from app.services import gemini_service, gmail_service
from app.repositories.meeting_repository import MeetingRepository
from app.repositories.email_repository import EmailRepository
from app.core.database import SessionLocal
from app.core.config import settings
from app.core.logging import logger


def send_reminder_job(
    meeting_id: int,
    lead_id: int,
    lead_data: dict,
    meeting_details: dict,
    reminder_type: str,
    reminder_id: int | None = None,
) -> None:
    """
    APScheduler job function — sends reminder email to lead and sales rep.

    This is called directly by APScheduler (not part of LangGraph graph),
    so it creates its own DB session.

    Args:
        meeting_id: DB meeting ID
        lead_id: DB lead ID
        lead_data: Lead info dict
        meeting_details: {meet_link, scheduled_at}
        reminder_type: "24H" or "1H"
    """
    logger.info(f"[ReminderAgent] Sending {reminder_type} reminder for meeting_id={meeting_id}")

    db = SessionLocal()
    try:
        meeting_repo = MeetingRepository(db)
        email_repo = EmailRepository(db)

        # Check if meeting is still scheduled (lead might have cancelled)
        meeting = meeting_repo.get_meeting_by_id(meeting_id)
        if not meeting or meeting.status != "SCHEDULED":
            logger.info(f"[ReminderAgent] Skipping reminder — meeting {meeting_id} not active")
            return

        # Generate reminder email with Gemini
        email_content = gemini_service.generate_reminder_email(
            lead_data=lead_data,
            meeting_details=meeting_details,
            reminder_type=reminder_type,
        )

        subject = email_content["subject"]
        body = email_content["body"]

        lead_email = lead_data["email"]
        lead_name = f"{lead_data['first_name']} {lead_data['last_name']}"

        # Send reminder to lead
        gmail_id = gmail_service.send_email(
            to=lead_email,
            subject=subject,
            body=body,
        )

        email_repo.log_email(
            lead_id=lead_id,
            email_type=f"REMINDER_{reminder_type}",
            subject=subject,
            body=body,
            sent_to=lead_email,
            gmail_message_id=gmail_id,
        )

        # Also send reminder to sales rep
        sales_rep_body = (
            f"Reminder: You have a demo with {lead_name} from {lead_data.get('company')} "
            f"{'tomorrow' if reminder_type == '24H' else 'in 1 hour'}.\n\n"
            f"Google Meet: {meeting_details.get('meet_link')}\n\n"
            f"Time: {meeting_details.get('scheduled_at')}"
        )

        gmail_service.send_email(
            to=settings.SALES_REP_EMAIL,
            subject=f"[Reminder] Demo with {lead_name} — {reminder_type}",
            body=sales_rep_body,
        )

        # Record reminder as sent
        if reminder_id is not None:
            meeting_repo.mark_reminder_sent(reminder_id=reminder_id)

        db.commit()
        logger.info(f"[ReminderAgent] {reminder_type} reminder sent for meeting_id={meeting_id}")

    except Exception as e:
        db.rollback()
        logger.error(f"[ReminderAgent] Error sending reminder: {e}")
    finally:
        db.close()


def reminder_agent(state: AgentState) -> AgentState:
    """
    NODE: ReminderAgent (passive state update node in LangGraph graph)

    The actual reminder sending is done by APScheduler jobs (send_reminder_job).
    This node just records that reminders have been scheduled.
    """
    logger.info(f"[ReminderAgent] Reminders scheduled for meeting_id={state.get('meeting_id')}")
    return {
        **state,
        "current_step": "REMINDERS_SCHEDULED",
    }
