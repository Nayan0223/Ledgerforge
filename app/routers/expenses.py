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
    PageOut,
)
from app.services import expense_service
from app.pagination import page_values


router = APIRouter(tags=["spending"])


@router.post("/vendors", response_model=VendorOut, status_code=status.HTTP_201_CREATED)
def create_vendor(data: VendorCreate, db: Session = Depends(get_db)):
    return expense_service.create_vendor(db, data)


@router.get("/vendors", response_model=PageOut[VendorOut])
def list_vendors(page: int = Query(1, ge=1), size: int = Query(50, ge=1, le=100), db: Session = Depends(get_db)):
    return expense_service.list_vendors(db, page, size)


@router.post("/expenses", response_model=ExpenseOut, status_code=status.HTTP_201_CREATED)
def create_expense(data: ExpenseCreate, db: Session = Depends(get_db)):
    return expense_service.create_expense(db, data)


@router.get("/expenses", response_model=PageOut[ExpenseOut])
def list_expenses(
    status_filter: str | None = Query(None, alias="status", pattern="^(SUBMITTED|APPROVED|PAID)$"),
    vendor_id: str | None = Query(None),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return expense_service.list_expenses(db, status_filter, vendor_id, page, size)


@router.get("/expenses/duplicates", response_model=PageOut[dict])
def likely_duplicate_expenses(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return page_values(expense_service.find_likely_duplicates(db), page, size)


@router.get("/expenses/monthly-comparison", response_model=PageOut[MonthlySpendComparisonOut])
def monthly_comparison(page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    return page_values(expense_service.monthly_csv_comparison(db), page, size)


@router.get("/expenses/vendor-spend", response_model=PageOut[VendorSpendOut])
def vendor_spend(page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    return page_values(expense_service.vendor_spend_report(db), page, size)


@router.post("/expenses/{expense_id}/approve", response_model=ExpenseOut)
def approve_expense(expense_id: str, data: ExpenseApprove, db: Session = Depends(get_db)):
    return expense_service.approve_expense(db, expense_id, data.approved_by)


@router.post("/expenses/{expense_id}/pay", response_model=ExpenseOut)
def pay_expense(expense_id: str, data: ExpensePayment, db: Session = Depends(get_db)):
    return expense_service.pay_expense(db, expense_id, data)
