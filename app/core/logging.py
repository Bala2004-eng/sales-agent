"""
app/core/logging.py
────────────────────
Loguru-based structured logging configuration.
All modules import `logger` from here.
"""
import sys
from loguru import logger
from app.core.config import settings


def configure_logging() -> None:
    """Set up loguru with appropriate handlers for the current environment."""
    # Remove default handler
    logger.remove()

    if settings.ENVIRONMENT == "production":
        # JSON structured logs for production (machine-readable)
        logger.add(
            sys.stdout,
            format="{time:YYYY-MM-DDTHH:mm:ss.SSSZ} | {level} | {name}:{function}:{line} | {message}",
            level="INFO",
            serialize=True,  # Output as JSON
        )
        # Also write to file with rotation
        logger.add(
            "logs/sales_agent_{time:YYYY-MM-DD}.log",
            rotation="1 day",
            retention="30 days",
            level="INFO",
            serialize=True,
        )
    else:
        # Pretty colored logs for development
        logger.add(
            sys.stdout,
            format=(
                "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
                "<level>{level: <8}</level> | "
                "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
                "<level>{message}</level>"
            ),
            level="DEBUG",
            colorize=True,
        )


# Run configuration immediately on import
configure_logging()

__all__ = ["logger"]
