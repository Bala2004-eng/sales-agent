"""
LangGraph checkpoint persistence.
"""
from contextlib import AbstractContextManager
from typing import Any

from app.core.config import settings
from app.core.logging import logger


_checkpoint_context: AbstractContextManager | None = None
_checkpointer: Any = None


def get_checkpointer() -> Any:
    """Return a process-wide PostgreSQL checkpointer for LangGraph."""
    global _checkpoint_context, _checkpointer

    if _checkpointer is not None:
        return _checkpointer

    try:
        from langgraph.checkpoint.postgres import PostgresSaver
    except ImportError as exc:
        raise RuntimeError(
            "PostgreSQL LangGraph persistence requires "
            "`langgraph-checkpoint-postgres` and `psycopg[binary,pool]`. "
            "Run `pip install -r requirements.txt`."
        ) from exc

    _checkpoint_context = PostgresSaver.from_conn_string(settings.DATABASE_URL)
    _checkpointer = _checkpoint_context.__enter__()
    _checkpointer.setup()
    logger.info("LangGraph PostgreSQL checkpointer initialized")
    return _checkpointer


def close_checkpointer() -> None:
    """Close the process-wide PostgreSQL checkpointer context."""
    global _checkpoint_context, _checkpointer
    if _checkpoint_context is not None:
        _checkpoint_context.__exit__(None, None, None)
    _checkpoint_context = None
    _checkpointer = None
