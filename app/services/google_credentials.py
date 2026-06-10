"""
Google OAuth credential file bootstrap.
"""
import os

from app.core.config import settings


def ensure_google_credential_files() -> None:
    """
    Write Google OAuth JSON files from environment variables when provided.

    This supports deployments where secrets are injected as environment
    variables while Google client libraries still expect file paths.
    """
    for path, content in (
        (settings.GOOGLE_CREDENTIALS_FILE, settings.GOOGLE_CREDENTIALS_JSON),
        (settings.GOOGLE_TOKEN_FILE, settings.GOOGLE_TOKEN_JSON),
    ):
        if not content:
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as json_file:
            json_file.write(content)
