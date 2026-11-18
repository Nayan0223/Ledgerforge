from datetime import date

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import (
    AttendanceCreate,
    AttendanceOut,
    LeaveDecision,
    LeaveBalanceOut,
    LeaveRequestCreate,
    LeaveRequestOut,
    LeaveTypeCreate,
    LeaveTypeOut,
    MonthlyAttendanceSummary,
    ShiftCreate,
    ShiftOut,
    PageOut,
)
from app.services import time_service
from app.security import Principal, require_employee_or_staff, require_roles
from app.pagination import page_values

router = APIRouter(tags=["time tracking"])


@router.get("/shifts", response_model=PageOut[ShiftOut])
def list_shifts(page: int = Query(1, ge=1), size: int = Query(50, ge=1, le=100), db: Session = Depends(get_db), _principal: Principal = Depends(require_roles("admin", "hr"))):
    return time_service.list_shifts(db, page, size)


@router.post("/shifts", response_model=ShiftOut, status_code=status.HTTP_201_CREATED)
def create_shift(data: ShiftCreate, db: Session = Depends(get_db), _principal: Principal = Depends(require_roles("admin"))):
    return time_service.create_shift(db, data)


@router.post("/employees/{employee_id}/attendance", response_model=AttendanceOut, status_code=status.HTTP_201_CREATED)
def record_attendance(employee_id: str, data: AttendanceCreate, db: Session = Depends(get_db), principal: Principal = Depends(require_roles("admin", "hr", "employee"))):
    require_employee_or_staff(employee_id, principal)
    return time_service.create_attendance(db, employee_id, data)


@router.get("/employees/{employee_id}/attendance", response_model=PageOut[AttendanceOut])
def get_attendance(
    employee_id: str,
    start_date: date = Query(...),
    end_date: date = Query(...),
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_roles("admin", "hr", "employee")),
):
    require_employee_or_staff(employee_id, principal)
    return time_service.list_attendance(db, employee_id, start_date, end_date, page, size)


@router.get("/employees/{employee_id}/attendance/monthly-summary", response_model=MonthlyAttendanceSummary)
def monthly_attendance_summary(
    employee_id: str,
    year: int = Query(..., ge=2000, le=2200),
    month: int = Query(..., ge=1, le=12),
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_roles("admin", "hr", "employee")),
):
    require_employee_or_staff(employee_id, principal)
    return time_service.monthly_summary(db, employee_id, year, month)


@router.get("/leave-types", response_model=PageOut[LeaveTypeOut])
def list_leave_types(page: int = Query(1, ge=1), size: int = Query(50, ge=1, le=100), db: Session = Depends(get_db), _principal: Principal = Depends(require_roles("admin", "hr", "employee"))):
    return time_service.list_leave_types(db, page, size)


@router.post("/leave-types", response_model=LeaveTypeOut, status_code=status.HTTP_201_CREATED)
def create_leave_type(data: LeaveTypeCreate, db: Session = Depends(get_db), _principal: Principal = Depends(require_roles("admin", "hr"))):
    return time_service.create_leave_type(db, data)


@router.post("/employees/{employee_id}/leave-requests", response_model=LeaveRequestOut, status_code=status.HTTP_201_CREATED)
def create_leave_request(employee_id: str, data: LeaveRequestCreate, db: Session = Depends(get_db), principal: Principal = Depends(require_roles("admin", "hr", "employee"))):
    require_employee_or_staff(employee_id, principal)
    return time_service.create_leave_request(db, employee_id, data)


@router.get("/employees/{employee_id}/leave-requests", response_model=PageOut[LeaveRequestOut])
def list_leave_requests(
    employee_id: str,
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_roles("admin", "hr", "employee")),
):
    require_employee_or_staff(employee_id, principal)
    return time_service.list_leave_requests(db, employee_id, start_date, end_date, page, size)


@router.get("/employees/{employee_id}/leave-balances", response_model=PageOut[LeaveBalanceOut])
def get_leave_balances(
    employee_id: str,
    year: int = Query(..., ge=2000, le=2200),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_roles("admin", "hr", "employee")),
):
    require_employee_or_staff(employee_id, principal)
    return page_values(time_service.leave_balances(db, employee_id, year), page, size)


@router.patch("/leave-requests/{request_id}/decision", response_model=LeaveRequestOut)
def decide_leave_request(request_id: str, data: LeaveDecision, db: Session = Depends(get_db), _principal: Principal = Depends(require_roles("admin", "hr"))):
    return time_service.decide_leave_request(db, request_id, data)
