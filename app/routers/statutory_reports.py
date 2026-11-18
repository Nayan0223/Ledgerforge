import calendar
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import PayrollRun
from app.schemas import StatutoryEmployeeRow, StatutoryReportOut, StatutoryTotals
from app.security import Principal, require_roles
from app.pagination import page_values


router = APIRouter(prefix="/statutory-reports", tags=["statutory reports"])
ZERO = Decimal("0.00")


@router.get("", response_model=StatutoryReportOut)
def monthly_statutory_report(
    period: str = Query(..., min_length=7, max_length=7, pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    _principal: Principal = Depends(require_roles("admin", "hr")),
):
    year, month = (int(part) for part in period.split("-"))
    first_day = date(year, month, 1)
    last_day = date(year, month, calendar.monthrange(year, month)[1])
    run = (
        db.query(PayrollRun)
        .options(joinedload(PayrollRun.items))
        .filter(
            PayrollRun.period_start == first_day,
            PayrollRun.period_end == last_day,
            PayrollRun.status.in_(("PROCESSED", "APPROVED", "PAID")),
        )
        .first()
    )
    if run is None:
        raise HTTPException(status_code=404, detail=f"No processed payroll run found for {period}")

    employee_rows = []
    total_values = {key: ZERO for key in (
        "pf_employee", "pf_employer", "pf_total", "esi_employee", "esi_employer", "esi_total", "tds",
    )}
    for item in run.items:
        values = {
            "pf_employee": item.pf_employee,
            "pf_employer": item.pf_employer,
            "pf_total": item.pf_employee + item.pf_employer,
            "esi_employee": item.esi_employee,
            "esi_employer": item.esi_employer,
            "esi_total": item.esi_employee + item.esi_employer,
            "tds": item.tds,
        }
        for key, value in values.items():
            total_values[key] += value
        employee_rows.append(StatutoryEmployeeRow(employee_id=item.employee_id, **values))

    paginated_employees = page_values(employee_rows, page, size)
    return StatutoryReportOut(
        period=period,
        run_id=run.run_id,
        run_status=run.status,
        employees=paginated_employees["items"],
        employees_total=paginated_employees["total"],
        page=paginated_employees["page"],
        size=paginated_employees["size"],
        pages=paginated_employees["pages"],
        totals=StatutoryTotals(**total_values),
    )
