"""
app/agents/meeting_scheduler.py
────────────────────────────────
MeetingSchedulerAgent node.
Creates Google Calendar events with Meet links and sends invites.
"""
from datetime import datetime
from zoneinfo import ZoneInfo
from typing import Optional

from app.agents.state import AgentState
from app.services import calendar_service, gmail_service, gemini_service
from app.repositories.lead_repository import LeadRepository
from app.repositories.meeting_repository import MeetingRepository
from app.repositories.email_repository import EmailRepository
from app.core.database import SessionLocal
from app.core.config import settings
from app.core.logging import logger
from app.utils.helpers import format_datetime_display


def meeting_scheduler_agent(state: AgentState, slot_datetime: Optional[datetime] = None) -> AgentState:
    """
    NODE: MeetingSchedulerAgent

    Triggered when a lead books a time slot via POST /book/{lead_id}/confirm.

    Responsibilities:
    1. Create Google Calendar event with Meet link for both parties
    2. Store meeting in database
    3. Send booking confirmation email to lead
    4. Schedule APScheduler reminders (24h + 1h)
    5. Update lead status to BOOKED
    """
    lead_id = state["lead_id"]
    lead_data = state["lead_data"]

    logger.info(f"[MeetingSchedulerAgent] Scheduling meeting for lead_id={lead_id}")

    # Use provided slot or fall back to state
    if slot_datetime is None:
        scheduled_at_str = state.get("scheduled_at")
        if scheduled_at_str:
            slot_datetime = datetime.fromisoformat(scheduled_at_str)
        else:
            logger.error("[MeetingSchedulerAgent] No slot_datetime provided")
            return {**state, "errors": ["No meeting slot provided"]}

    try:
        db = SessionLocal()
        try:
            meeting_repo = MeetingRepository(db)
            lead_repo = LeadRepository(db)
            email_repo = EmailRepository(db)

            # Get the sales rep
            sales_rep = meeting_repo.get_default_sales_rep()
            sales_rep_name = sales_rep.name if sales_rep else settings.SALES_REP_NAME
            sales_rep_email = sales_rep.email if sales_rep else settings.SALES_REP_EMAIL

            lead_name = f"{lead_data['first_name']} {lead_data['last_name']}"
            lead_email = lead_data["email"]

            # Create Google Calendar event with Meet link
            event_result = calendar_service.create_meeting_with_meet_link(
                lead_name=lead_name,
                lead_email=lead_email,
                sales_rep_name=sales_rep_name,
                sales_rep_email=sales_rep_email,
                start_time=slot_datetime,
                duration_minutes=30,
            )

            meet_link = event_result["meet_link"]
            event_id = event_result["event_id"]

            # Store meeting in database
            meeting = meeting_repo.create_meeting(
                lead_id=lead_id,
                sales_rep_id=sales_rep.id if sales_rep else None,
                google_event_id=event_id,
                meet_link=meet_link,
                title=f"Product Demo — {lead_name}",
                scheduled_at=slot_datetime,
                duration_minutes=30,
            )

            # Update lead status
            lead_repo.update_lead_status(lead_id, "BOOKED")

            # Send booking confirmation email to lead
            scheduled_display = format_datetime_display(slot_datetime, settings.SCHEDULER_TIMEZONE)
            confirmation_body = (
                f"Hi {lead_data['first_name']},\n\n"
                f"Your demo is confirmed!\n\n"
                f"Date & Time: {scheduled_display}\n"
                f"Duration: 30 minutes\n"
                f"Google Meet Link: {meet_link}\n\n"
                f"A calendar invite has been sent to {lead_email}.\n\n"
                f"Looking forward to speaking with you!\n\n"
                f"Best,\n{sales_rep_name}"
            )

            gmail_id = gmail_service.send_email(
                to=lead_email,
                subject=f"Demo Confirmed - {scheduled_display}",
                body=confirmation_body,
            )

            email_repo.log_email(
                lead_id=lead_id,
                email_type="BOOKING_CONFIRM",
                subject=f"Demo Confirmed - {scheduled_display}",
                body=confirmation_body,
                sent_to=lead_email,
                gmail_message_id=gmail_id,
            )

            # Schedule reminders via APScheduler
            _schedule_reminders(meeting_repo, meeting.id, lead_id, lead_data, slot_datetime, meet_link)

            db.commit()

            logger.info(f"[MeetingSchedulerAgent] Meeting created id={meeting.id} meet={meet_link}")

            return {
                **state,
                "meeting_id": meeting.id,
                "google_event_id": event_id,
                "meet_link": meet_link,
                "scheduled_at": slot_datetime.isoformat(),
                "booking_status": "BOOKED",
                "reminder_24h_sent": False,
                "reminder_1h_sent": False,
                "current_step": "MEETING_SCHEDULED",
            }

        finally:
            db.close()

    except Exception as e:
        logger.error(f"[MeetingSchedulerAgent] Error for lead_id={lead_id}: {e}")
        return {
            **state,
            "errors": [f"Meeting scheduler error: {str(e)}"],
            "current_step": "MEETING_SCHEDULE_FAILED",
        }


def _schedule_reminders(
    meeting_repo: MeetingRepository,
    meeting_id: int,
    lead_id: int,
    lead_data: dict,
    slot_datetime: datetime,
    meet_link: str,
) -> None:
    """Schedule 24h and 1h reminder jobs via APScheduler."""
    from datetime import timedelta
    from app.services.scheduler_service import schedule_reminder

    # Lazy import to avoid circular imports
    from app.agents.reminder import send_reminder_job

    meeting_details = {
        "meet_link": meet_link,
        "scheduled_at": format_datetime_display(slot_datetime, settings.SCHEDULER_TIMEZONE),
    }

    try:
        for reminder_type, remind_at in (
            ("24H", slot_datetime - timedelta(hours=24)),
            ("1H", slot_datetime - timedelta(hours=1)),
        ):
            reminder = meeting_repo.create_reminder(
                meeting_id=meeting_id,
                reminder_type=reminder_type,
                recipient_email=lead_data["email"],
                scheduled_for=remind_at,
            )

            schedule_reminder(
                job_id=f"reminder_{reminder_type.lower()}_meeting_{meeting_id}",
                func=send_reminder_job,
                run_at=remind_at,
                kwargs={
                    "meeting_id": meeting_id,
                    "lead_id": lead_id,
                    "lead_data": lead_data,
                    "meeting_details": meeting_details,
                    "reminder_type": reminder_type,
                    "reminder_id": reminder.id,
                },
            )

        logger.info(f"Scheduled 24h and 1h reminders for meeting_id={meeting_id}")

    except Exception as e:
        logger.warning(f"Could not schedule reminders for meeting_id={meeting_id}: {e}")
