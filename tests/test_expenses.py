import csv
import sqlite3
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.config import settings
from app.database import Base, SessionLocal
from app.main import app
from app.models import Expense, Vendor
from app.services.expense_service import monthly_csv_comparison
from scripts.load_all import load_departments, load_expenses, load_vendors


client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_test_api_rows():
    def clean():
        with SessionLocal() as db:
            vendor_ids = [row[0] for row in db.query(Vendor.vendor_id).filter(Vendor.vendor_name.like("Test Vendor %")).all()]
            if vendor_ids:
                db.query(Expense).filter(Expense.vendor_id.in_(vendor_ids)).delete(synchronize_session=False)
                db.query(Vendor).filter(Vendor.vendor_id.in_(vendor_ids)).delete(synchronize_session=False)
                db.commit()
    clean()
    yield
    clean()


@pytest.fixture
def expense_ledger(tmp_path, monkeypatch):
    chart = tmp_path / "chart_of_accounts.csv"
    with chart.open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(["account_code", "account_name", "account_type", "normal_balance", "parent_code", "is_group", "statement", "is_active"])
        for code, name, kind, normal in [
            ("1001", "Bank", "ASSET", "DEBIT"),
            ("1002", "Cash", "ASSET", "DEBIT"),
            ("1200", "GST Input Credit", "ASSET", "DEBIT"),
            ("2001", "Accounts Payable", "LIABILITY", "CREDIT"),
            ("5101", "Office Rent", "EXPENSE", "DEBIT"),
        ]:
            writer.writerow([code, name, kind, normal, "", "N", "Balance Sheet", "Y"])
    monkeypatch.setattr(settings, "ledger_db_path", str(tmp_path / "ledger.db"))
    monkeypatch.setattr(settings, "invoice_data_dir", str(tmp_path))
    return tmp_path / "ledger.db"


def create_vendor():
    vendor_id = f"V-{uuid4().hex[:10].upper()}"
    response = client.post("/api/v1/vendors", json={
        "vendor_id": vendor_id,
        "vendor_name": f"Test Vendor {vendor_id}",
        "primary_expense_account": "5101",
        "payment_terms_days": 30,
    })
    assert response.status_code == 201, response.text
    return vendor_id


def create_bill(vendor_id, reference=None, submitter="EMP-1"):
    response = client.post("/api/v1/expenses", json={
        "expense_date": "2026-10-01",
        "vendor_id": vendor_id,
        "bill_reference": reference or f"BILL-{uuid4().hex[:8]}",
        "description": "Office rent",
        "amount_excl_gst": "1000.00",
        "gst_rate_percent": "18",
        "submitted_by": submitter,
    })
    assert response.status_code == 201, response.text
    return response.json()


def test_bill_requires_separate_approval_and_payment_clears_only_payable(expense_ledger):
    vendor_id = create_vendor()
    bill = create_bill(vendor_id)
    assert bill["status"] == "SUBMITTED"
    assert bill["total_amount"] == "1180.00"

    early_payment = client.post(f"/api/v1/expenses/{bill['expense_id']}/pay", json={
        "paid_date": "2026-10-05", "payment_mode": "NEFT",
    })
    assert early_payment.status_code == 409

    self_approval = client.post(f"/api/v1/expenses/{bill['expense_id']}/approve", json={"approved_by": "EMP-1"})
    assert self_approval.status_code == 422

    approved = client.post(f"/api/v1/expenses/{bill['expense_id']}/approve", json={"approved_by": "EMP-2"})
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "APPROVED"
    assert approved.json()["ledger_entry_id"]

    paid = client.post(f"/api/v1/expenses/{bill['expense_id']}/pay", json={
        "paid_date": "2026-10-05", "payment_mode": "NEFT",
    })
    assert paid.status_code == 200, paid.text
    assert paid.json()["status"] == "PAID"
    assert paid.json()["payment_ledger_entry_id"]

    with sqlite3.connect(expense_ledger) as ledger:
        expense_debit = ledger.execute(
            "SELECT SUM(l.debit) FROM journal_lines l JOIN journal_entries e ON e.entry_id=l.entry_id WHERE l.account_code='5101' AND e.source_id=?",
            (bill["expense_id"],),
        ).fetchone()[0]
        payable_lines = ledger.execute(
            "SELECT e.source_type, l.debit, l.credit FROM journal_lines l JOIN journal_entries e ON e.entry_id=l.entry_id WHERE l.account_code='2001' AND e.source_id=? ORDER BY e.source_type",
            (bill["expense_id"],),
        ).fetchall()
    assert Decimal(str(expense_debit)) == Decimal("1000.00")
    assert [
        (row[0], Decimal(str(row[1])), Decimal(str(row[2]))) for row in payable_lines
    ] == [
        ("VENDOR_BILL", Decimal("0"), Decimal("1180")),
        ("VENDOR_PAYMENT", Decimal("1180"), Decimal("0")),
    ]


def test_likely_duplicate_detector_flags_matching_vendor_date_amount_and_description(expense_ledger):
    vendor_id = create_vendor()
    first = create_bill(vendor_id, "BILL-ORIGINAL")
    second = create_bill(vendor_id, "INV-OTHER-REF")

    response = client.get("/api/v1/expenses/duplicates")
    assert response.status_code == 200
    expected = {first["expense_id"], second["expense_id"]}
    assert any(
        {row["expense_id"], row["possible_duplicate_of"]} == expected
        for row in response.json()["items"]
    )


def test_csv_loader_and_monthly_comparison_reconcile_all_source_bills(monkeypatch):
    data_dir = Path(__file__).resolve().parents[1] / "data" / "csv"
    monkeypatch.setattr(settings, "invoice_data_dir", str(data_dir))
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        assert load_departments(data_dir / "departments.csv", db) == 11
        assert load_vendors(data_dir / "vendors.csv", db) == 30
        assert load_expenses(data_dir / "expenses.csv", db) == 501
        db.commit()

        assert db.query(Vendor).count() == 30
        assert db.query(Expense).count() == 501
        assert db.query(Expense).filter_by(status="APPROVED").count() == 23
        assert db.query(Expense).filter_by(status="PAID").count() == 478
        comparison = monthly_csv_comparison(db)
        assert len(comparison) == 18
        assert all(row["matches"] and row["difference"] == Decimal("0.00") for row in comparison)
    engine.dispose()
