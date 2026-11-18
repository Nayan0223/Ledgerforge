from calendar import monthrange
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import AttendanceRecord, Employee, Holiday, LeaveBalance, LeaveRequest, LeaveType, Shift
from app.schemas import AttendanceCreate, LeaveDecision, LeaveRequestCreate, LeaveTypeCreate, ShiftCreate
from app.pagination import page_query


def create_shift(db: Session, data: ShiftCreate) -> Shift:
    if db.get(Shift, data.shift_id) or db.query(Shift).filter(Shift.shift_name == data.shift_name).first():
        raise HTTPException(status_code=409, detail="Shift ID or name already exists")
    shift = Shift(
        **data.model_dump(exclude={"start_time", "end_time"}),
        start_time=data.start_time,
        end_time=data.end_time,
    )
    db.add(shift)
    db.commit()
    db.refresh(shift)
    return shift


def list_shifts(db: Session, page: int = 1, size: int = 50) -> dict:
    query = db.query(Shift).filter(Shift.is_active.is_(True)).order_by(Shift.shift_name)
    return page_query(query, page, size)


def create_attendance(db: Session, employee_id: str, data: AttendanceCreate) -> AttendanceRecord:
    employee = db.get(Employee, employee_id)
    if not employee:
        raise HTTPException(status_code=404, detail=f"Employee '{employee_id}' not found")
    if data.attendance_date < employee.hire_date or (employee.exit_date and data.attendance_date > employee.exit_date):
        raise HTTPException(status_code=422, detail="Attendance date must fall within the employee's employment dates")
    if db.query(AttendanceRecord).filter_by(employee_id=employee_id, attendance_date=data.attendance_date).first():
        raise HTTPException(status_code=409, detail="Attendance has already been recorded for this employee and date")

    shift = None
    if data.shift_id:
        shift = db.get(Shift, data.shift_id)
        if not shift or not shift.is_active:
            raise HTTPException(status_code=422, detail=f"Active shift '{data.shift_id}' does not exist")
    if data.clock_out_at and not data.clock_in_at:
        raise HTTPException(status_code=422, detail="A clock-out timestamp requires a clock-in timestamp")
    worked_minutes = data.worked_minutes
    if data.clock_in_at and data.clock_out_at:
        elapsed_minutes = int((data.clock_out_at - data.clock_in_at).total_seconds() // 60)
        if elapsed_minutes < 0:
            raise HTTPException(status_code=422, detail="Clock-out must be after clock-in")
        worked_minutes = max(0, elapsed_minutes - (shift.break_minutes if shift else 0))
    elif data.clock_in_at and not data.clock_out_at:
        worked_minutes = 0

    record = AttendanceRecord(
        attendance_id=str(uuid4()), employee_id=employee_id,
        attendance_date=data.attendance_date, shift_id=data.shift_id,
        status=data.status, clock_in_at=data.clock_in_at,
        clock_out_at=data.clock_out_at, worked_minutes=worked_minutes, notes=data.notes,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def list_attendance(db: Session, employee_id: str, start_date: date, end_date: date, page: int = 1, size: int = 50) -> dict:
    if not db.get(Employee, employee_id):
        raise HTTPException(status_code=404, detail=f"Employee '{employee_id}' not found")
    if start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date must be on or before end_date")
    query = (
        db.query(AttendanceRecord)
        .filter(AttendanceRecord.employee_id == employee_id,
                AttendanceRecord.attendance_date >= start_date,
                AttendanceRecord.attendance_date <= end_date)
        .order_by(AttendanceRecord.attendance_date)
    )
    return page_query(query, page, size)


def _holiday_dates(db: Session, state: str, start_date: date, end_date: date) -> set[date]:
    rows = db.query(Holiday.holiday_date).filter(
        Holiday.holiday_date >= start_date,
        Holiday.holiday_date <= end_date,
        (Holiday.state.is_(None) | (Holiday.state == state)),
    ).all()
    return {row[0] for row in rows}


def _working_dates(db: Session, state: str, start_date: date, end_date: date) -> list[date]:
    holidays = _holiday_dates(db, state, start_date, end_date)
    days: list[date] = []
    current = start_date
    while current <= end_date:
        if current.weekday() < 5 and current not in holidays:
            days.append(current)
        current += timedelta(days=1)
    return days


def _leave_days_for_year(db: Session, state: str, start_date: date, end_date: date, year: int) -> Decimal:
    year_start = date(year, 1, 1)
    year_end = date(year, 12, 31)
    start = max(start_date, year_start)
    end = min(end_date, year_end)
    if start > end:
        return Decimal("0")
    return Decimal(len(_working_dates(db, state, start, end)))


def create_leave_type(db: Session, data: LeaveTypeCreate) -> LeaveType:
    if db.get(LeaveType, data.leave_type_id) or db.query(LeaveType).filter(LeaveType.code == data.code).first():
        raise HTTPException(status_code=409, detail="Leave type ID or code already exists")
    leave_type = LeaveType(**data.model_dump())
    db.add(leave_type)
    db.commit()
    db.refresh(leave_type)
    return leave_type


def list_leave_types(db: Session, page: int = 1, size: int = 50) -> dict:
    query = db.query(LeaveType).filter(LeaveType.is_active.is_(True)).order_by(LeaveType.code)
    return page_query(query, page, size)


def _requested_leave_days(db: Session, employee: Employee, data: LeaveRequestCreate) -> Decimal:
    if data.start_date > data.end_date:
        raise HTTPException(status_code=422, detail="end_date must be on or after start_date")
    if data.start_date < employee.hire_date or (employee.exit_date and data.end_date > employee.exit_date):
        raise HTTPException(status_code=422, detail="Leave dates must fall within the employee's employment dates")
    if data.half_day:
        if data.start_date != data.end_date or data.half_day_period is None:
            raise HTTPException(status_code=422, detail="Half-day leave must be one work date with AM or PM selected")
        if data.start_date not in _working_dates(db, employee.state, data.start_date, data.end_date):
            raise HTTPException(status_code=422, detail="Half-day leave cannot be taken on a weekend or holiday")
        return Decimal("0.5")
    if data.half_day_period is not None:
        raise HTTPException(status_code=422, detail="half_day_period is only valid for a half-day request")
    return Decimal(len(_working_dates(db, employee.state, data.start_date, data.end_date)))


def create_leave_request(db: Session, employee_id: str, data: LeaveRequestCreate) -> LeaveRequest:
    employee = db.get(Employee, employee_id)
    if not employee:
        raise HTTPException(status_code=404, detail=f"Employee '{employee_id}' not found")
    if not employee.is_active:
        raise HTTPException(status_code=422, detail="Inactive employees cannot submit leave requests")
    leave_type = db.get(LeaveType, data.leave_type_id)
    if not leave_type or not leave_type.is_active:
        raise HTTPException(status_code=422, detail=f"Active leave type '{data.leave_type_id}' does not exist")
    days = _requested_leave_days(db, employee, data)
    if days <= 0:
        raise HTTPException(status_code=422, detail="The requested period contains no working days")

    overlap = db.query(LeaveRequest).filter(
        LeaveRequest.employee_id == employee_id,
        LeaveRequest.status.in_(["PENDING", "APPROVED"]),
        LeaveRequest.start_date <= data.end_date,
        LeaveRequest.end_date >= data.start_date,
    ).first()
    if overlap:
        raise HTTPException(status_code=409, detail="Leave dates overlap an existing pending or approved request")

    request = LeaveRequest(
        request_id=str(uuid4()), employee_id=employee_id,
        leave_type_id=data.leave_type_id, start_date=data.start_date,
        end_date=data.end_date, requested_days=days, half_day=data.half_day,
        half_day_period=data.half_day_period, reason=data.reason.strip(), status="PENDING",
    )
    db.add(request)
    db.commit()
    db.refresh(request)
    return request


def list_leave_requests(db: Session, employee_id: str, start_date: date | None = None, end_date: date | None = None, page: int = 1, size: int = 20) -> dict:
    if not db.get(Employee, employee_id):
        raise HTTPException(status_code=404, detail=f"Employee '{employee_id}' not found")
    query = db.query(LeaveRequest).filter(LeaveRequest.employee_id == employee_id)
    if start_date:
        query = query.filter(LeaveRequest.end_date >= start_date)
    if end_date:
        query = query.filter(LeaveRequest.start_date <= end_date)
    return page_query(query.order_by(LeaveRequest.start_date.desc()), page, size)


def _get_or_create_balance(db: Session, employee: Employee, leave_type: LeaveType, year: int) -> LeaveBalance:
    balance = db.query(LeaveBalance).filter_by(
        employee_id=employee.employee_id, leave_type_id=leave_type.leave_type_id, year=year
    ).first()
    if balance:
        return balance
    carry = Decimal("0")
    previous = db.query(LeaveBalance).filter_by(
        employee_id=employee.employee_id, leave_type_id=leave_type.leave_type_id, year=year - 1
    ).first()
    if previous and leave_type.carry_forward_limit > 0:
        carry = min(Decimal(str(previous.entitled_days)) - Decimal(str(previous.used_days)), Decimal(str(leave_type.carry_forward_limit)))
        carry = max(carry, Decimal("0"))
    balance = LeaveBalance(
        balance_id=str(uuid4()), employee_id=employee.employee_id,
        leave_type_id=leave_type.leave_type_id, year=year,
        entitled_days=Decimal(str(leave_type.annual_quota)) + carry,
        used_days=Decimal("0"),
    )
    return balance


def leave_balances(db: Session, employee_id: str, year: int) -> list[dict]:
    employee = db.get(Employee, employee_id)
    if not employee:
        raise HTTPException(status_code=404, detail=f"Employee '{employee_id}' not found")
    output = []
    leave_types = db.query(LeaveType).filter(LeaveType.is_active.is_(True)).order_by(LeaveType.code).all()
    for leave_type in leave_types:
        balance = _get_or_create_balance(db, employee, leave_type, year)
        pending = db.query(LeaveRequest).filter(
            LeaveRequest.employee_id == employee_id,
            LeaveRequest.leave_type_id == leave_type.leave_type_id,
            LeaveRequest.status == "PENDING",
            LeaveRequest.start_date <= date(year, 12, 31),
            LeaveRequest.end_date >= date(year, 1, 1),
        ).all()
        carry = max(Decimal("0"), Decimal(str(balance.entitled_days)) - Decimal(str(leave_type.annual_quota)))
        approved = Decimal(str(balance.used_days))
        pending_days = sum((Decimal(str(item.requested_days)) for item in pending), Decimal("0"))
        output.append({
            "employee_id": employee_id, "leave_type_id": leave_type.leave_type_id,
            "leave_code": leave_type.code, "leave_name": leave_type.name,
            "year": year, "annual_quota": Decimal(str(leave_type.annual_quota)),
            "carry_forward_days": carry, "approved_days": approved,
            "pending_days": pending_days,
            "available_days": max(Decimal("0"), Decimal(str(balance.entitled_days)) - approved),
        })
    return output


def decide_leave_request(db: Session, request_id: str, data: LeaveDecision) -> LeaveRequest:
    request = db.get(LeaveRequest, request_id)
    if not request:
        raise HTTPException(status_code=404, detail=f"Leave request '{request_id}' not found")
    if request.status != "PENDING":
        raise HTTPException(status_code=409, detail="Only pending leave requests can be decided")
    approver = db.get(Employee, data.decided_by)
    if not approver or not approver.is_active:
        raise HTTPException(status_code=422, detail=f"Active approver '{data.decided_by}' does not exist")
    if approver.employee_id == request.employee_id:
        raise HTTPException(status_code=422, detail="Employees cannot approve their own leave requests")

    if data.status == "APPROVED":
        employee = db.get(Employee, request.employee_id)
        leave_type = db.get(LeaveType, request.leave_type_id)
        days_by_year: dict[int, Decimal] = {}
        for year in range(request.start_date.year, request.end_date.year + 1):
            days = _leave_days_for_year(db, employee.state, request.start_date, request.end_date, year)
            if request.half_day:
                days = Decimal("0.5") if year == request.start_date.year else Decimal("0")
            if days:
                days_by_year[year] = days
        balances = {year: _get_or_create_balance(db, employee, leave_type, year) for year in days_by_year}
        for year, days in days_by_year.items():
            balance = balances[year]
            available = Decimal(str(balance.entitled_days)) - Decimal(str(balance.used_days))
            if days > available:
                raise HTTPException(
                    status_code=422,
                    detail=f"Insufficient {leave_type.code} balance for {year}: {available} day(s) available, {days} requested",
                )
        for year, days in days_by_year.items():
            balance = balances[year]
            db.add(balance)
            balance.used_days = Decimal(str(balance.used_days)) + days

    request.status = data.status
    request.decided_by = data.decided_by
    request.decision_note = data.decision_note
    request.decided_at = datetime.utcnow()
    db.commit()
    db.refresh(request)
    return request


def monthly_summary(db: Session, employee_id: str, year: int, month: int) -> dict:
    employee = db.get(Employee, employee_id)
    if not employee:
        raise HTTPException(status_code=404, detail=f"Employee '{employee_id}' not found")
    if month < 1 or month > 12:
        raise HTTPException(status_code=422, detail="month must be between 1 and 12")
    start = date(year, month, 1)
    end = date(year, month, monthrange(year, month)[1])
    records = db.query(AttendanceRecord).filter(
        AttendanceRecord.employee_id == employee_id,
        AttendanceRecord.attendance_date >= start,
        AttendanceRecord.attendance_date <= end,
    ).all()
    days_present = Decimal("0")
    wfh_days = Decimal("0")
    absent_days = Decimal("0")
    late_days = 0
    overtime_minutes = 0
    missing_checkout = 0
    for record in records:
        if record.status == "PRESENT":
            days_present += Decimal("1")
        elif record.status == "HALF_DAY":
            days_present += Decimal("0.5")
            absent_days += Decimal("0.5")
        elif record.status in {"WFH", "REMOTE"}:
            wfh_days += Decimal("1")
        elif record.status == "ABSENT":
            absent_days += Decimal("1")
        shift = db.get(Shift, record.shift_id) if record.shift_id else None
        if record.clock_in_at and not record.clock_out_at:
            missing_checkout += 1
        if record.clock_in_at and shift:
            shift_start = shift.start_time
            if record.clock_in_at.time().replace(tzinfo=None) > shift_start:
                late_days += 1
        expected_minutes = shift.expected_work_minutes if shift else 480
        if record.status == "HALF_DAY":
            expected_minutes //= 2
        overtime_minutes += max(0, record.worked_minutes - expected_minutes)

    approved_leaves = db.query(LeaveRequest).filter(
        LeaveRequest.employee_id == employee_id,
        LeaveRequest.status == "APPROVED",
        LeaveRequest.start_date <= end,
        LeaveRequest.end_date >= start,
    ).all()
    leave_days = Decimal("0")
    approved_leave_dates: set[date] = set()
    for request in approved_leaves:
        leave_days += _leave_days_for_year(db, employee.state, max(start, request.start_date), min(end, request.end_date), year)
        approved_leave_dates.update(
            _working_dates(db, employee.state, max(start, request.start_date), min(end, request.end_date))
        )
        if request.half_day and request.start_date.year == year and start <= request.start_date <= end:
            leave_days -= Decimal("0.5")
    leave_days += sum(
        (Decimal("1") for record in records
         if record.status == "LEAVE" and record.attendance_date not in approved_leave_dates),
        Decimal("0"),
    )
    workdays = Decimal(len(_working_dates(db, employee.state, start, end)))
    overtime_hours = (Decimal(overtime_minutes) / Decimal(60)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        "employee_id": employee_id, "year": year, "month": month,
        "working_days": workdays, "days_present": days_present,
        "work_from_home_days": wfh_days, "absent_days": absent_days,
        "leave_days": leave_days, "late_days": late_days,
        "overtime_hours": overtime_hours, "missing_checkout_days": missing_checkout,
    }
