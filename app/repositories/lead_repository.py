"""
app/repositories/lead_repository.py
─────────────────────────────────────
Data access layer for lead-related DB operations.
All SQL queries go through the repository — never in routes or agents.
"""
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import desc
from typing import Optional
from app.models.lead import Lead
from app.models.lead_score import LeadScore
from app.schemas.lead import GoogleFormWebhook
from app.core.logging import logger
import uuid


class LeadRepository:
    """All database operations related to leads and lead scores."""

    def __init__(self, db: Session):
        self.db = db

    def create_lead(self, payload: GoogleFormWebhook) -> Lead:
        """Create a new lead from Google Form data."""
        lead = Lead(
            google_form_id=payload.google_form_id or str(uuid.uuid4()),
            first_name=payload.first_name,
            last_name=payload.last_name,
            email=payload.email,
            company=payload.company,
            role=payload.role,
            team_size=payload.team_size,
            pain_point=payload.pain_point,
            budget=payload.budget,
            timeline=payload.timeline,
            source=payload.source,
            status="NEW",
        )
        self.db.add(lead)
        self.db.flush()  # Get the ID without committing
        logger.info(f"Created lead id={lead.id} email={lead.email}")
        return lead

    def get_lead_by_id(self, lead_id: int) -> Optional[Lead]:
        """Fetch a lead by primary key, including scores."""
        return (
            self.db.query(Lead)
            .options(joinedload(Lead.scores))
            .filter(Lead.id == lead_id)
            .first()
        )

    def get_lead_by_email(self, email: str) -> Optional[Lead]:
        """Check if a lead with this email already exists."""
        return self.db.query(Lead).filter(Lead.email == email).first()

    def get_all_leads(self, skip: int = 0, limit: int = 100) -> tuple[list[Lead], int]:
        """List all leads with pagination."""
        query = self.db.query(Lead).options(joinedload(Lead.scores))
        total = query.count()
        leads = query.order_by(desc(Lead.created_at)).offset(skip).limit(limit).all()
        return leads, total

    def update_lead_status(self, lead_id: int, status: str) -> Optional[Lead]:
        """Update the pipeline status of a lead."""
        lead = self.db.query(Lead).filter(Lead.id == lead_id).first()
        if lead:
            lead.status = status
            self.db.flush()
            logger.info(f"Lead id={lead_id} status updated to {status}")
        return lead

    def set_agent_thread_id(self, lead_id: int, thread_id: str) -> None:
        """Store the LangGraph thread ID for state resumption."""
        lead = self.db.query(Lead).filter(Lead.id == lead_id).first()
        if lead:
            lead.agent_thread_id = thread_id
            self.db.flush()

    def save_lead_score(
        self,
        lead_id: int,
        score: int,
        category: str,
        budget_score: int,
        authority_score: int,
        need_score: int,
        timeline_score: int,
        reasoning: str,
    ) -> LeadScore:
        """Persist AI qualification scores for a lead."""
        lead_score = LeadScore(
            lead_id=lead_id,
            score=score,
            category=category,
            budget_score=budget_score,
            authority_score=authority_score,
            need_score=need_score,
            timeline_score=timeline_score,
            reasoning=reasoning,
        )
        self.db.add(lead_score)
        self.db.flush()
        logger.info(f"Saved score for lead_id={lead_id}: {score}/100 ({category})")
        return lead_score

    def get_leads_by_status(self, status: str) -> list[Lead]:
        """Get all leads in a given pipeline status."""
        return self.db.query(Lead).filter(Lead.status == status).all()
