"""
app/services/calendar_service.py
──────────────────────────────────
Google Calendar API integration.
Creates events with Google Meet links and checks availability.
"""
import os
import json
from datetime import datetime, timedelta
from typing import Optional
from zoneinfo import ZoneInfo

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from app.core.config import settings
from app.core.logging import logger
from app.utils.helpers import format_datetime_display
from app.services.google_credentials import ensure_google_credential_files
from app.services.retry import integration_retry


# Scopes needed for Calendar + Meet creation
CALENDAR_SCOPES = [
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/calendar.readonly",
]


def _get_calendar_credentials() -> Credentials:
    """
    Load or refresh Google OAuth credentials for Calendar.
    Shares the same token file as Gmail if both scopes are included.
    """
    ensure_google_credential_files()
    creds = None

    # For production, use a combined token with both Gmail + Calendar scopes
    # The token file is shared between Gmail and Calendar services
    all_scopes = [
        "https://www.googleapis.com/auth/gmail.send",
        "https://www.googleapis.com/auth/gmail.readonly",
        "https://www.googleapis.com/auth/calendar.events",
        "https://www.googleapis.com/auth/calendar.readonly",
    ]

    if os.path.exists(settings.GOOGLE_TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(settings.GOOGLE_TOKEN_FILE, all_scopes)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            logger.info("Calendar credentials refreshed")
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                settings.GOOGLE_CREDENTIALS_FILE,
                all_scopes,
            )
            # Use a fixed port (8085) and explicit localhost host so that
            # WSGIRequestHandler.last_request_uri is never None on Windows.
            # port=0 (random) can cause a race where the redirect URI is
            # captured before the WSGI handler finishes, leaving it as None.
            creds = flow.run_local_server(
                host="localhost",
                port=8085,
                open_browser=True,
            )
            logger.info("New Calendar OAuth credentials obtained")

        os.makedirs(os.path.dirname(settings.GOOGLE_TOKEN_FILE), exist_ok=True)
        with open(settings.GOOGLE_TOKEN_FILE, "w") as token:
            token.write(creds.to_json())

    return creds


def _build_calendar_service():
    """Build and return the Calendar API service client."""
    creds = _get_calendar_credentials()
    return build("calendar", "v3", credentials=creds)


def inspect_calendar_configuration() -> dict:
    """Return a local Calendar setup checklist without starting OAuth flow."""
    ensure_google_credential_files()
    all_scopes = [
        "https://www.googleapis.com/auth/gmail.send",
        "https://www.googleapis.com/auth/gmail.readonly",
        "https://www.googleapis.com/auth/calendar.events",
        "https://www.googleapis.com/auth/calendar.readonly",
    ]
    token_scopes: list[str] = []
    token_exists = os.path.exists(settings.GOOGLE_TOKEN_FILE)

    if token_exists:
        try:
            with open(settings.GOOGLE_TOKEN_FILE, "r", encoding="utf-8") as token_file:
                token_data = json.load(token_file)
            token_scopes = token_data.get("scopes", []) or []
        except Exception as exc:
            return {
                "credentials_file": os.path.exists(settings.GOOGLE_CREDENTIALS_FILE),
                "token_file": True,
                "calendar_id": settings.GOOGLE_CALENDAR_ID,
                "required_scopes": all_scopes,
                "token_scopes": [],
                "configured": False,
                "error": f"Could not read token file: {exc}",
            }

    missing_scopes = [scope for scope in CALENDAR_SCOPES if scope not in token_scopes]
    configured = (
        os.path.exists(settings.GOOGLE_CREDENTIALS_FILE)
        and token_exists
        and not missing_scopes
        and bool(settings.GOOGLE_CALENDAR_ID)
    )

    return {
        "credentials_file": os.path.exists(settings.GOOGLE_CREDENTIALS_FILE),
        "token_file": token_exists,
        "calendar_id": settings.GOOGLE_CALENDAR_ID,
        "required_scopes": CALENDAR_SCOPES,
        "token_scopes": token_scopes,
        "missing_scopes": missing_scopes,
        "configured": configured,
    }


def delete_calendar_event(event_id: str) -> None:
    """Delete a Calendar event by ID."""
    service = _build_calendar_service()
    service.events().delete(
        calendarId=settings.GOOGLE_CALENDAR_ID,
        eventId=event_id,
        sendUpdates="none",
    ).execute()


