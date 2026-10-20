"""Router for salary structure lookups, revision histories, and salary changes."""

from datetime import date
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.schemas import SalaryRevisionCreate, SalaryRevisionOut, SalaryStructureOut
from app.services import salary_service

router = APIRouter(prefix="/employees/{employee_id}/salary", tags=["salary"])


@router.get("", response_model=SalaryStructureOut, summary="Get salary structure on any date")
def get_salary_structure(
    employee_id: str,
    as_of: date | None = Query(None, description="Target date (defaults to demo today)"),
    db: Session = Depends(get_db),
):
    """Answers: 'What was this person's pay on any date?'
    Returns all active salary components and the exact monthly fixed gross on that calendar date.
    """
    target_date = as_of or settings.demo_today
    return salary_service.get_structure(employee_id=employee_id, as_of=target_date, db=db)


@router.get("/revisions", response_model=list[SalaryRevisionOut], summary="Get salary revision history")
def list_salary_revisions(
    employee_id: str,
    db: Session = Depends(get_db),
):
    """Returns chronological audit trail of all pay changes, raises, and effective dates."""
    return salary_service.get_revisions(employee_id=employee_id, db=db)


@router.post("/revisions", response_model=SalaryRevisionOut, status_code=status.HTTP_201_CREATED, summary="Revise employee salary")
def create_salary_revision(
    employee_id: str,
    data: SalaryRevisionCreate,
    db: Session = Depends(get_db),
):
    """Closes previous salary structure records and opens new component amounts effective on the specified date."""
    return salary_service.revise_salary(employee_id=employee_id, data=data, db=db)
