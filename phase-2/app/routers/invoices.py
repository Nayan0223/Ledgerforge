from datetime import date

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import (
    ClientCreate,
    ClientOut,
    InvoiceCreate,
    InvoiceOut,
    InvoicePaymentCreate,
    ReceivableClientOut,
    InvoiceStatus,
)
from app.services import invoice_service


router = APIRouter(tags=["invoicing"])


@router.post("/clients", response_model=ClientOut, status_code=status.HTTP_201_CREATED)
def create_client(data: ClientCreate, db: Session = Depends(get_db)):
    return invoice_service.create_client(db, data)


@router.get("/clients", response_model=list[ClientOut])
def list_clients(db: Session = Depends(get_db)):
    return invoice_service.list_clients(db)


@router.get("/clients/{client_id}", response_model=ClientOut)
def get_client(client_id: str, db: Session = Depends(get_db)):
    return invoice_service.get_client(db, client_id)


@router.post("/invoices", response_model=InvoiceOut, status_code=status.HTTP_201_CREATED)
def create_invoice(data: InvoiceCreate, db: Session = Depends(get_db)):
    return invoice_service.create_invoice(db, data)


@router.get("/invoices", response_model=list[InvoiceOut])
def list_invoices(
    client_id: str | None = Query(None),
    invoice_status: InvoiceStatus | None = Query(None, alias="status"),
    as_of: date | None = Query(None),
    db: Session = Depends(get_db),
):
    return invoice_service.list_invoices(db, client_id, invoice_status, as_of)


@router.get("/invoices/{invoice_id}", response_model=InvoiceOut)
def get_invoice(invoice_id: str, as_of: date | None = Query(None), db: Session = Depends(get_db)):
    return invoice_service.get_invoice(db, invoice_id, as_of)


@router.post("/invoices/{invoice_id}/send", response_model=InvoiceOut)
def send_invoice(invoice_id: str, as_of: date | None = Query(None), db: Session = Depends(get_db)):
    return invoice_service.send_invoice(db, invoice_id, as_of)


@router.post("/invoices/{invoice_id}/payments", response_model=InvoiceOut)
def receive_payment(invoice_id: str, data: InvoicePaymentCreate, as_of: date | None = Query(None), db: Session = Depends(get_db)):
    return invoice_service.receive_payment(db, invoice_id, data, as_of)


@router.post("/invoices/{invoice_id}/cancel", response_model=InvoiceOut)
def cancel_invoice(invoice_id: str, as_of: date | None = Query(None), db: Session = Depends(get_db)):
    return invoice_service.cancel_invoice(db, invoice_id, as_of)


@router.get("/receivables", response_model=list[ReceivableClientOut])
def list_receivables(as_of: date | None = Query(None), db: Session = Depends(get_db)):
    return invoice_service.receivables(db, as_of)