def verify_calendar_access() -> dict:
    """Verify Calendar read and write access with a temporary event."""
    diagnostics = inspect_calendar_configuration()
    result = {
        "success": False,
        "read": {"success": False},
        "write": {"success": False},
        "diagnostics": diagnostics,
    }

    try:
        service = _build_calendar_service()
        calendar = service.calendars().get(calendarId=settings.GOOGLE_CALENDAR_ID).execute()
        result["read"] = {
            "success": True,
            "summary": calendar.get("summary"),
            "time_zone": calendar.get("timeZone"),
        }

        start_time = datetime.now(ZoneInfo(settings.SCHEDULER_TIMEZONE)) + timedelta(days=365)
        end_time = start_time + timedelta(minutes=5)
        event = service.events().insert(
            calendarId=settings.GOOGLE_CALENDAR_ID,
            body={
                "summary": "Sales Agent calendar health check",
                "description": "Temporary event created by /health/calendar and deleted immediately.",
                "start": {"dateTime": start_time.isoformat(), "timeZone": settings.SCHEDULER_TIMEZONE},
                "end": {"dateTime": end_time.isoformat(), "timeZone": settings.SCHEDULER_TIMEZONE},
            },
            sendUpdates="none",
        ).execute()

        event_id = event.get("id")
        if event_id:
            delete_calendar_event(event_id)

        result["write"] = {"success": True, "temporary_event_deleted": bool(event_id)}
        result["success"] = result["read"]["success"] and result["write"]["success"]
        return result
    except Exception as exc:
        logger.opt(exception=True).error("Calendar health check failed: {}", str(exc))
        result["error"] = str(exc)
        return result


@integration_retry()
def _query_freebusy(service, time_min: str, time_max: str) -> dict:
    """Call Calendar freebusy with standard integration retry."""
    return service.freebusy().query(
        body={
            "timeMin": time_min,
            "timeMax": time_max,
            "timeZone": settings.SCHEDULER_TIMEZONE,
            "items": [{"id": settings.GOOGLE_CALENDAR_ID}],
        }
    ).execute()


def get_available_slots(
    date_from: Optional[datetime] = None,
    days_ahead: int = 7,
    slot_duration_minutes: int = 30,
) -> list[dict]:
    """
    Return a list of available 30-minute booking slots for the next N days.
    Checks the sales rep's Google Calendar for conflicts.

    Returns list of dicts: [{start: datetime, end: datetime, display: str}]
    """
    if date_from is None:
        date_from = datetime.now(ZoneInfo(settings.SCHEDULER_TIMEZONE))

    service = _build_calendar_service()

    # Define working hours
    working_start_hour = 9   # 9 AM
    working_end_hour = 17    # 5 PM

    # Get busy times from Google Calendar
    time_min = date_from.isoformat()
    time_max = (date_from + timedelta(days=days_ahead)).isoformat()

    try:
        freebusy = _query_freebusy(service, time_min, time_max)

        busy_times = freebusy.get("calendars", {}).get(settings.GOOGLE_CALENDAR_ID, {}).get("busy", [])
    except HttpError as e:
        logger.error(f"Calendar freebusy error: {e}")
        busy_times = []

    # Generate 30-minute slots for working hours
    slots = []
    tz = ZoneInfo(settings.SCHEDULER_TIMEZONE)
    current = date_from.replace(hour=working_start_hour, minute=0, second=0, microsecond=0)

    if current < date_from:
        current = date_from

    while len(slots) < 20 and current < date_from + timedelta(days=days_ahead):
        # Skip weekends
        if current.weekday() >= 5:  # Saturday=5, Sunday=6
            current += timedelta(days=1)
            current = current.replace(hour=working_start_hour, minute=0)
            continue

        # Skip outside working hours
        if current.hour >= working_end_hour:
            current += timedelta(days=1)
            current = current.replace(hour=working_start_hour, minute=0)
            continue

        slot_end = current + timedelta(minutes=slot_duration_minutes)

        # Check if slot conflicts with busy time
        is_busy = False
        for busy in busy_times:
            busy_start = datetime.fromisoformat(busy["start"]).astimezone(tz)
            busy_end = datetime.fromisoformat(busy["end"]).astimezone(tz)
            if not (slot_end <= busy_start or current >= busy_end):
                is_busy = True
                break

        if not is_busy:
            slots.append({
                "start": current,
                "end": slot_end,
                "display": format_datetime_display(current, settings.SCHEDULER_TIMEZONE),
            })

        current += timedelta(minutes=slot_duration_minutes)

    logger.info(f"Found {len(slots)} available slots")
    return slots


