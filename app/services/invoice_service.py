import sqlite3
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import case
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.models import Client, Invoice, InvoiceItem, InvoicePayment
from app.schemas import ClientCreate, InvoiceCreate, InvoicePaymentCreate
from app.pagination import page_query


ZERO = Decimal("0.00")
CENT = Decimal("0.01")
REVENUE_ACCOUNTS = {"4001", "4002", "4003", "4004"}


def money(value: Decimal | str | int) -> Decimal:
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def invoice_status(invoice: Invoice, as_of: date) -> str:
    if invoice.status in {"DRAFT", "CANCELLED"}:
        return invoice.status
    if invoice.balance_due <= ZERO:
        return "PAID"
    if invoice.due_date < as_of:
        return "OVERDUE"
    if invoice.amount_paid > ZERO:
        return "PART_PAID"
    return "SENT"


def _ledger_functions():
    from verify_ledgerforge import (
        create_journal_entry,
        create_ledger_tables,
        load_chart_of_accounts,
        reverse_journal_entry,
    )

    return create_journal_entry, create_ledger_tables, load_chart_of_accounts, reverse_journal_entry


def _ledger_connection():
    create_journal_entry, create_ledger_tables, load_chart_of_accounts, reverse_journal_entry = _ledger_functions()
    db_path = Path(settings.ledger_db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path)
    create_ledger_tables(connection)
    chart_path = Path(settings.invoice_data_dir) / "chart_of_accounts.csv"
    if not chart_path.exists():
        chart_path = Path(settings.payroll_data_dir) / "chart_of_accounts.csv"
    if chart_path.exists():
        load_chart_of_accounts(connection, chart_path.parent)
    else:
        account_count = connection.execute("SELECT COUNT(*) FROM chart_of_accounts").fetchone()[0]
        if account_count == 0:
            connection.close()
            raise FileNotFoundError(f"Chart of accounts was not found at {chart_path}")
    return connection, create_journal_entry, reverse_journal_entry


def _existing_entry(db: sqlite3.Connection, source_type: str, source_id: str) -> str | None:
    row = db.execute(
        "SELECT entry_id FROM journal_entries WHERE source_type = ? AND source_id = ?",
        (source_type, source_id),
    ).fetchone()
    return row[0] if row else None


def _invoice_lines(invoice: Invoice) -> list[dict]:
    revenue_totals: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for item in invoice.items:
        if item.revenue_account not in REVENUE_ACCOUNTS:
            raise ValueError(f"Revenue account {item.revenue_account} is not an invoice income account")
        revenue_totals[item.revenue_account] += money(item.amount)
    if not revenue_totals or sum(revenue_totals.values(), ZERO) != money(invoice.subtotal):
        raise ValueError("Invoice item totals must equal the invoice subtotal")
    lines = [{
        "account_code": "1100",
        "debit": invoice.total_amount,
        "credit": ZERO,
        "line_description": f"Accounts receivable - {invoice.invoice_number}",
    }]
    lines.extend({
        "account_code": account,
        "debit": ZERO,
        "credit": total,
        "line_description": f"Invoice revenue - {invoice.invoice_number}",
    } for account, total in sorted(revenue_totals.items()) if total > ZERO)
    if invoice.gst_amount > ZERO:
        lines.append({
            "account_code": "2200",
            "debit": ZERO,
            "credit": invoice.gst_amount,
            "line_description": f"Output GST - {invoice.invoice_number}",
        })
    return lines


def post_invoice(invoice: Invoice) -> str:
    connection, create_journal_entry, _ = _ledger_connection()
    try:
        existing = _existing_entry(connection, "SALES_INVOICE", invoice.invoice_id)
        if existing:
            return existing
        return create_journal_entry(
            connection,
            _invoice_lines(invoice),
            invoice.invoice_date.isoformat(),
            f"Sales invoice {invoice.invoice_number}",
            "SALES_INVOICE",
            invoice.invoice_id,
            created_by=invoice.created_by,
        )
    finally:
        connection.close()


def post_payment(payment: InvoicePayment, invoice: Invoice) -> str:
    connection, create_journal_entry, _ = _ledger_connection()
    try:
        existing = _existing_entry(connection, "CUSTOMER_PAYMENT", payment.payment_id)
        if existing:
            return existing
        bank_account = "1002" if payment.payment_mode == "CASH" else "1001"
        return create_journal_entry(
            connection,
            [
                {
                    "account_code": bank_account,
                    "debit": payment.amount,
                    "credit": ZERO,
                    "line_description": f"Customer receipt - {invoice.invoice_number}",
                },
                {
                    "account_code": "1100",
                    "debit": ZERO,
                    "credit": payment.amount,
                    "line_description": f"Receivable settled - {invoice.invoice_number}",
                },
            ],
            payment.payment_date.isoformat(),
            f"Payment {payment.payment_id} for {invoice.invoice_number}",
            "CUSTOMER_PAYMENT",
            payment.payment_id,
            created_by=payment.received_by,
        )
    finally:
        connection.close()


