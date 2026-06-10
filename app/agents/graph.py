"""
app/agents/graph.py
────────────────────
LangGraph pipeline definition.
Assembles all agent nodes into a stateful directed graph.

Graph Flow:
    START
      ↓
    lead_qualification_agent
      ↓
    email_generation_agent
      ↓ (END of initial flow — pipeline pauses waiting for booking)

    [Lead books a slot → meeting_scheduler_agent called directly]

    meeting_scheduler_agent
      ↓
    reminder_agent (records reminders scheduled)
      ↓
    [APScheduler fires reminders independently]

    [Sales rep logs outcome → post_meeting_agent + follow_up_agent]

Note: This is a linear graph for the initial lead intake.
Post-booking flows are triggered via API endpoints that call agent functions directly,
since LangGraph state persistence with SQLite/PostgreSQL checkpointing handles resumption.
"""
from langgraph.graph import StateGraph, END, START

from app.agents.state import AgentState
from app.agents.qualification import lead_qualification_agent
from app.agents.email_generator import email_generation_agent
from app.agents.reminder import reminder_agent
from app.agents.persistence import get_checkpointer
from app.core.logging import logger
from app.core.config import settings


def should_send_email(state: AgentState) -> str:
    """
    Conditional edge: decide whether to send email based on lead category.
    HOT and WARM leads get the email. COLD leads can be filtered.
    """
    category = state.get("lead_category", "WARM")
    if category in ("HOT", "WARM", "COLD"):
        return "email_generation_agent"
    # Future: add cold lead nurture path
    return END


def build_initial_intake_graph() -> StateGraph:
    """
    Build the LangGraph for initial lead intake:
    Qualify → Generate Email → End (wait for booking).

    Uses PostgreSQL checkpoints for state persistence.
    """
    workflow = StateGraph(AgentState)

    # ── Add Nodes ───────────────────────────────────────────────
    workflow.add_node("lead_qualification_agent", lead_qualification_agent)
    workflow.add_node("email_generation_agent", email_generation_agent)

    # ── Define Edges ────────────────────────────────────────────
    workflow.add_edge(START, "lead_qualification_agent")

    # Conditional: always send email (can filter COLD leads here)
    workflow.add_conditional_edges(
        "lead_qualification_agent",
        should_send_email,
        {
            "email_generation_agent": "email_generation_agent",
            END: END,
        },
    )

    workflow.add_edge("email_generation_agent", END)

    return workflow


def build_post_booking_graph() -> StateGraph:
    """
    Graph for post-meeting flow (triggered after meeting outcome is logged).
    """
    from app.agents.post_meeting import post_meeting_agent
    from app.agents.follow_up import follow_up_agent

    workflow = StateGraph(AgentState)

    workflow.add_node("post_meeting_agent", post_meeting_agent)
    workflow.add_node("follow_up_agent", follow_up_agent)

    workflow.add_edge(START, "post_meeting_agent")
    workflow.add_edge("post_meeting_agent", "follow_up_agent")
    workflow.add_edge("follow_up_agent", END)

    return workflow


# ── Compiled Graph Instances ────────────────────────────────────
# PostgresSaver stores graph state durably across restarts and deployments.
_checkpointer = get_checkpointer()

intake_graph = build_initial_intake_graph().compile(checkpointer=_checkpointer)
post_meeting_graph = build_post_booking_graph().compile(checkpointer=_checkpointer)


def run_intake_pipeline(lead_id: int, lead_data: dict) -> AgentState:
    """
    Run the initial lead intake pipeline synchronously.

    Args:
        lead_id: Database ID of the lead
        lead_data: Full lead information dict

    Returns:
        Final AgentState after pipeline completion
    """
    import uuid
    thread_id = str(uuid.uuid4())

    initial_state: AgentState = {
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

    config = {"configurable": {"thread_id": thread_id}}

    logger.info(f"Starting intake pipeline for lead_id={lead_id} thread={thread_id}")

    # Store thread_id in DB for state resumption
    from app.core.database import SessionLocal
    from app.repositories.lead_repository import LeadRepository
    db = SessionLocal()
    try:
        repo = LeadRepository(db)
        repo.set_agent_thread_id(lead_id, thread_id)
        db.commit()
    finally:
        db.close()

    final_state = intake_graph.invoke(initial_state, config=config)
    logger.info(f"Intake pipeline complete for lead_id={lead_id} step={final_state.get('current_step')}")
    return final_state


def run_post_meeting_pipeline(
    lead_id: int,
    lead_data: dict,
    meeting_outcome: str,
    meeting_notes: str = "",
    meeting_id: int = None,
) -> AgentState:
    """
    Run the post-meeting pipeline after a sales rep logs an outcome.
    """
    import uuid
    thread_id = str(uuid.uuid4())

    state: AgentState = {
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
        "booking_status": "BOOKED",
        "booking_url": "",
        "followup_count": 0,
        "meeting_id": meeting_id,
        "google_event_id": None,
        "meet_link": None,
        "scheduled_at": None,
        "reminder_24h_sent": True,
        "reminder_1h_sent": True,
        "meeting_outcome": meeting_outcome,
        "meeting_notes": meeting_notes,
        "post_meeting_email_sent": False,
        "follow_up_sequence_complete": False,
        "follow_up_tasks_created": 0,
        "errors": [],
        "current_step": "POST_MEETING_START",
    }

    config = {"configurable": {"thread_id": thread_id}}
    final_state = post_meeting_graph.invoke(state, config=config)
    logger.info(f"Post-meeting pipeline complete for lead_id={lead_id}")
    return final_state
