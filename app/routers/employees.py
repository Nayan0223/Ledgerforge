"""Router for employee management, search, and hierarchy endpoints."""

from datetime import date
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import EmployeeCreate, EmployeeListOut, EmployeeOut, EmployeeUpdate
from app.services import employee_service

router = APIRouter(prefix="/employees", tags=["employees"])


@router.get("", response_model=EmployeeListOut, summary="List & search employees")
def list_employees(
    search: str | None = Query(None, description="Search by name, work email, or ID"),
    department_id: str | None = Query(None, description="Filter by department ID (e.g. D01)"),
    is_active: bool | None = Query(None, description="Filter by active status"),
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(20, ge=1, le=100, description="Items per page"),
    db: Session = Depends(get_db),
):
    """Returns paginated employees with optional search and filters.
    Sensitive personal information (e.g., date of birth) is never included in list responses.
    """
    return employee_service.list_employees(
        db=db,
        search=search,
        department_id=department_id,
        is_active=is_active,
        page=page,
        size=size,
    )


@router.get("/{employee_id}", response_model=EmployeeOut, summary="Get employee by ID")
def get_employee(
    employee_id: str,
    db: Session = Depends(get_db),
):
    """Fetches public details for a single employee."""
    return employee_service.get_employee(db=db, employee_id=employee_id)


@router.post("", response_model=EmployeeOut, status_code=status.HTTP_201_CREATED, summary="Create new employee")
def create_employee(
    data: EmployeeCreate,
    db: Session = Depends(get_db),
):
    """Enrolls a new employee with department, role, and manager validation."""
    return employee_service.create_employee(db=db, data=data)


@router.patch("/{employee_id}", response_model=EmployeeOut, summary="Update employee")
def update_employee(
    employee_id: str,
    data: EmployeeUpdate,
    db: Session = Depends(get_db),
):
    """Updates mutable employee attributes such as department, role, location, or status."""
    return employee_service.update_employee(db=db, employee_id=employee_id, data=data)


@router.delete("/{employee_id}", response_model=EmployeeOut, summary="Soft delete employee")
def delete_employee(
    employee_id: str,
    exit_date: date | None = Query(None, description="Optional custom termination/exit date"),
    db: Session = Depends(get_db),
):
    """Safely terminates an employee by recording an exit date and marking inactive.
    Never hard deletes records, preserving full tax, payroll, and audit trails.
    """
    return employee_service.soft_delete_employee(db=db, employee_id=employee_id, exit_date=exit_date)


@router.get("/{employee_id}/team", response_model=list[EmployeeOut], summary="Get manager's team")
def get_team(
    employee_id: str,
    include_inactive: bool = Query(False, description="Whether to include resigned/inactive former reports"),
    db: Session = Depends(get_db),
):
    """Returns direct reports for a given manager.
    By default returns active employees only so managers see their current operational team.
    """
    return employee_service.get_employee_team(db=db, employee_id=employee_id, include_inactive=include_inactive)