def create_client(db: Session, data: ClientCreate) -> Client:
    client_id = data.client_id or f"CL-{uuid4().hex[:12].upper()}"
    if db.get(Client, client_id):
        raise HTTPException(status_code=409, detail="Client ID already exists")
    client = Client(**data.model_dump(exclude={"client_id"}), client_id=client_id)
    db.add(client)
    db.commit()
    db.refresh(client)
    return client


def list_clients(db: Session, page: int = 1, size: int = 50) -> dict:
    return page_query(db.query(Client).order_by(Client.client_name), page, size)


def get_client(db: Session, client_id: str) -> Client:
    client = db.get(Client, client_id)
    if client is None:
        raise HTTPException(status_code=404, detail="Client not found")
    return client


def create_invoice(db: Session, data: InvoiceCreate, as_of: date | None = None) -> Invoice:
    client = get_client(db, data.client_id)
    if not client.is_active:
        raise HTTPException(status_code=422, detail="Cannot invoice an inactive client")
    if data.due_date is not None and data.due_date < data.invoice_date:
        raise HTTPException(status_code=422, detail="Due date cannot be before invoice date")
    due_date = data.due_date or data.invoice_date + timedelta(days=client.payment_terms_days)
    gst_rate = data.gst_rate_percent
    if gst_rate is None:
        gst_rate = Decimal("0") if client.client_type == "INTERNATIONAL" else Decimal("18")
    invoice_id = f"INV-{uuid4().hex[:16].upper()}"
    invoice_number = f"INV-{data.invoice_date.year}-{uuid4().hex[:8].upper()}"
    item_rows = []
    subtotal = ZERO
    for line_no, item in enumerate(data.items, start=1):
        amount = money(item.quantity * item.unit_price)
        revenue_account = item.revenue_account or client.primary_service_line
        if revenue_account not in REVENUE_ACCOUNTS:
            raise HTTPException(status_code=422, detail=f"Revenue account {revenue_account} is not supported")
        subtotal += amount
        item_rows.append(InvoiceItem(
            invoice_item_id=f"II-{uuid4().hex[:16].upper()}",
            line_no=line_no,
            description=item.description.strip(),
            quantity=item.quantity,
            unit_price=item.unit_price,
            amount=amount,
            revenue_account=revenue_account,
        ))
    subtotal = money(subtotal)
    if subtotal <= ZERO:
        raise HTTPException(status_code=422, detail="Invoice subtotal must be greater than zero")
    gst_amount = money(subtotal * gst_rate / Decimal("100"))
    total = money(subtotal + gst_amount)
    invoice = Invoice(
        invoice_id=invoice_id,
        invoice_number=invoice_number,
        client_id=client.client_id,
        invoice_date=data.invoice_date,
        due_date=due_date,
        service_line_account=item_rows[0].revenue_account,
        currency="INR",
        subtotal=subtotal,
        gst_rate_percent=gst_rate,
        gst_amount=gst_amount,
        total_amount=total,
        amount_paid=ZERO,
        balance_due=total,
        status="DRAFT",
        po_number=data.po_number,
        carried_in_from_prior_period=False,
        created_by="LEDGERFORGE",
        items=item_rows,
    )
    db.add(invoice)
    db.commit()
    return db.query(Invoice).options(joinedload(Invoice.items), joinedload(Invoice.payments)).filter_by(invoice_id=invoice_id).one()


def get_invoice(db: Session, invoice_id: str, as_of: date | None = None) -> Invoice:
    invoice = db.query(Invoice).options(joinedload(Invoice.items), joinedload(Invoice.payments)).filter_by(invoice_id=invoice_id).first()
    if invoice is None:
        raise HTTPException(status_code=404, detail="Invoice not found")
    updated_status = invoice_status(invoice, as_of or date.today())
    if updated_status != invoice.status:
        invoice.status = updated_status
        db.commit()
    return invoice


def list_invoices(
    db: Session, client_id: str | None, status_filter: str | None, as_of: date | None = None,
    page: int = 1, size: int = 20,
) -> dict:
    query = db.query(Invoice).options(joinedload(Invoice.items), joinedload(Invoice.payments))
    if client_id:
        query = query.filter(Invoice.client_id == client_id)
    today = as_of or date.today()
    if status_filter:
        computed_status = case(
            (Invoice.status.in_(("DRAFT", "CANCELLED")), Invoice.status),
            (Invoice.balance_due <= ZERO, "PAID"),
            (Invoice.due_date < today, "OVERDUE"),
            (Invoice.amount_paid > ZERO, "PART_PAID"),
            else_="SENT",
        )
        query = query.filter(computed_status == status_filter)
    result = page_query(query.order_by(Invoice.invoice_date.desc(), Invoice.invoice_number), page, size)
    invoices = result["items"]
    changed = False
    for invoice in invoices:
        updated_status = invoice_status(invoice, today)
        if updated_status != invoice.status:
            invoice.status = updated_status
            changed = True
    if changed:
        db.commit()
    return result


