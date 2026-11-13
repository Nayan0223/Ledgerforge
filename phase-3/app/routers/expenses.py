from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import (
    ExpenseApprove,
    ExpenseCreate,
    ExpenseOut,
    ExpensePayment,
    MonthlySpendComparisonOut,
    VendorCreate,
    VendorOut,
    VendorSpendOut,
)
from app.services import expense_service


router = APIRouter(tags=["spending"])


@router.post("/vendors", response_model=VendorOut, status_code=status.HTTP_201_CREATED)
def create_vendor(data: VendorCreate, db: Session = Depends(get_db)):
    return expense_service.create_vendor(db, data)


@router.get("/vendors", response_model=list[VendorOut])
def list_vendors(db: Session = Depends(get_db)):
    return expense_service.list_vendors(db)


@router.post("/expenses", response_model=ExpenseOut, status_code=status.HTTP_201_CREATED)
def create_expense(data: ExpenseCreate, db: Session = Depends(get_db)):
    return expense_service.create_expense(db, data)


@router.get("/expenses", response_model=list[ExpenseOut])
def list_expenses(
    status_filter: str | None = Query(None, alias="status", pattern="^(SUBMITTED|APPROVED|PAID)$"),
    vendor_id: str | None = Query(None),
    db: Session = Depends(get_db),
):
    return expense_service.list_expenses(db, status_filter, vendor_id)


@router.get("/expenses/duplicates")
def likely_duplicate_expenses(db: Session = Depends(get_db)):
    return expense_service.find_likely_duplicates(db)


@router.get("/expenses/monthly-comparison", response_model=list[MonthlySpendComparisonOut])
def monthly_comparison(db: Session = Depends(get_db)):
    return expense_service.monthly_csv_comparison(db)


@router.get("/expenses/vendor-spend", response_model=list[VendorSpendOut])
def vendor_spend(db: Session = Depends(get_db)):
    return expense_service.vendor_spend_report(db)


@router.post("/expenses/{expense_id}/approve", response_model=ExpenseOut)
def approve_expense(expense_id: str, data: ExpenseApprove, db: Session = Depends(get_db)):
    return expense_service.approve_expense(db, expense_id, data.approved_by)


@router.post("/expenses/{expense_id}/pay", response_model=ExpenseOut)
def pay_expense(expense_id: str, data: ExpensePayment, db: Session = Depends(get_db)):
    return expense_service.pay_expense(db, expense_id, data)
