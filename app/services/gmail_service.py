"""
app/services/gmail_service.py
──────────────────────────────
Gmail API integration for sending emails.
Handles OAuth token refresh and email composition.
"""
import base64
import json
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from app.core.config import settings
from app.core.logging import logger
from app.services.google_credentials import ensure_google_credential_files
from app.services.retry import integration_retry


# OAuth scopes required for sending email
GMAIL_SCOPES = [
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.readonly",
]


def _get_gmail_credentials() -> Credentials:
    """
    Load or refresh Google OAuth credentials for Gmail.
    On first run, opens browser for OAuth flow.
    Subsequent runs load the token from file.
    """
    ensure_google_credential_files()
    creds = None

    if os.path.exists(settings.GOOGLE_TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(settings.GOOGLE_TOKEN_FILE, GMAIL_SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            logger.info("Gmail credentials refreshed")
        else:
            # In production (Railway/Docker): token must be injected via GOOGLE_TOKEN_JSON env var.
            # run_local_server cannot be used — no browser available in containers.
            # To fix: run `python scripts/generate_token.py` locally, then set
            # GOOGLE_TOKEN_JSON = <contents of app/credentials/token.json> in Railway.
            raise RuntimeError(
                "Gmail token is missing or expired with no refresh token. "
                "Run `python scripts/generate_token.py` locally, copy the full "
                "contents of app/credentials/token.json, and set it as "
                "GOOGLE_TOKEN_JSON in your Railway environment variables."
            )

        # Save token for next run
        os.makedirs(os.path.dirname(settings.GOOGLE_TOKEN_FILE), exist_ok=True)
        with open(settings.GOOGLE_TOKEN_FILE, "w") as token:
            token.write(creds.to_json())

    return creds


def _build_gmail_service():
    """Build and return the Gmail API service client."""
    creds = _get_gmail_credentials()
    return build("gmail", "v1", credentials=creds)


def inspect_gmail_configuration() -> dict:
    """Return a local Gmail setup checklist without starting OAuth flow."""
    ensure_google_credential_files()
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
                "required_scopes": GMAIL_SCOPES,
                "token_scopes": [],
                "sender_email": settings.GMAIL_SENDER_EMAIL,
                "configured": False,
                "error": f"Could not read token file: {exc}",
            }

    missing_scopes = [scope for scope in GMAIL_SCOPES if scope not in token_scopes]
    configured = (
        os.path.exists(settings.GOOGLE_CREDENTIALS_FILE)
        and token_exists
        and not missing_scopes
        and bool(settings.GMAIL_SENDER_EMAIL)
    )

    return {
        "credentials_file": os.path.exists(settings.GOOGLE_CREDENTIALS_FILE),
        "token_file": token_exists,
        "required_scopes": GMAIL_SCOPES,
        "token_scopes": token_scopes,
        "missing_scopes": missing_scopes,
        "sender_email": settings.GMAIL_SENDER_EMAIL,
        "configured": configured,
    }


def _create_message(
    to: str,
    subject: str,
    body: str,
    sender_name: Optional[str] = None,
    reply_to: Optional[str] = None,
) -> dict:
    """
    Create a RFC 2822 formatted email message encoded in base64url.
    Supports both plain text and simple HTML.
    """
    message = MIMEMultipart("alternative")
    message["To"] = to
    message["From"] = f"{sender_name or settings.GMAIL_SENDER_NAME} <{settings.GMAIL_SENDER_EMAIL}>"
    message["Subject"] = subject
    if reply_to:
        message["Reply-To"] = reply_to

    # Plain text part (fallback)
    text_part = MIMEText(body, "plain")

    # HTML part (converts \n to <br> for better rendering)
    html_body = body.replace("\n", "<br>")
    html_body = f"""
    <html><body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333; max-width: 600px; margin: 0 auto; padding: 20px;">
    {html_body}
    <br><br>
    <hr style="border: none; border-top: 1px solid #eee;">
    <p style="font-size: 12px; color: #999;">
        You are receiving this email because you expressed interest via our website.<br>
        <a href="mailto:{settings.GMAIL_SENDER_EMAIL}?subject=Unsubscribe">Unsubscribe</a>
    </p>
    </body></html>
    """
    html_part = MIMEText(html_body, "html")

    message.attach(text_part)
    message.attach(html_part)

    # Encode to base64url as required by Gmail API
    raw = base64.urlsafe_b64encode(message.as_bytes()).decode("utf-8")
    return {"raw": raw}


@integration_retry()
def send_email(
    to: str,
    subject: str,
    body: str,
    sender_name: Optional[str] = None,
) -> Optional[str]:
    """
    Send an email via Gmail API.

    Returns:
        Gmail message ID if successful, None if failed.
    """
    try:
        service = _build_gmail_service()
        message = _create_message(to, subject, body, sender_name)
        sent = service.users().messages().send(userId="me", body=message).execute()
        message_id = sent.get("id")
        logger.info(f"Email sent to={to} subject='{subject}' gmail_id={message_id}")
        return message_id
    except HttpError as e:
        logger.error(f"Gmail API error sending to={to}: {e}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error sending email to={to}: {e}")
        raise


def send_test_email(to: str) -> dict:
    """Send a small diagnostic email and return structured status."""
    checklist = inspect_gmail_configuration()
    try:
        message_id = send_email(
            to=to,
            subject="Sales Agent Gmail health check",
            body="This is a diagnostic email from the Sales Agent system.",
        )
        return {
            "success": True,
            "message_id": message_id,
            "sent_to": to,
            "checklist": checklist,
        }
    except Exception as exc:
        logger.opt(exception=True).error("Gmail health check failed: {}", str(exc))
        return {
            "success": False,
            "sent_to": to,
            "error": str(exc),
            "checklist": checklist,
        }


def verify_gmail_access() -> dict:
    """Verify Gmail API access without sending an email."""
    checklist = inspect_gmail_configuration()
    try:
        service = _build_gmail_service()
        profile = service.users().getProfile(userId="me").execute()
        return {
            "success": True,
            "email_address": profile.get("emailAddress"),
            "messages_total": profile.get("messagesTotal"),
            "threads_total": profile.get("threadsTotal"),
            "checklist": checklist,
        }
    except Exception as exc:
        logger.opt(exception=True).error("Gmail access health check failed: {}", str(exc))
        return {
            "success": False,
            "error": str(exc),
            "checklist": checklist,
        }
