"""Downloadable, read-only exports for HR and finance staff."""

import csv
import sqlite3
import tempfile
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path
from typing import Iterable, Iterator, Sequence

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.models import Employee, PayrollRun, PayrollRunItem


router = APIRouter(prefix="/exports", tags=["data exports"])
CSV_MEDIA_TYPE = "text/csv; charset=utf-8"
XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

EMPLOYEE_COLUMNS = (
    "employee_id", "full_name", "work_email", "department_id", "role_id",
    "manager_id", "hire_date", "exit_date", "employment_status",
    "employment_type", "work_location", "work_mode", "city", "state",
    "is_active", "updated_at",
)
PAYROLL_COLUMNS = (
    "run_id", "period_start", "period_end", "pay_date", "status", "employee_id",
    "department_id", "monthly_fixed_gross", "earned_fixed_pay", "basic",
    "overtime_pay", "variable_pay", "gross_pay", "pf_employee", "esi_employee",
    "professional_tax", "tds", "other_deductions", "total_deductions", "net_pay",
    "pf_employer", "esi_employer",
)
LEDGER_COLUMNS = (
    "entry_id", "entry_date", "posting_period", "financial_year", "description",
    "source_type", "source_id", "status", "total_debit", "total_credit",
    "reversal_of_entry_id", "line_no", "account_code", "debit", "credit",
    "cost_center_department_id", "line_description",
)


def _validate_dates(start_date: date | None, end_date: date | None) -> None:
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date must be on or before end_date")


def _date_bounds(start_date: date | None, end_date: date | None, column):
    conditions = []
    if start_date:
        conditions.append(column >= start_date)
    if end_date:
        conditions.append(column <= end_date)
    return conditions


def _cells(values: Sequence[object], *, excel: bool = False) -> list[object]:
    """Convert DB values to stable spreadsheet-friendly scalar values."""
    result: list[object] = []
    for value in values:
        if isinstance(value, (date, datetime, time)):
            result.append(value.isoformat())
        elif isinstance(value, Decimal):
            # Preserve exact decimal text in CSV; XLSX gets numeric cells for formulas.
            result.append(float(value) if excel else format(value, "f"))
        elif isinstance(value, bool):
            result.append(value if excel else str(value).lower())
        elif value is None:
            result.append("")
        elif isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
            # Prevent downloaded text fields from being interpreted as formulas.
            result.append("'" + value)
        else:
            result.append(value)
    return result


def _export_response(
    rows: Iterable[Sequence[object]], columns: Sequence[str], filename: str, file_format: str
) -> StreamingResponse:
    if file_format == "csv":
        def csv_stream() -> Iterator[str]:
            yield ",".join(columns) + "\r\n"
            for row in rows:
                from io import StringIO

                buffer = StringIO(newline="")
                csv.writer(buffer, lineterminator="\r\n").writerow(_cells(row))
                yield buffer.getvalue()

        return StreamingResponse(
            csv_stream(),
            media_type=CSV_MEDIA_TYPE,
            headers={"Content-Disposition": f'attachment; filename="{filename}.csv"'},
        )

    spool = tempfile.SpooledTemporaryFile(max_size=8 * 1024 * 1024, mode="w+b")
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet(title="Export")
    sheet.append(list(columns))
    for row in rows:
        sheet.append(_cells(row, excel=True))
    workbook.save(spool)
    spool.seek(0)

    def xlsx_stream() -> Iterator[bytes]:
        try:
            while chunk := spool.read(1024 * 1024):
                yield chunk
        finally:
            spool.close()

    return StreamingResponse(
        xlsx_stream(),
        media_type=XLSX_MEDIA_TYPE,
        headers={"Content-Disposition": f'attachment; filename="{filename}.xlsx"'},
    )


def _employee_rows(
    db: Session, start_date: date | None, end_date: date | None, since: date | None
):
    query = db.query(*(getattr(Employee, column) for column in EMPLOYEE_COLUMNS)).order_by(Employee.employee_id)
    query = query.filter(*_date_bounds(start_date, end_date, Employee.hire_date))
    if since:
        query = query.filter(Employee.updated_at >= datetime.combine(since, time.min))
    return query.yield_per(1000)


