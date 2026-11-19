from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Department, PayrollRun, PayrollRunItem
from app.schemas import (
    PayrollRunApprove,
    PayrollRunCreate,
    PayrollRunOut,
    PayrollRunPay,
    PayrollRunReverse,
    PageOut,
)
from app.services import payroll_service


router = APIRouter(prefix="/payroll-runs", tags=["payroll accounting"])


@router.post("", response_model=PayrollRunOut, status_code=status.HTTP_201_CREATED)
def create_payroll_run(data: PayrollRunCreate, db: Session = Depends(get_db)):
    return payroll_service.create_run(db, data)


@router.get("", response_model=PageOut[PayrollRunOut])
def list_payroll_runs(page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    return payroll_service.list_runs(db, page, size)


@router.get("/reconciliation")
def payroll_check2(db: Session = Depends(get_db)):
    return payroll_service.check2_reconciliation(db)


@router.get(
    "/{run_id}/department-summary",
    summary="Summarize payroll by department",
    description="Returns employee count and gross, deduction, and net totals by department for one payroll run.",
    responses={200: {"content": {"application/json": {"example": {
        "run_id": "PR-2025-04",
        "period_start": "2025-04-01",
        "period_end": "2025-04-30",
        "status": "PAID",
        "departments": [{
            "department_id": "D01",
            "department_name": "Engineering",
            "employee_count": 42,
            "gross_pay": "1234567.89",
            "total_deductions": "234567.89",
            "net_pay": "1000000.00",
        }],
        "totals": {
            "employee_count": 42,
            "gross_pay": "1234567.89",
            "total_deductions": "234567.89",
            "net_pay": "1000000.00",
        },
    }}}}},
)
def payroll_department_summary(run_id: str, db: Session = Depends(get_db)):
    run = db.get(PayrollRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Payroll run not found")

    grouped = db.query(
        PayrollRunItem.department_id,
        Department.department_name,
        func.count(PayrollRunItem.payroll_item_id),
        func.sum(PayrollRunItem.gross_pay),
        func.sum(PayrollRunItem.total_deductions),
        func.sum(PayrollRunItem.net_pay),
    ).outerjoin(
        Department, Department.department_id == PayrollRunItem.department_id
    ).filter(
        PayrollRunItem.run_id == run_id
    ).group_by(
        PayrollRunItem.department_id, Department.department_name
    ).order_by(
        PayrollRunItem.department_id
    ).all()

    departments = []
    for department_id, department_name, count, gross, deductions, net in grouped:
        departments.append({
            "department_id": department_id,
            "department_name": department_name or "Unknown department",
            "employee_count": count,
            "gross_pay": format(Decimal(gross or 0), ".2f"),
            "total_deductions": format(Decimal(deductions or 0), ".2f"),
            "net_pay": format(Decimal(net or 0), ".2f"),
        })

    totals = {
        "employee_count": sum(row["employee_count"] for row in departments),
        "gross_pay": format(sum((Decimal(row["gross_pay"]) for row in departments), Decimal("0")), ".2f"),
        "total_deductions": format(sum((Decimal(row["total_deductions"]) for row in departments), Decimal("0")), ".2f"),
        "net_pay": format(sum((Decimal(row["net_pay"]) for row in departments), Decimal("0")), ".2f"),
    }
    return {
        "run_id": run.run_id,
        "period_start": run.period_start,
        "period_end": run.period_end,
        "status": run.status,
        "departments": departments,
        "totals": totals,
    }


@router.get("/{run_id}", response_model=PayrollRunOut)
def get_payroll_run(run_id: str, db: Session = Depends(get_db)):
    return payroll_service.get_run(db, run_id)


@router.post("/{run_id}/process", response_model=PayrollRunOut)
def process_payroll_run(run_id: str, db: Session = Depends(get_db)):
    return payroll_service.process_run(db, run_id)


@router.post("/{run_id}/approve", response_model=PayrollRunOut)
def approve_payroll_run(run_id: str, data: PayrollRunApprove, db: Session = Depends(get_db)):
    return payroll_service.approve_run(db, run_id, data.approved_by)


@router.post("/{run_id}/pay", response_model=PayrollRunOut)
def mark_payroll_run_paid(run_id: str, data: PayrollRunPay, db: Session = Depends(get_db)):
    return payroll_service.pay_run(db, run_id, data.paid_at)


@router.post("/{run_id}/reverse", response_model=PayrollRunOut)
def reverse_payroll_run(run_id: str, data: PayrollRunReverse, db: Session = Depends(get_db)):
    return payroll_service.reverse_run(db, run_id, data.reversal_date, data.reason)
