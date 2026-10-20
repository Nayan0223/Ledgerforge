"""Service layer for employee business logic."""

from datetime import date
from math import ceil
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.models import Employee, Department, Role
from app.schemas import EmployeeCreate, EmployeeUpdate, EmployeeListOut, EmployeeOut


def list_employees(
    db: Session,
    search: str | None = None,
    department_id: str | None = None,
    is_active: bool | None = None,
    page: int = 1,
    size: int = 20,
) -> EmployeeListOut:
    """Lists employees with optional search, department filter, active status, and pagination."""
    query = db.query(Employee)

    if search:
        search_pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Employee.full_name.ilike(search_pattern),
                Employee.work_email.ilike(search_pattern),
                Employee.employee_id.ilike(search_pattern),
            )
        )

    if department_id:
        query = query.filter(Employee.department_id == department_id.strip())

    if is_active is not None:
        query = query.filter(Employee.is_active == is_active)

    total = query.count()
    pages = ceil(total / size) if total > 0 else 1
    offset = (page - 1) * size

    items = query.order_by(Employee.employee_id).offset(offset).limit(size).all()

    return EmployeeListOut(
        items=[EmployeeOut.model_validate(item) for item in items],
        total=total,
        page=page,
        size=size,
        pages=pages,
    )


def get_employee(db: Session, employee_id: str) -> Employee:
    """Fetches an employee by ID or raises 404."""
    emp = db.get(Employee, employee_id.strip())
    if not emp:
        raise HTTPException(status_code=404, detail=f"Employee '{employee_id}' not found")
    return emp


def create_employee(db: Session, data: EmployeeCreate) -> Employee:
    """Creates a new employee record after validating departments and roles."""
    # Check department exists
    dept = db.get(Department, data.department_id)
    if not dept:
        raise HTTPException(status_code=422, detail=f"Department '{data.department_id}' does not exist")

    # Check role exists
    role = db.get(Role, data.role_id)
    if not role:
        raise HTTPException(status_code=422, detail=f"Role '{data.role_id}' does not exist")

    # Check manager if provided
    if data.manager_id:
        mgr = db.get(Employee, data.manager_id)
        if not mgr:
            raise HTTPException(status_code=422, detail=f"Manager '{data.manager_id}' does not exist")

    # Check email uniqueness
    existing_email = db.query(Employee).filter(Employee.work_email == data.work_email).first()
    if existing_email:
        raise HTTPException(status_code=400, detail=f"Work email '{data.work_email}' is already in use")

    # Generate employee_id if not supplied
    employee_id = data.employee_id
    if not employee_id:
        max_emp = db.query(Employee.employee_id).order_by(Employee.employee_id.desc()).first()
        if max_emp and max_emp[0].startswith("EMP"):
            try:
                num = int(max_emp[0][3:]) + 1
                employee_id = f"EMP{num:04d}"
            except ValueError:
                employee_id = f"EMP{db.query(Employee).count() + 1:04d}"
        else:
            employee_id = f"EMP{db.query(Employee).count() + 1:04d}"

    # Split full name into first and last
    parts = data.full_name.strip().split(maxsplit=1)
    first_name = parts[0]
    last_name = parts[1] if len(parts) > 1 else ""

    emp = Employee(
        employee_id=employee_id,
        full_name=data.full_name.strip(),
        first_name=first_name,
        last_name=last_name,
        work_email=data.work_email.strip(),
        phone=data.phone,
        date_of_birth=data.date_of_birth,
        gender=data.gender,
        department_id=data.department_id,
        role_id=data.role_id,
        manager_id=data.manager_id,
        hire_date=data.hire_date,
        work_location=data.work_location,
        work_mode=data.work_mode,
        employment_type=data.employment_type,
        city=data.city,
        state=data.state,
        employment_status="ACTIVE",
        is_active=True,
    )
    db.add(emp)
    db.commit()
    db.refresh(emp)
    return emp


def update_employee(db: Session, employee_id: str, data: EmployeeUpdate) -> Employee:
    """Updates selected fields of an existing employee."""
    emp = get_employee(db, employee_id)

    update_dict = data.model_dump(exclude_unset=True)

    if "department_id" in update_dict and update_dict["department_id"]:
        if not db.get(Department, update_dict["department_id"]):
            raise HTTPException(status_code=422, detail=f"Department '{update_dict['department_id']}' does not exist")

    if "role_id" in update_dict and update_dict["role_id"]:
        if not db.get(Role, update_dict["role_id"]):
            raise HTTPException(status_code=422, detail=f"Role '{update_dict['role_id']}' does not exist")

    if "manager_id" in update_dict and update_dict["manager_id"]:
        if update_dict["manager_id"] == employee_id:
            raise HTTPException(status_code=422, detail="An employee cannot be their own manager")
        if not db.get(Employee, update_dict["manager_id"]):
            raise HTTPException(status_code=422, detail=f"Manager '{update_dict['manager_id']}' does not exist")

    if "work_email" in update_dict and update_dict["work_email"]:
        clash = db.query(Employee).filter(
            Employee.work_email == update_dict["work_email"],
            Employee.employee_id != employee_id,
        ).first()
        if clash:
            raise HTTPException(status_code=400, detail="Work email is already in use by another employee")

    for field, val in update_dict.items():
        setattr(emp, field, val)

    if "full_name" in update_dict and update_dict["full_name"]:
        parts = update_dict["full_name"].strip().split(maxsplit=1)
        emp.first_name = parts[0]
        emp.last_name = parts[1] if len(parts) > 1 else ""

    db.commit()
    db.refresh(emp)
    return emp


def soft_delete_employee(db: Session, employee_id: str, exit_date: date | None = None) -> Employee:
    """Safely removes an employee via soft delete, preserving all payroll and assignment history."""
    emp = get_employee(db, employee_id)

    effective_exit = exit_date or date.today()
    emp.exit_date = effective_exit
    emp.is_active = False
    emp.employment_status = "EXITED"

    db.commit()
    db.refresh(emp)
    return emp


def get_employee_team(db: Session, employee_id: str, include_inactive: bool = False) -> list[Employee]:
    """Returns direct reports for a manager.
    By default returns active employees only to reflect the current operating team,
    while permitting auditors to include former team members via include_inactive=True.
    """
    # Verify manager exists
    get_employee(db, employee_id)

    query = db.query(Employee).filter(Employee.manager_id == employee_id)
    if not include_inactive:
        query = query.filter(Employee.is_active == True)

    return query.order_by(Employee.full_name).all()