def send_invoice(db: Session, invoice_id: str, as_of: date | None = None) -> Invoice:
    invoice = get_invoice(db, invoice_id, as_of)
    if invoice.status != "DRAFT":
        raise HTTPException(status_code=409, detail="Only a draft invoice can be sent")
    if invoice.total_amount <= ZERO:
        raise HTTPException(status_code=422, detail="Invoice total must be greater than zero")
    try:
        invoice.ledger_entry_id = post_invoice(invoice)
        invoice.status = "SENT"
        invoice.status = invoice_status(invoice, as_of or date.today())
        db.commit()
    except Exception:
        db.rollback()
        raise
    return get_invoice(db, invoice_id, as_of)


def receive_payment(db: Session, invoice_id: str, data: InvoicePaymentCreate, as_of: date | None = None) -> Invoice:
    invoice = get_invoice(db, invoice_id, as_of)
    if invoice.status not in {"SENT", "PART_PAID", "OVERDUE"}:
        raise HTTPException(status_code=409, detail="Payments require a sent invoice with an open balance")
    if data.payment_date < invoice.invoice_date:
        raise HTTPException(status_code=422, detail="Payment date cannot be before the invoice date")
    payment_amount = money(data.amount)
    if payment_amount > money(invoice.balance_due):
        raise HTTPException(status_code=422, detail="Payment exceeds the open invoice balance")
    payment = InvoicePayment(
        payment_id=f"PAY-{uuid4().hex[:16].upper()}",
        invoice_id=invoice.invoice_id,
        payment_date=data.payment_date,
        amount=payment_amount,
        payment_mode=data.payment_mode,
        reference_no=data.reference_no,
        received_by=data.received_by,
    )
    try:
        payment.ledger_entry_id = post_payment(payment, invoice)
        invoice.amount_paid = money(invoice.amount_paid + payment_amount)
        invoice.balance_due = money(invoice.total_amount - invoice.amount_paid)
        invoice.last_payment_date = data.payment_date
        invoice.status = invoice_status(invoice, as_of or date.today())
        db.add(payment)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return get_invoice(db, invoice_id, as_of)


def cancel_invoice(db: Session, invoice_id: str, as_of: date | None = None) -> Invoice:
    invoice = get_invoice(db, invoice_id, as_of)
    if invoice.status == "CANCELLED":
        raise HTTPException(status_code=409, detail="Invoice is already cancelled")
    if invoice.status == "DRAFT":
        invoice.status = "CANCELLED"
        invoice.balance_due = ZERO
        db.commit()
        return get_invoice(db, invoice_id, as_of)
    if invoice.amount_paid > ZERO:
        raise HTTPException(status_code=409, detail="An invoice with payments needs a credit note and refund")
    if not invoice.ledger_entry_id:
        raise HTTPException(status_code=409, detail="Sent invoice has no ledger posting to reverse")
    connection, _, reverse_journal_entry = _ledger_connection()
    try:
        reversal_date = as_of or date.today()
        if reversal_date < invoice.invoice_date:
            raise HTTPException(status_code=422, detail="Cancellation date cannot be before the invoice date")
        invoice.cancellation_entry_id = reverse_journal_entry(
            connection,
            invoice.ledger_entry_id,
            reversal_date.isoformat(),
            f"Cancellation of {invoice.invoice_number}",
        )
        invoice.status = "CANCELLED"
        invoice.balance_due = ZERO
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        connection.close()
    return get_invoice(db, invoice_id, as_of)


def receivables(db: Session, as_of: date | None = None) -> list[dict]:
    today = as_of or date.today()
    clients = db.query(Client).join(Invoice).options(joinedload(Client.invoices)).all()
    output = []
    for client in clients:
        open_invoices = []
        for invoice in client.invoices:
            current_status = invoice_status(invoice, today)
            if invoice.status not in {"DRAFT", "CANCELLED"} and invoice.balance_due > ZERO:
                invoice.status = current_status
                open_invoices.append(invoice)
        if not open_invoices:
            continue
        output.append({
            "client_id": client.client_id,
            "client_name": client.client_name,
            "open_invoice_count": len(open_invoices),
            "balance_due": money(sum((invoice.balance_due for invoice in open_invoices), ZERO)),
            "oldest_due_date": min(invoice.due_date for invoice in open_invoices),
        })
    db.commit()
    return sorted(output, key=lambda row: (-row["balance_due"], row["client_name"]))
