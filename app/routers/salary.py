from datetime import date
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.schemas import PageOut, SalaryRevisionCreate, SalaryRevisionOut, SalaryStructureOut
from app.services import salary_service
from app.security import Principal, require_employee_or_staff, require_roles

router = APIRouter(prefix="/employees/{employee_id}/salary", tags=["salary"])


@router.get("", response_model=SalaryStructureOut, summary="Get salary structure on any date")
def get_salary_structure(
    employee_id: str,
    as_of: date | None = Query(None, description="Target date (defaults to demo today)"),
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_roles("admin", "hr", "employee")),
):
    require_employee_or_staff(employee_id, principal)
    target_date = as_of or settings.demo_today
    return salary_service.get_structure(employee_id=employee_id, as_of=target_date, db=db)


@router.get("/revisions", response_model=PageOut[SalaryRevisionOut], summary="Get salary revision history")
def list_salary_revisions(
    employee_id: str,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_roles("admin", "hr", "employee")),
):
    require_employee_or_staff(employee_id, principal)
    return salary_service.get_revisions(employee_id=employee_id, db=db, page=page, size=size)


@router.post("/revisions", response_model=SalaryRevisionOut, status_code=status.HTTP_201_CREATED, summary="Revise employee salary")
def create_salary_revision(
    employee_id: str,
    data: SalaryRevisionCreate,
    db: Session = Depends(get_db),
    _principal: Principal = Depends(require_roles("admin", "hr")),
):
    return salary_service.revise_salary(employee_id=employee_id, data=data, db=db)
