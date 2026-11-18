from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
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
