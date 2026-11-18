import sqlite3
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import re
import unicodedata
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.models import Department, Expense, Vendor
from app.schemas import ExpenseCreate, ExpensePayment, VendorCreate
from app.pagination import page_query


ZERO = Decimal("0.00")
CENT = Decimal("0.01")
CASH_MODES = {"CASH"}


def money(value: Decimal | str | int) -> Decimal:
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def _normalize(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", normalized)


def likely_duplicate(candidate: Expense, existing: Expense) -> bool:
    """Return true for a same-vendor bill reference or a close date/amount/description match."""
    if candidate.expense_id == existing.expense_id or candidate.vendor_id != existing.vendor_id:
        return False
    candidate_ref = _normalize(candidate.bill_reference)
    existing_ref = _normalize(existing.bill_reference)
    if candidate_ref and candidate_ref == existing_ref:
        return True
    return (
        abs((candidate.expense_date - existing.expense_date).days) <= 3
        and money(candidate.total_amount) == money(existing.total_amount)
        and _normalize(candidate.description) == _normalize(existing.description)
    )


def _ledger_connection():
    from verify_ledgerforge import create_journal_entry, create_ledger_tables, load_chart_of_accounts

    db_path = Path(settings.ledger_db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path)
    create_ledger_tables(connection)
    chart_path = Path(settings.invoice_data_dir) / "chart_of_accounts.csv"
    if not chart_path.exists():
        chart_path = Path(settings.payroll_data_dir) / "chart_of_accounts.csv"
    if chart_path.exists():
        load_chart_of_accounts(connection, chart_path.parent)
    elif connection.execute("SELECT COUNT(*) FROM chart_of_accounts").fetchone()[0] == 0:
        connection.close()
        raise FileNotFoundError(f"Chart of accounts was not found at {chart_path}")
    return connection, create_journal_entry


def _existing_entry(db: sqlite3.Connection, source_type: str, source_id: str) -> str | None:
    row = db.execute(
        "SELECT entry_id FROM journal_entries WHERE source_type = ? AND source_id = ?",
        (source_type, source_id),
    ).fetchone()
    return row[0] if row else None


def _account_is_expense(db: sqlite3.Connection, account_code: str) -> bool:
    row = db.execute(
        "SELECT account_type, is_active, is_group FROM chart_of_accounts WHERE account_code = ?",
        (account_code,),
    ).fetchone()
    return bool(row and row[0] == "EXPENSE" and row[1] == "Y" and row[2] != "Y")


def post_bill(expense: Expense) -> str:
    connection, create_journal_entry = _ledger_connection()
    try:
        existing = _existing_entry(connection, "VENDOR_BILL", expense.expense_id)
        if existing:
            return existing
        if not _account_is_expense(connection, expense.category_account):
            raise ValueError(f"Account {expense.category_account} is not an active expense account")
        lines = [{
            "account_code": expense.category_account,
            "debit": expense.amount_excl_gst,
            "credit": ZERO,
            "cost_center_department_id": expense.department_id,
            "line_description": f"{expense.description} - {expense.bill_reference}",
        }]
        if expense.gst_amount > ZERO:
            lines.append({
                "account_code": "1200", "debit": expense.gst_amount, "credit": ZERO,
                "cost_center_department_id": expense.department_id,
                "line_description": f"Input GST - {expense.bill_reference}",
            })
        lines.append({
            "account_code": "2001", "debit": ZERO, "credit": expense.total_amount,
            "cost_center_department_id": expense.department_id,
            "line_description": f"Accounts payable - {expense.bill_reference}",
        })
        return create_journal_entry(
            connection, lines, expense.expense_date.isoformat(),
            f"Vendor bill {expense.bill_reference}", "VENDOR_BILL", expense.expense_id,
            created_by=expense.submitted_by,
        )
    finally:
        connection.close()


def post_expense_payment(expense: Expense, paid_date: date, payment_mode: str) -> str:
    connection, create_journal_entry = _ledger_connection()
    try:
        existing = _existing_entry(connection, "VENDOR_PAYMENT", expense.expense_id)
        if existing:
            return existing
        return create_journal_entry(
            connection,
            [
                {
                    "account_code": "2001", "debit": expense.total_amount, "credit": ZERO,
                    "cost_center_department_id": expense.department_id,
                    "line_description": f"Payable cleared - {expense.bill_reference}",
                },
                {
                    "account_code": "1002" if payment_mode in CASH_MODES else "1001",
                    "debit": ZERO, "credit": expense.total_amount,
                    "cost_center_department_id": expense.department_id,
                    "line_description": f"Vendor payment - {expense.bill_reference}",
                },
            ],
            paid_date.isoformat(), f"Payment for vendor bill {expense.bill_reference}",
            "VENDOR_PAYMENT", expense.expense_id, created_by=expense.approved_by or expense.submitted_by,
        )
    finally:
        connection.close()


def create_vendor(db: Session, data: VendorCreate) -> Vendor:
    if db.get(Vendor, data.vendor_id):
        raise HTTPException(status_code=409, detail="Vendor ID already exists")
    vendor = Vendor(**data.model_dump())
    db.add(vendor)
    db.commit()
    db.refresh(vendor)
    return vendor


def list_vendors(db: Session, page: int = 1, size: int = 50) -> dict:
    return page_query(db.query(Vendor).order_by(Vendor.vendor_name), page, size)


def get_vendor(db: Session, vendor_id: str) -> Vendor:
    vendor = db.get(Vendor, vendor_id)
    if vendor is None:
        raise HTTPException(status_code=404, detail="Vendor not found")
    return vendor


def create_expense(db: Session, data: ExpenseCreate) -> Expense:
    vendor = get_vendor(db, data.vendor_id)
    if not vendor.is_active:
        raise HTTPException(status_code=422, detail="Cannot submit a bill for an inactive vendor")
    if data.department_id and db.get(Department, data.department_id) is None:
        raise HTTPException(status_code=422, detail="Department not found")
    due_date = data.due_date or data.expense_date + timedelta(days=vendor.payment_terms_days)
    if due_date < data.expense_date:
        raise HTTPException(status_code=422, detail="Due date cannot be before the bill date")
    amount = money(data.amount_excl_gst)
    gst = money(amount * data.gst_rate_percent / Decimal("100"))
    expense = Expense(
        expense_id=f"EXP-{uuid4().hex[:16].upper()}",
        expense_date=data.expense_date,
        vendor_id=vendor.vendor_id,
        bill_reference=data.bill_reference.strip(),
        description=data.description.strip(),
        department_id=data.department_id,
        category_account=data.category_account or vendor.primary_expense_account,
        amount_excl_gst=amount,
        gst_rate_percent=data.gst_rate_percent,
        gst_amount=gst,
        total_amount=money(amount + gst),
        due_date=due_date,
        status="SUBMITTED",
        submitted_by=data.submitted_by,
    )
    if db.query(Expense).filter_by(vendor_id=expense.vendor_id, bill_reference=expense.bill_reference).first():
        raise HTTPException(status_code=409, detail="This vendor bill reference already exists")
    db.add(expense)
    db.commit()
    db.refresh(expense)
    return expense


def list_expenses(db: Session, status_filter: str | None = None, vendor_id: str | None = None, page: int = 1, size: int = 20) -> dict:
    query = db.query(Expense).options(joinedload(Expense.vendor))
    if status_filter:
        query = query.filter(Expense.status == status_filter)
    if vendor_id:
        query = query.filter(Expense.vendor_id == vendor_id)
    return page_query(query.order_by(Expense.expense_date.desc(), Expense.bill_reference), page, size)


def get_expense(db: Session, expense_id: str) -> Expense:
    expense = db.query(Expense).options(joinedload(Expense.vendor)).filter_by(expense_id=expense_id).first()
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense bill not found")
    return expense


def approve_expense(db: Session, expense_id: str, approved_by: str) -> Expense:
    expense = get_expense(db, expense_id)
    if expense.status != "SUBMITTED":
        raise HTTPException(status_code=409, detail="Only a submitted bill can be approved")
    if _normalize(expense.submitted_by) == _normalize(approved_by):
        raise HTTPException(status_code=422, detail="The bill submitter cannot approve the same bill")
    try:
        expense.approved_by = approved_by.strip()
        expense.ledger_entry_id = post_bill(expense)
        expense.status = "APPROVED"
        db.commit()
    except Exception:
        db.rollback()
        raise
    return get_expense(db, expense_id)


def pay_expense(db: Session, expense_id: str, data: ExpensePayment) -> Expense:
    expense = get_expense(db, expense_id)
    if expense.status != "APPROVED":
        raise HTTPException(status_code=409, detail="A bill must be approved before it can be paid")
    if data.paid_date < expense.expense_date:
        raise HTTPException(status_code=422, detail="Payment date cannot be before the bill date")
    try:
        expense.payment_ledger_entry_id = post_expense_payment(expense, data.paid_date, data.payment_mode)
        expense.paid_date = data.paid_date
        expense.payment_mode = data.payment_mode
        expense.status = "PAID"
        db.commit()
    except Exception:
        db.rollback()
        raise
    return get_expense(db, expense_id)


def find_likely_duplicates(db: Session) -> list[dict]:
    bills = db.query(Expense).order_by(Expense.vendor_id, Expense.expense_date, Expense.expense_id).all()
    pairs = []
    for index, bill in enumerate(bills):
        for existing in bills[:index]:
            if likely_duplicate(bill, existing):
                pairs.append({"expense_id": bill.expense_id, "possible_duplicate_of": existing.expense_id,
                              "vendor_id": bill.vendor_id, "bill_reference": bill.bill_reference,
                              "possible_duplicate_reference": existing.bill_reference})
    return pairs


def vendor_spend_report(db: Session) -> list[dict]:
    totals: dict[tuple[str, str], dict[str, Decimal]] = defaultdict(
        lambda: {"amount_excl_gst": ZERO, "gst_amount": ZERO, "total_amount": ZERO}
    )
    for bill in db.query(Expense).filter(Expense.status.in_(["APPROVED", "PAID"])).all():
        key = (bill.expense_date.strftime("%Y-%m"), bill.vendor_id)
        totals[key]["amount_excl_gst"] += bill.amount_excl_gst
        totals[key]["gst_amount"] += bill.gst_amount
        totals[key]["total_amount"] += bill.total_amount
    vendors = {vendor.vendor_id: vendor.vendor_name for vendor in db.query(Vendor).all()}
    return [
        {"month": month, "vendor_id": vendor_id, "vendor_name": vendors[vendor_id],
         **{key: money(value) for key, value in amounts.items()}}
        for (month, vendor_id), amounts in sorted(totals.items())
    ]


def monthly_csv_comparison(db: Session) -> list[dict]:
    csv_totals: dict[str, Decimal] = defaultdict(lambda: ZERO)
    csv_path = Path(settings.invoice_data_dir) / "expenses.csv"
    if not csv_path.exists():
        return []
    import csv
    with csv_path.open(newline="", encoding="utf-8-sig") as source:
        for row in csv.DictReader(source):
            csv_totals[row["expense_date"][:7]] += money(row["total_amount"])
    db_totals: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for bill in db.query(Expense).filter(Expense.status.in_(["APPROVED", "PAID"])).all():
        db_totals[bill.expense_date.strftime("%Y-%m")] += bill.total_amount
    return [
        {"month": month, "csv_total": money(csv_totals[month]),
         "ledgerforge_total": money(db_totals[month]),
         "difference": money(db_totals[month] - csv_totals[month]),
         "matches": money(db_totals[month]) == money(csv_totals[month])}
        for month in sorted(set(csv_totals) | set(db_totals))
    ]
