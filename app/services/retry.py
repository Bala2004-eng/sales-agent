"""
Shared retry policy for external integrations.
"""
from tenacity import before_sleep_log, retry, stop_after_attempt, wait_exponential

from app.core.config import settings
from app.core.logging import logger


def integration_retry():
    """Return the standard exponential backoff policy for API calls."""
    return retry(
        stop=stop_after_attempt(settings.INTEGRATION_MAX_RETRIES),
        wait=wait_exponential(
            multiplier=1,
            min=settings.INTEGRATION_RETRY_MIN_SECONDS,
            max=settings.INTEGRATION_RETRY_MAX_SECONDS,
        ),
        before_sleep=before_sleep_log(logger, "WARNING"),
        reraise=True,
    )
