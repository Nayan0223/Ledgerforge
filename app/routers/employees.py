from datetime import date
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import EmployeeCreate, EmployeeListOut, EmployeeOut, EmployeeUpdate, PageOut
from app.services import employee_service
from app.security import Principal, require_employee_or_staff, require_roles

router = APIRouter(prefix="/employees", tags=["employees"])


@router.get("", response_model=EmployeeListOut, summary="List & search employees")
def list_employees(
    search: str | None = Query(None, description="Search by name, work email, or ID"),
    department_id: str | None = Query(None, description="Filter by department ID (e.g. D01)"),
    is_active: bool | None = Query(None, description="Filter by active status"),
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(20, ge=1, le=100, description="Items per page"),
    db: Session = Depends(get_db),
    _principal: Principal = Depends(require_roles("admin", "hr")),
):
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
    principal: Principal = Depends(require_roles("admin", "hr", "employee")),
):
    require_employee_or_staff(employee_id, principal)
    return employee_service.get_employee(db=db, employee_id=employee_id)


@router.post("", response_model=EmployeeOut, status_code=status.HTTP_201_CREATED, summary="Create new employee")
def create_employee(
    data: EmployeeCreate,
    db: Session = Depends(get_db),
    _principal: Principal = Depends(require_roles("admin", "hr")),
):
    return employee_service.create_employee(db=db, data=data)


@router.patch("/{employee_id}", response_model=EmployeeOut, summary="Update employee")
def update_employee(
    employee_id: str,
    data: EmployeeUpdate,
    db: Session = Depends(get_db),
    _principal: Principal = Depends(require_roles("admin", "hr")),
):
    return employee_service.update_employee(db=db, employee_id=employee_id, data=data)


@router.delete("/{employee_id}", response_model=EmployeeOut, summary="Soft delete employee")
def delete_employee(
    employee_id: str,
    exit_date: date | None = Query(None, description="Optional custom termination/exit date"),
    db: Session = Depends(get_db),
    _principal: Principal = Depends(require_roles("admin")),
):
    return employee_service.soft_delete_employee(db=db, employee_id=employee_id, exit_date=exit_date)


@router.get("/{employee_id}/team", response_model=PageOut[EmployeeOut], summary="Get manager's team")
def get_team(
    employee_id: str,
    include_inactive: bool = Query(False, description="Whether to include resigned/inactive former reports"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _principal: Principal = Depends(require_roles("admin", "hr")),
):
    return employee_service.get_employee_team(db=db, employee_id=employee_id, include_inactive=include_inactive, page=page, size=size)