def _employee_stream(start_date: date | None, end_date: date | None, since: date | None):
    # The CSV body is sent after the request handler returns. Own this session
    # inside the iterator so FastAPI dependency cleanup cannot close it early.
    with SessionLocal() as db:
        yield from _employee_rows(db, start_date, end_date, since)


def _payroll_rows(
    db: Session, start_date: date | None, end_date: date | None, since: date | None
):
    query = db.query(
        PayrollRun.run_id,
        PayrollRun.period_start,
        PayrollRun.period_end,
        PayrollRun.pay_date,
        PayrollRun.status,
        *(getattr(PayrollRunItem, column) for column in PAYROLL_COLUMNS[5:]),
    ).join(PayrollRunItem, PayrollRunItem.run_id == PayrollRun.run_id)
    query = query.filter(*_date_bounds(start_date, end_date, PayrollRun.period_start))
    if since:
        cutoff = datetime.combine(since, time.min)
        # Export the complete employee snapshot when its run changed, including
        # reversal transitions that do not have their own lifecycle timestamp.
        query = query.filter(PayrollRun.updated_at >= cutoff)
    return query.order_by(PayrollRun.period_start, PayrollRun.run_id, PayrollRunItem.employee_id).yield_per(1000)


def _payroll_stream(start_date: date | None, end_date: date | None, since: date | None):
    with SessionLocal() as db:
        yield from _payroll_rows(db, start_date, end_date, since)


def _ledger_rows(
    start_date: date | None, end_date: date | None, since: date | None
):
    ledger_path = Path(settings.ledger_db_path)
    if not ledger_path.exists():
        raise HTTPException(status_code=503, detail="Ledger export is unavailable")
    connection = sqlite3.connect(f"file:{ledger_path.resolve()}?mode=ro", uri=True)
    conditions = ["e.status = 'POSTED'"]
    params: list[str] = []
    if start_date:
        conditions.append("e.entry_date >= ?")
        params.append(start_date.isoformat())
    if end_date:
        conditions.append("e.entry_date <= ?")
        params.append(end_date.isoformat())
    if since:
        # Journal rows are immutable after posting. Their entry_date is the
        # business change date and reversals are represented as new entries.
        conditions.append("e.entry_date >= ?")
        params.append(since.isoformat())
    sql = """SELECT e.entry_id, e.entry_date, e.posting_period, e.financial_year,
                    e.description, e.source_type, e.source_id, e.status,
                    e.total_debit, e.total_credit, e.reversal_of_entry_id,
                    l.line_no, l.account_code, l.debit, l.credit,
                    l.cost_center_department_id, l.line_description
             FROM journal_entries e JOIN journal_lines l ON l.entry_id = e.entry_id
             WHERE """ + " AND ".join(conditions) + " ORDER BY e.entry_date, e.entry_id, l.line_no"

    def iter_rows():
        try:
            cursor = connection.execute(sql, params)
            while batch := cursor.fetchmany(1000):
                yield from batch
        finally:
            connection.close()

    return iter_rows()


@router.get(
    "/employees",
    response_class=StreamingResponse,
    summary="Export employee records",
    description=(
        "Downloads employee rows as CSV or XLSX. `start_date` and `end_date` filter by hire date. "
        "`since` filters by `updated_at` and can be combined with the hire-date range. "
        "The incremental timestamp is inclusive."
    ),
    responses={200: {"content": {
        "text/csv": {"example": "employee_id,full_name,work_email,department_id,role_id,manager_id,hire_date,exit_date,employment_status,employment_type,work_location,work_mode,city,state,is_active,updated_at\nEMP0001,Vikram Rajan,vikram.rajan@zenithnova.com,D01,R58,,2018-01-15,,ACTIVE,PERMANENT,Bengaluru,HYBRID,Bengaluru,Karnataka,true,2026-09-30T09:00:00\n"},
        XLSX_MEDIA_TYPE: {"description": "Excel workbook with the same columns and rows."},
    }}},
)
def export_employees(
    start_date: date | None = Query(None, description="Include employees hired on or after this date", examples={"from_2026": {"value": "2026-01-01"}}),
    end_date: date | None = Query(None, description="Include employees hired on or before this date", examples={"through_2026": {"value": "2026-09-30"}}),
    since: date | None = Query(None, description="Inclusive incremental cutoff based on employee updated_at", examples={"changed_since": {"value": "2026-09-01"}}),
    file_format: str = Query("csv", alias="format", pattern="^(csv|xlsx)$", description="Download format", examples={"csv": {"value": "csv"}, "excel": {"value": "xlsx"}}),
):
    _validate_dates(start_date, end_date)
    return _export_response(
        _employee_stream(start_date, end_date, since), EMPLOYEE_COLUMNS, "ledgerforge_employees", file_format
    )


