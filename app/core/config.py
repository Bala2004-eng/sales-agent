"""
app/core/config.py
──────────────────
Central settings management using pydantic-settings.
All configuration is loaded from environment variables / .env file.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import EmailStr
from functools import lru_cache


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Database ────────────────────────────────────────────────
    DATABASE_URL: str

    # ── Gemini AI ───────────────────────────────────────────────
    GEMINI_API_KEY: str
    GEMINI_MODEL: str = "gemini-2.0-flash"

    # ── Google OAuth ────────────────────────────────────────────
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = "http://localhost:8000/auth/callback"

    # ── Google Calendar ─────────────────────────────────────────
    GOOGLE_CALENDAR_ID: str = "primary"

    # ── Sales Representative ────────────────────────────────────
    SALES_REP_NAME: str = "Sales Team"
    SALES_REP_EMAIL: str = "salesrep@yourcompany.com"

    # ── Gmail ───────────────────────────────────────────────────
    GMAIL_SENDER_EMAIL: str = "noreply@yourcompany.com"
    GMAIL_SENDER_NAME: str = "Sales Team"

    # ── Application ─────────────────────────────────────────────
    APP_BASE_URL: str = "http://localhost:8000"
    ENVIRONMENT: str = "development"

    # ── File Paths ──────────────────────────────────────────────
    GOOGLE_CREDENTIALS_FILE: str = "app/credentials/credentials.json"
    GOOGLE_TOKEN_FILE: str = "app/credentials/token.json"
    GOOGLE_CREDENTIALS_JSON: str = ""
    GOOGLE_TOKEN_JSON: str = ""

    # ── Scheduler ───────────────────────────────────────────────
    SCHEDULER_TIMEZONE: str = "Asia/Kolkata"

    # ── Lead Scoring ────────────────────────────────────────────
    HOT_LEAD_THRESHOLD: int = 75
    WARM_LEAD_THRESHOLD: int = 50

    # ── Follow-Up Timing ────────────────────────────────────────
    FOLLOWUP_1_DELAY_HOURS: int = 48
    FOLLOWUP_2_DELAY_HOURS: int = 96

    # External API retry policy
    INTEGRATION_MAX_RETRIES: int = 3
    INTEGRATION_RETRY_MIN_SECONDS: int = 2
    INTEGRATION_RETRY_MAX_SECONDS: int = 10

    # Integration health checks
    HEALTHCHECK_EMAIL_TO: str = ""


@lru_cache()
def get_settings() -> Settings:
    """Return cached settings singleton."""
    return Settings()


settings = get_settings()
