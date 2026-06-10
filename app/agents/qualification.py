"""
app/agents/qualification.py
────────────────────────────
LeadQualificationAgent node.
Uses Gemini AI to score leads using the BANT framework.
"""
from app.agents.state import AgentState
from app.services import gemini_service
from app.repositories.lead_repository import LeadRepository
from app.core.database import SessionLocal
from app.core.logging import logger


def lead_qualification_agent(state: AgentState) -> AgentState:
    """
    NODE: LeadQualificationAgent

    Responsibilities:
    1. Call Gemini with lead data
    2. Parse the BANT score (Budget, Authority, Need, Timeline)
    3. Persist scores to the database
    4. Update lead status to QUALIFIED
    5. Return updated state

    Error handling:
    - If Gemini fails (after retries), defaults to WARM/50 score
    - Always completes so the pipeline continues
    """
    lead_id = state["lead_id"]
    lead_data = state["lead_data"]

    logger.info(f"[LeadQualificationAgent] Qualifying lead_id={lead_id}")

    try:
        # Call Gemini for BANT analysis
        score_result = gemini_service.qualify_lead(lead_data)

        score = score_result["score"]
        category = score_result["category"]
        reasoning = score_result["reasoning"]
        budget_score = score_result["budget_score"]
        authority_score = score_result["authority_score"]
        need_score = score_result["need_score"]
        timeline_score = score_result["timeline_score"]

        # Persist to database
        db = SessionLocal()
        try:
            repo = LeadRepository(db)
            repo.save_lead_score(
                lead_id=lead_id,
                score=score,
                category=category,
                budget_score=budget_score,
                authority_score=authority_score,
                need_score=need_score,
                timeline_score=timeline_score,
                reasoning=reasoning,
            )
            repo.update_lead_status(lead_id, "QUALIFIED")
            db.commit()
        finally:
            db.close()

        logger.info(f"[LeadQualificationAgent] lead_id={lead_id} → {category} ({score}/100)")

        return {
            **state,
            "qualification_score": score,
            "lead_category": category,
            "qualification_reasoning": reasoning,
            "budget_score": budget_score,
            "authority_score": authority_score,
            "need_score": need_score,
            "timeline_score": timeline_score,
            "current_step": "QUALIFIED",
        }

    except Exception as e:
        logger.error(f"[LeadQualificationAgent] Error for lead_id={lead_id}: {e}")
        # Default fallback: treat as WARM lead so pipeline continues
        return {
            **state,
            "qualification_score": 50,
            "lead_category": "WARM",
            "qualification_reasoning": "Default score due to AI service error",
            "budget_score": 12,
            "authority_score": 12,
            "need_score": 13,
            "timeline_score": 13,
            "current_step": "QUALIFIED",
            "errors": [f"Qualification error: {str(e)}"],
        }