@router.get(
    "/payroll",
    response_class=StreamingResponse,
    summary="Export payroll detail rows",
    description=(
        "Downloads one row per payroll run employee. Date filters select runs whose period start falls "
        "inside the inclusive range. `since` returns the full run snapshot when its `updated_at` "
        "timestamp is on or after the inclusive cutoff."
    ),
    responses={200: {"content": {
        "text/csv": {"example": "run_id,period_start,period_end,pay_date,status,employee_id,department_id,monthly_fixed_gross,earned_fixed_pay,basic,overtime_pay,variable_pay,gross_pay,pf_employee,esi_employee,professional_tax,tds,other_deductions,total_deductions,net_pay,pf_employer,esi_employer\nPR-2025-04,2025-04-01,2025-04-30,2025-05-03,PAID,EMP-0002,D01,179130.40,179130.40,89565.20,0.00,0.00,179130.40,1800.00,0.00,200.00,18625.79,0.00,20625.79,158504.61,1800.00,0.00\n"},
        XLSX_MEDIA_TYPE: {"description": "Excel workbook with the same columns and rows."},
    }}},
)
def export_payroll(
    start_date: date | None = Query(None, description="Include runs with period_start on or after this date", examples={"start_of_month": {"value": "2025-04-01"}}),
    end_date: date | None = Query(None, description="Include runs with period_start on or before this date", examples={"end_of_month": {"value": "2025-04-30"}}),
    since: date | None = Query(None, description="Inclusive incremental cutoff based on run updated_at", examples={"changed_since": {"value": "2025-04-01"}}),
    file_format: str = Query("csv", alias="format", pattern="^(csv|xlsx)$", description="Download format", examples={"csv": {"value": "csv"}, "excel": {"value": "xlsx"}}),
):
    _validate_dates(start_date, end_date)
    return _export_response(
        _payroll_stream(start_date, end_date, since), PAYROLL_COLUMNS, "ledgerforge_payroll", file_format
    )


@router.get(
    "/ledger",
    response_class=StreamingResponse,
    summary="Export posted journal lines",
    description=(
        "Downloads one row per posted journal line. Date filters apply to the journal entry date. "
        "Because posted entries are immutable, `since` uses the inclusive entry date; reversals appear "
        "as their own posted journal entries."
    ),
    responses={200: {"content": {
        "text/csv": {"example": "entry_id,entry_date,posting_period,financial_year,description,source_type,source_id,status,total_debit,total_credit,reversal_of_entry_id,line_no,account_code,debit,credit,cost_center_department_id,line_description\nJE-LEDGER-000002,2025-02-03,2025-02,2024-25,Sales invoice INV/2024-25/0001,SALES_INVOICE,INV-00001,POSTED,1868530.00,1868530.00,,1,1100,1868530.00,0.00,,Accounts receivable - INV/2024-25/0001\n"},
        XLSX_MEDIA_TYPE: {"description": "Excel workbook with the same columns and rows."},
    }}},
)
def export_ledger(
    start_date: date | None = Query(None, description="Include entries dated on or after this date", examples={"start_of_month": {"value": "2025-04-01"}}),
    end_date: date | None = Query(None, description="Include entries dated on or before this date", examples={"end_of_month": {"value": "2025-04-30"}}),
    since: date | None = Query(None, description="Inclusive incremental cutoff by immutable journal entry date", examples={"posted_since": {"value": "2025-04-01"}}),
    file_format: str = Query("csv", alias="format", pattern="^(csv|xlsx)$", description="Download format", examples={"csv": {"value": "csv"}, "excel": {"value": "xlsx"}}),
):
    _validate_dates(start_date, end_date)
    return _export_response(
        _ledger_rows(start_date, end_date, since), LEDGER_COLUMNS, "ledgerforge_ledger", file_format
    )