@integration_retry()
def create_meeting_with_meet_link(
    lead_name: str,
    lead_email: str,
    sales_rep_name: str,
    sales_rep_email: str,
    start_time: datetime,
    duration_minutes: int = 30,
    description: str = "",
) -> dict:
    """
    Create a Google Calendar event with a Google Meet conference link.

    The Meet link is automatically generated when conferenceData is included.
    Both the lead and the sales rep are added as attendees so they both
    receive the same meeting invite.

    Returns:
        {
            "event_id": str,
            "meet_link": str,
            "html_link": str,  # Calendar event URL
        }
    """
    service = _build_calendar_service()

    end_time = start_time + timedelta(minutes=duration_minutes)
    tz = settings.SCHEDULER_TIMEZONE

    event_body = {
        "summary": f"Product Demo — {lead_name} & {sales_rep_name}",
        "description": (
            description or
            f"Sales demo for {lead_name} from your inquiry.\n\n"
            f"Join via Google Meet link below.\n\n"
            f"Questions? Reply to this email."
        ),
        "start": {
            "dateTime": start_time.isoformat(),
            "timeZone": tz,
        },
        "end": {
            "dateTime": end_time.isoformat(),
            "timeZone": tz,
        },
        "attendees": [
            {"email": lead_email, "displayName": lead_name},
            {"email": sales_rep_email, "displayName": sales_rep_name},
        ],
        # This is the key: conferenceDataVersion=1 tells Calendar to create a Meet link
        "conferenceData": {
            "createRequest": {
                "requestId": f"meet-{lead_email}-{int(start_time.timestamp())}",
                "conferenceSolutionKey": {"type": "hangoutsMeet"},
            }
        },
        "reminders": {
            "useDefault": False,
            "overrides": [
                {"method": "email", "minutes": 24 * 60},   # 24 hours before
                {"method": "popup", "minutes": 60},          # 1 hour before
            ],
        },
        "guestsCanSeeOtherGuests": True,
        "sendUpdates": "all",  # Send email invites to all attendees
    }

    created_event = service.events().insert(
        calendarId=settings.GOOGLE_CALENDAR_ID,
        body=event_body,
        conferenceDataVersion=1,  # Required to generate Meet link
        sendNotifications=True,
    ).execute()

    # Extract Meet link from response
    meet_link = (
        created_event.get("conferenceData", {})
        .get("entryPoints", [{}])[0]
        .get("uri", "")
    )

    event_id = created_event.get("id", "")
    html_link = created_event.get("htmlLink", "")

    logger.info(f"Created meeting event_id={event_id} meet_link={meet_link}")
    return {
        "event_id": event_id,
        "meet_link": meet_link,
        "html_link": html_link,
    }


def verify_meet_creation() -> dict:
    """Create and delete a temporary Meet event to verify Meet link generation."""
    start_time = datetime.now(ZoneInfo(settings.SCHEDULER_TIMEZONE)) + timedelta(days=365, minutes=10)
    result = {
        "success": False,
        "meet_link": "",
        "event_id": "",
        "temporary_event_deleted": False,
    }

    try:
        event = create_meeting_with_meet_link(
            lead_name="Health Check",
            lead_email=settings.SALES_REP_EMAIL,
            sales_rep_name=settings.SALES_REP_NAME,
            sales_rep_email=settings.SALES_REP_EMAIL,
            start_time=start_time,
            duration_minutes=5,
            description="Temporary Google Meet health check event. This event is deleted immediately.",
        )
        result["event_id"] = event.get("event_id", "")
        result["meet_link"] = event.get("meet_link", "")

        if result["event_id"]:
            delete_calendar_event(result["event_id"])
            result["temporary_event_deleted"] = True

        result["success"] = bool(result["meet_link"]) and result["temporary_event_deleted"]
        return result
    except Exception as exc:
        logger.opt(exception=True).error("Meet health check failed: {}", str(exc))
        result["error"] = str(exc)
        return result
