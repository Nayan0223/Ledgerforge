import csv
import sqlite3
from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app


client = TestClient(app)


@pytest.fixture
def ledger_files(tmp_path, monkeypatch):
    chart = tmp_path / "chart_of_accounts.csv"
    with chart.open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(["account_code", "account_name", "account_type", "normal_balance", "parent_code", "is_group", "statement", "is_active"])
        for code, name, kind, normal in [
            ("1001", "Bank", "ASSET", "DEBIT"),
            ("1002", "Cash", "ASSET", "DEBIT"),
            ("1100", "Accounts Receivable", "ASSET", "DEBIT"),
            ("2200", "GST Output Payable", "LIABILITY", "CREDIT"),
            ("4001", "Software Services Revenue", "INCOME", "CREDIT"),
            ("4002", "Subscription Revenue", "INCOME", "CREDIT"),
            ("4003", "Consulting Revenue", "INCOME", "CREDIT"),
            ("4004", "Support Revenue", "INCOME", "CREDIT"),
        ]:
            writer.writerow([code, name, kind, normal, "", "N", "Balance Sheet", "Y"])
    monkeypatch.setattr(settings, "ledger_db_path", str(tmp_path / "ledger.db"))
    monkeypatch.setattr(settings, "invoice_data_dir", str(tmp_path))
    yield tmp_path / "ledger.db"


def create_client(client_type="DOMESTIC"):
    response = client.post("/api/v1/clients", json={
        "client_id": f"TEST-{uuid4().hex[:10].upper()}",
        "client_name": f"Test Client {uuid4().hex[:6]}",
        "country": "IN" if client_type == "DOMESTIC" else "US",
        "client_type": client_type,
        "primary_service_line": "4001",
        "payment_terms_days": 30,
    })
    assert response.status_code == 201
    return response.json()


def create_invoice(client_id, price="1000", due_date="2099-12-31", gst_rate=None):
    body = {
        "client_id": client_id,
        "invoice_date": "2026-10-01",
        "due_date": due_date,
        "items": [{"description": "Software services", "quantity": "1", "unit_price": price}],
    }
    if gst_rate is not None:
        body["gst_rate_percent"] = str(gst_rate)
    response = client.post("/api/v1/invoices", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def journal_rows(path):
    if not path.exists():
        return []
    with sqlite3.connect(path) as db:
        return db.execute("SELECT source_type, source_id FROM journal_entries ORDER BY entry_id").fetchall()


def test_invoice_gst_posting_partial_payment_and_final_payment(ledger_files):
    business = create_client()
    invoice = create_invoice(business["client_id"])
    assert invoice["status"] == "DRAFT"
    assert Decimal(invoice["subtotal"]) == Decimal("1000.00")
    assert Decimal(invoice["gst_amount"]) == Decimal("180.00")
    assert Decimal(invoice["total_amount"]) == Decimal("1180.00")

    sent = client.post(f"/api/v1/invoices/{invoice['invoice_id']}/send?as_of=2026-10-30")
    assert sent.status_code == 200
    assert sent.json()["status"] == "SENT"
    assert sent.json()["ledger_entry_id"]
    assert client.post(f"/api/v1/invoices/{invoice['invoice_id']}/send?as_of=2026-10-30").status_code == 409

    first = client.post(
        f"/api/v1/invoices/{invoice['invoice_id']}/payments?as_of=2026-10-30",
        json={"payment_date": "2026-10-20", "amount": "590.00", "payment_mode": "NEFT", "reference_no": "UTR-1"},
    )
    assert first.status_code == 200
    assert first.json()["status"] == "PART_PAID"
    assert Decimal(first.json()["balance_due"]) == Decimal("590.00")

    overpayment = client.post(
        f"/api/v1/invoices/{invoice['invoice_id']}/payments?as_of=2026-10-30",
        json={"payment_date": "2026-10-21", "amount": "590.01", "payment_mode": "NEFT"},
    )
    assert overpayment.status_code == 422

    final = client.post(
        f"/api/v1/invoices/{invoice['invoice_id']}/payments?as_of=2026-10-30",
        json={"payment_date": "2026-10-22", "amount": "590.00", "payment_mode": "RTGS", "reference_no": "UTR-2"},
    )
    assert final.status_code == 200
    assert final.json()["status"] == "PAID"
    assert Decimal(final.json()["balance_due"]) == Decimal("0")
    rows = journal_rows(ledger_files)
    assert len(rows) == 3
    assert [row[0] for row in rows] == ["SALES_INVOICE", "CUSTOMER_PAYMENT", "CUSTOMER_PAYMENT"]


def test_draft_cancellation_does_not_post_and_sent_cancellation_reverses(ledger_files):
    business = create_client()
    draft = create_invoice(business["client_id"])
    canceled_draft = client.post(f"/api/v1/invoices/{draft['invoice_id']}/cancel?as_of=2026-10-30")
    assert canceled_draft.status_code == 200
    assert canceled_draft.json()["status"] == "CANCELLED"
    assert canceled_draft.json()["ledger_entry_id"] is None
    assert journal_rows(ledger_files) == []

    sent_invoice = create_invoice(business["client_id"])
    sent = client.post(f"/api/v1/invoices/{sent_invoice['invoice_id']}/send?as_of=2026-10-30")
    cancelled = client.post(f"/api/v1/invoices/{sent_invoice['invoice_id']}/cancel?as_of=2026-10-30")
    assert sent.status_code == 200
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"
    assert cancelled.json()["cancellation_entry_id"]
    assert len(journal_rows(ledger_files)) == 2
    with sqlite3.connect(ledger_files) as db:
        debit = sum(Decimal(row[0]) for row in db.execute("SELECT debit FROM journal_lines WHERE account_code='1100'"))
        credit = sum(Decimal(row[0]) for row in db.execute("SELECT credit FROM journal_lines WHERE account_code='1100'"))
    assert debit == credit


def test_overdue_and_international_gst_statuses(ledger_files):
    domestic = create_client()
    invoice = create_invoice(domestic["client_id"], due_date="2026-10-29")
    overdue = client.post(f"/api/v1/invoices/{invoice['invoice_id']}/send?as_of=2026-10-30")
    assert overdue.status_code == 200
    assert overdue.json()["status"] == "OVERDUE"

    international = create_client("INTERNATIONAL")
    export_invoice = create_invoice(international["client_id"], gst_rate=None)
    assert Decimal(export_invoice["gst_rate_percent"]) == Decimal("0")
    assert Decimal(export_invoice["gst_amount"]) == Decimal("0")


def test_receivables_list_shows_open_balances_by_client(ledger_files):
    balances = {}
    for price in ["1000", "2000", "3000"]:
        business = create_client()
        invoice = create_invoice(business["client_id"], price=price, gst_rate=0)
        sent = client.post(f"/api/v1/invoices/{invoice['invoice_id']}/send?as_of=2026-10-30")
        assert sent.status_code == 200
        balances[business["client_id"]] = Decimal(price)

    response = client.get("/api/v1/receivables?as_of=2026-10-30")
    assert response.status_code == 200
    by_client = {row["client_id"]: Decimal(row["balance_due"]) for row in response.json()["items"]}
    for client_id, balance in balances.items():
        assert by_client[client_id] == balance
