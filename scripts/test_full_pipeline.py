"""
End-to-end validation for the Sales Agent pipeline.

Default mode mocks external APIs so it is safe to run locally.
Use --live to call Gemini, Gmail, and Google Calendar for real.
"""
from __future__ import annotations

import argparse
from contextlib import ExitStack
from datetime import datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

from app.agents.email_generator import email_generation_agent
from app.agents.follow_up import follow_up_agent
from app.agents.meeting_scheduler import meeting_scheduler_agent
from app.agents.qualification import lead_qualification_agent
from app.core.config import settings
from app.core.database import SessionLocal
from app.models.follow_up_task import FollowUpTask
from app.models.meeting import Meeting
from app.models.meeting_reminder import MeetingReminder
from app.repositories.lead_repository import LeadRepository
from app.repositories.meeting_repository import MeetingRepository
from app.schemas.lead import GoogleFormWebhook


RESULTS: list[tuple[str, bool, str]] = []


def record(stage: str, passed: bool, detail: str = "") -> None:
    RESULTS.append((stage, passed, detail))


def initial_state(lead_id: int, lead_data: dict) -> dict:
    return {
        "lead_id": lead_id,
        "lead_data": lead_data,
        "qualification_score": 0,
        "lead_category": "",
        "qualification_reasoning": "",
        "budget_score": 0,
        "authority_score": 0,
        "need_score": 0,
        "timeline_score": 0,
        "email_subject": "",
        "email_body": "",
        "email_sent": False,
        "email_type": "",
        "booking_status": "PENDING",
        "booking_url": f"{settings.APP_BASE_URL}/book/{lead_id}",
        "followup_count": 0,
        "meeting_id": None,
        "google_event_id": None,
        "meet_link": None,
        "scheduled_at": None,
        "reminder_24h_sent": False,
        "reminder_1h_sent": False,
        "meeting_outcome": None,
        "meeting_notes": None,
        "post_meeting_email_sent": False,
        "follow_up_sequence_complete": False,
        "follow_up_tasks_created": 0,
        "errors": [],
        "current_step": "START",
    }


def run_pipeline(live: bool) -> int:
    db = SessionLocal()
    try:
        lead_repo = LeadRepository(db)
        email = f"sarah.connor+pipeline-{int(datetime.utcnow().timestamp())}@example.com"
        payload = GoogleFormWebhook(
            first_name="Sarah",
            last_name="Connor",
            email=email,
            company="Tech Solutions Inc.",
            role="CTO",
            team_size=150,
            pain_point="We have too many leads and our sales team can't follow up fast enough.",
            budget="$5,000/month",
            timeline="ASAP",
            source="full_pipeline_test",
        )
        lead = lead_repo.create_lead(payload)
        db.commit()
        record("Create test lead", True, f"lead_id={lead.id}")

        lead_data = {
            "first_name": payload.first_name,
            "last_name": payload.last_name,
            "email": payload.email,
            "company": payload.company,
            "role": payload.role,
            "team_size": payload.team_size,
            "pain_point": payload.pain_point,
            "budget": payload.budget,
            "timeline": payload.timeline,
            "source": payload.source,
        }
        state = initial_state(lead.id, lead_data)

        patches = []
        if not live:
            patches.extend([
                patch(
                    "app.agents.qualification.gemini_service.qualify_lead",
                    return_value={
                        "score": 95,
                        "category": "HOT",
                        "budget_score": 25,
                        "authority_score": 25,
                        "need_score": 25,
                        "timeline_score": 20,
                        "reasoning": "CTO with budget, urgent timeline, and clear lead follow-up pain.",
                    },
                ),
                patch(
                    "app.agents.email_generator.gemini_service.generate_outreach_email",
                    return_value={
                        "subject": "Faster follow-up for Tech Solutions",
                        "body": f"Hi Sarah,\n\nBook here: {settings.APP_BASE_URL}/book/{lead.id}",
                    },
                ),
                patch("app.agents.email_generator.gmail_service.send_email", return_value="mock-gmail-initial"),
                patch(
                    "app.agents.meeting_scheduler.calendar_service.create_meeting_with_meet_link",
                    return_value={
                        "event_id": f"mock-calendar-event-{lead.id}",
                        "meet_link": "https://meet.google.com/mock-test-link",
                        "html_link": "https://calendar.google.com/mock",
                    },
                ),
                patch("app.agents.meeting_scheduler.gmail_service.send_email", return_value="mock-gmail-booking"),
                patch("app.services.scheduler_service.schedule_reminder", return_value=None),
            ])

        with ExitStack() as stack:
            for item in patches:
                stack.enter_context(item)

            state = lead_qualification_agent(state)
            record("Run qualification", state["lead_category"] in {"HOT", "WARM", "COLD"}, state["lead_category"])
            record("Verify score", state["qualification_score"] > 0, str(state["qualification_score"]))

            state = email_generation_agent(state)
            record("Generate email", bool(state.get("email_subject") and state.get("email_body")), state.get("email_subject", ""))
            record("Verify booking URL", f"/book/{lead.id}" in state.get("booking_url", ""), state.get("booking_url", ""))

            slot = datetime.now(ZoneInfo(settings.SCHEDULER_TIMEZONE)) + timedelta(days=3)
            state = meeting_scheduler_agent(state, slot_datetime=slot)
            record("Create test meeting", bool(state.get("meeting_id")), str(state.get("meeting_id")))
            record("Verify Meet URL exists", bool(state.get("meet_link")), state.get("meet_link", ""))

        reminder_count = (
            db.query(MeetingReminder)
            .join(Meeting, MeetingReminder.meeting_id == Meeting.id)
            .filter(Meeting.lead_id == lead.id)
            .count()
        )
        record("Verify reminder created", reminder_count >= 2, f"reminders={reminder_count}")

        follow_state = {
            **state,
            "meeting_outcome": "FOLLOW_UP",
            "meeting_notes": "Pipeline validation follow-up",
        }
        follow_state = follow_up_agent(follow_state)
        task_count = db.query(FollowUpTask).filter(FollowUpTask.lead_id == lead.id).count()
        record("Verify follow-up task created", task_count > 0, f"tasks={task_count}")
        return 0 if all(passed for _, passed, _ in RESULTS) else 1
    except Exception as exc:
        record("Pipeline execution", False, str(exc))
        return 1
    finally:
        db.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="Call real Gemini, Gmail, and Calendar APIs")
    args = parser.parse_args()

    exit_code = run_pipeline(live=args.live)
    print("\nFULL PIPELINE REPORT")
    print("====================")
    for stage, passed, detail in RESULTS:
        print(f"{'PASS' if passed else 'FAIL'} - {stage}: {detail}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
