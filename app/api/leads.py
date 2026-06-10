"""
app/api/leads.py
─────────────────
GET /leads       — List all leads (Jinja2 admin view)
GET /lead/{id}   — Get single lead detail (JSON)
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.lead import LeadResponse, LeadListResponse
from app.repositories.lead_repository import LeadRepository
from app.core.logging import logger

router = APIRouter(tags=["Leads"])
templates = Jinja2Templates(directory="app/templates")


@router.get(
    "/leads",
    response_class=HTMLResponse,
    summary="Admin: List all leads",
)
def list_leads(
    request: Request,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
) -> HTMLResponse:
    """
    Render the leads admin dashboard.
    Shows all leads with their qualification scores and pipeline status.
    """
    lead_repo = LeadRepository(db)
    leads, total = lead_repo.get_all_leads(skip=skip, limit=limit)

    return templates.TemplateResponse(
        "leads.html",
        {
            "request": request,
            "leads": leads,
            "total": total,
        },
    )


@router.get(
    "/lead/{lead_id}",
    response_model=LeadResponse,
    summary="Get single lead by ID",
)
def get_lead(
    lead_id: int,
    db: Session = Depends(get_db),
) -> LeadResponse:
    """Return full lead details including scores as JSON."""
    lead_repo = LeadRepository(db)
    lead = lead_repo.get_lead_by_id(lead_id)

    if not lead:
        raise HTTPException(status_code=404, detail=f"Lead id={lead_id} not found")

    return LeadResponse.model_validate(lead)
