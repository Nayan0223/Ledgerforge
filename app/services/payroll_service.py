import csv
import sqlite3
import calendar
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.models import PayrollRun, PayrollRunItem
from app.schemas import PayrollRunCreate
from app.pagination import page_query


ZERO = Decimal("0.00")
CENT = Decimal("0.01")
CALCULATION_VERSION = "payroll-engine-1.0"


def money(value: Decimal | str | int) -> Decimal:
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def _ledger_helpers():
    from verify_ledgerforge import (
        create_journal_entry,
        create_ledger_tables,
        load_chart_of_accounts,
        reverse_journal_entry,
    )

    return create_journal_entry, create_ledger_tables, load_chart_of_accounts, reverse_journal_entry


def _ledger_connection():
    create_journal_entry, create_ledger_tables, load_chart_of_accounts, reverse_journal_entry = _ledger_helpers()
    db_path = Path(settings.ledger_db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path, timeout=30)
    create_ledger_tables(connection)
    data_dir = Path(settings.payroll_data_dir)
    chart_path = data_dir / "chart_of_accounts.csv"
    if chart_path.exists():
        load_chart_of_accounts(connection, data_dir)
    elif connection.execute("SELECT COUNT(*) FROM chart_of_accounts").fetchone()[0] == 0:
        connection.close()
        raise FileNotFoundError(f"Chart of accounts was not found at {chart_path}")
    return connection, create_journal_entry, reverse_journal_entry


def _existing_entry(connection: sqlite3.Connection, source_type: str, source_id: str) -> str | None:
    row = connection.execute(
        "SELECT entry_id FROM journal_entries WHERE source_type = ? AND source_id = ?",
        (source_type, source_id),
    ).fetchone()
    return row[0] if row else None


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as source:
        return list(csv.DictReader(source))


def _run_id(period_start: date) -> str:
    return f"PR-{period_start.year}-{period_start.month:02d}"


def get_run(db: Session, run_id: str) -> PayrollRun:
    run = db.query(PayrollRun).options(joinedload(PayrollRun.items)).filter_by(run_id=run_id).first()
    if run is None:
        raise HTTPException(status_code=404, detail="Payroll run not found")
    return run


def list_runs(db: Session, page: int = 1, size: int = 20) -> dict:
    query = db.query(PayrollRun).order_by(PayrollRun.period_start.desc())
    return page_query(query, page, size)


def create_run(db: Session, data: PayrollRunCreate) -> PayrollRun:
    if data.period_start.day != 1 or data.period_end.day != calendar.monthrange(data.period_end.year, data.period_end.month)[1] or data.period_start.strftime("%Y-%m") != data.period_end.strftime("%Y-%m"):
        raise HTTPException(status_code=422, detail="A payroll run must cover one full calendar month")
    run_id = _run_id(data.period_start)
    key = data.idempotency_key or f"payroll:{data.period_start:%Y-%m}:ZNT"
    existing = db.query(PayrollRun).filter_by(idempotency_key=key).first()
    if existing:
        if existing.period_start != data.period_start or existing.period_end != data.period_end:
            raise HTTPException(status_code=409, detail="Idempotency key was already used for a different payroll period")
        return existing
    same_period = db.query(PayrollRun).filter_by(period_start=data.period_start, period_end=data.period_end).first()
    if same_period:
        raise HTTPException(status_code=409, detail="A payroll run already exists for this month")
    run = PayrollRun(
        run_id=run_id,
        period_start=data.period_start,
        period_end=data.period_end,
        pay_date=data.pay_date,
        status="DRAFT",
        run_by=data.run_by.strip(),
        employees_paid=0,
        total_gross=ZERO,
        total_deductions=ZERO,
        total_net=ZERO,
        total_employer_contributions=ZERO,
        total_employer_cost=ZERO,
        idempotency_key=key,
        calculation_version=CALCULATION_VERSION,
    )
    db.add(run)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.query(PayrollRun).filter_by(period_start=data.period_start, period_end=data.period_end).first()
        if existing and existing.idempotency_key == key:
            return existing
        raise HTTPException(status_code=409, detail="A payroll run already exists for this month")
    db.refresh(run)
    return run


def process_run(db: Session, run_id: str) -> PayrollRun:
    run = get_run(db, run_id)
    if run.status in {"PROCESSED", "APPROVED", "PAID"}:
        return run
    if run.status != "DRAFT":
        raise HTTPException(status_code=409, detail="Only a draft payroll run can be processed")
    from app.services.payroll_batch import calculate_rows
    from app.services.payroll_engine import calculate_percentage_deduction
    from app.services.tax_rules import configuration_for

    data_dir = Path(settings.payroll_data_dir)
    run_spec = {
        "run_id": run.run_id,
        "period_start": run.period_start.isoformat(),
        "period_end": run.period_end.isoformat(),
    }
    try:
        rule_configuration = configuration_for(db, run.period_end)
        rows = calculate_rows(data_dir, runs=[run_spec], rule_overrides=rule_configuration)
        if not rows:
            raise ValueError(f"No employees were eligible for payroll run {run_id}")
        employee_rows = {row["employee_id"]: row for row in _read_csv(data_dir / "employees.csv")}
        assignments: dict[str, list[dict[str, str]]] = {}
        for assignment in _read_csv(data_dir / "employee_assignments.csv"):
            assignments.setdefault(assignment["employee_id"], []).append(assignment)
        rates = rule_configuration["rates"]
        pf_rate = rates["PF_EMPLOYER_RATE"] / Decimal("100")
        pf_ceiling = rates["PF_WAGE_CEILING"]
        esi_rate = rates["ESI_EMPLOYER_RATE"] / Decimal("100")
        esi_limit = rates["ESI_WAGE_LIMIT"]
        items = []
        totals = {name: ZERO for name in ("gross", "deductions", "net", "employer_contributions")}

        for row in rows:
            employee = employee_rows[row["employee_id"]]
            employee_end = date.fromisoformat(employee["exit_date"]) if employee["exit_date"] else run.period_end
            assignment_date = min(run.period_end, employee_end)
            active = [
                assignment for assignment in assignments.get(row["employee_id"], [])
                if date.fromisoformat(assignment["effective_from"]) <= assignment_date
                and (not assignment["effective_to"] or date.fromisoformat(assignment["effective_to"]) >= assignment_date)
            ]
            if len(active) != 1:
                raise ValueError(f"Expected one department assignment for {row['employee_id']} on {assignment_date}")
            department_id = active[0]["department_id"]
            pf_employer = calculate_percentage_deduction(
                Decimal(row["basic"]), pf_rate, pf_ceiling
            ) if employee["pf_applicable"] == "Y" else ZERO
            esi_eligible = employee["employment_type"].casefold() == "permanent" and Decimal(row["monthly_fixed_gross"]) <= esi_limit
            esi_employer = money(Decimal(row["gross_pay"]) * esi_rate) if esi_eligible else ZERO
            item = PayrollRunItem(
                payroll_item_id=f"PRI-{uuid4().hex[:16].upper()}",
                run_id=run.run_id,
                employee_id=row["employee_id"],
                department_id=department_id,
                monthly_fixed_gross=money(row["monthly_fixed_gross"]),
                earned_fixed_pay=money(row["earned_fixed_pay"]),
                basic=money(row["basic"]),
                overtime_pay=money(row["overtime_pay"]),
                variable_pay=money(row["variable_pay"]),
                gross_pay=money(row["gross_pay"]),
                pf_employee=money(row["pf_employee"]),
                esi_employee=money(row["esi_employee"]),
                professional_tax=money(row["professional_tax"]),
                tds=money(row["tds"]),
                other_deductions=money(row["other_deductions"]),
                total_deductions=money(row["total_deductions"]),
                net_pay=money(row["net_pay"]),
                pf_employer=money(pf_employer),
                esi_employer=money(esi_employer),
            )
            items.append(item)
            totals["gross"] += item.gross_pay
            totals["deductions"] += item.total_deductions
            totals["net"] += item.net_pay
            totals["employer_contributions"] += item.pf_employer + item.esi_employer

        run.items = items
        run.employees_paid = len(items)
        run.total_gross = money(totals["gross"])
        run.total_deductions = money(totals["deductions"])
        run.total_net = money(totals["net"])
        run.total_employer_contributions = money(totals["employer_contributions"])
        run.total_employer_cost = money(run.total_gross + run.total_employer_contributions)
        run.status = "PROCESSED"
        run.processed_at = datetime.now()
        db.commit()
    except Exception:
        db.rollback()
        raise
    return get_run(db, run_id)


def _journal_lines(run: PayrollRun) -> list[dict]:
    totals: dict[tuple[str, str], Decimal] = {}

    def add(code: str, department_id: str, value: Decimal) -> None:
        key = (code, department_id)
        totals[key] = totals.get(key, ZERO) + money(value)

    for item in run.items:
        add("5001", item.department_id, item.earned_fixed_pay)
        add("5002", item.department_id, item.overtime_pay)
        add("5003", item.department_id, item.variable_pay)
        add("5004", item.department_id, item.pf_employer)
        add("5005", item.department_id, item.esi_employer)
        add("2100", "", item.net_pay)
        add("2110", "", item.pf_employee + item.pf_employer)
        add("2120", "", item.esi_employee + item.esi_employer)
        add("2130", "", item.tds)
        add("2140", "", item.professional_tax)
        add("1300", "", item.other_deductions)

    account_names = {
        "5001": "Salaries & Wages", "5002": "Overtime Expense", "5003": "Incentives & Bonus",
        "5004": "Employer PF Contribution", "5005": "Employer ESI Contribution",
        "2100": "Net salaries payable", "2110": "PF payable (employee + employer)",
        "2120": "ESI payable (employee + employer)", "2130": "TDS on salary payable",
        "2140": "Professional tax payable", "1300": "Recovery of employee advances",
    }
    lines = []
    for code in ("5001", "5002", "5003", "5004", "5005"):
        for (account, department_id), total in sorted(totals.items()):
            if account == code and department_id and total > ZERO:
                lines.append({
                    "account_code": account, "debit": total, "credit": ZERO,
                    "cost_center_department_id": department_id,
                    "line_description": f"{account_names[account]} - {department_id}",
                })
    for code in ("2100", "2110", "2120", "2130", "2140", "1300"):
        total = totals.get((code, ""), ZERO)
        if total > ZERO:
            lines.append({
                "account_code": code, "debit": ZERO, "credit": total,
                "line_description": account_names[code],
            })
    return lines


def _post_run(run: PayrollRun) -> str:
    connection, create_journal_entry, _ = _ledger_connection()
    try:
        existing = _existing_entry(connection, "PAYROLL_RUN", run.run_id)
        if existing:
            return existing
        return create_journal_entry(
            connection,
            _journal_lines(run),
            run.period_end.isoformat(),
            f"Payroll posting {run.run_id}",
            "PAYROLL_RUN",
            run.run_id,
            created_by=run.approved_by or run.run_by,
        )
    finally:
        connection.close()


def _post_salary_payment(run: PayrollRun, payment_date: date) -> str:
    connection, create_journal_entry, _ = _ledger_connection()
    try:
        existing = _existing_entry(connection, "SALARY_PAYMENT", run.run_id)
        if existing:
            return existing
        return create_journal_entry(
            connection,
            [
                {"account_code": "2100", "debit": run.total_net, "credit": ZERO,
                 "line_description": f"Salaries paid - {run.run_id}"},
                {"account_code": "1001", "debit": ZERO, "credit": run.total_net,
                 "line_description": f"Bank salary disbursement - {run.run_id}"},
            ],
            payment_date.isoformat(),
            f"Salary payment {run.run_id}",
            "SALARY_PAYMENT",
            run.run_id,
            created_by="LEDGERFORGE",
        )
    finally:
        connection.close()


def approve_run(db: Session, run_id: str, approved_by: str) -> PayrollRun:
    run = get_run(db, run_id)
    if run.status in {"APPROVED", "PAID"} and run.journal_entry_id:
        return run
    if run.status != "PROCESSED":
        raise HTTPException(status_code=409, detail="Only a processed payroll run can be approved")
    if run.run_by.strip().casefold() == approved_by.strip().casefold():
        raise HTTPException(status_code=422, detail="The payroll run creator cannot approve the same run")
    try:
        run.approved_by = approved_by.strip()
        run.journal_entry_id = _post_run(run)
        run.status = "APPROVED"
        run.approved_at = datetime.now()
        db.commit()
    except Exception:
        db.rollback()
        raise
    return get_run(db, run_id)


def pay_run(db: Session, run_id: str, paid_at: date | None = None) -> PayrollRun:
    run = get_run(db, run_id)
    if run.status == "PAID" and run.payment_entry_id:
        return run
    if run.status not in {"APPROVED", "PAID"} or not run.journal_entry_id:
        raise HTTPException(status_code=409, detail="Only an approved payroll run can be marked paid")
    payment_date = paid_at or run.pay_date or date.today()
    if payment_date < run.period_end:
        raise HTTPException(status_code=422, detail="Payroll payment date cannot be before the run period ends")
    try:
        run.payment_entry_id = _post_salary_payment(run, payment_date)
        run.pay_date = payment_date
        run.paid_at = datetime.combine(payment_date, datetime.min.time())
        run.status = "PAID"
        db.commit()
    except Exception:
        db.rollback()
        raise
    return get_run(db, run_id)


def reverse_run(db: Session, run_id: str, reversal_date: date, reason: str) -> PayrollRun:
    run = get_run(db, run_id)
    if run.status == "REVERSED" and run.reversal_entry_id:
        return run
    if run.status not in {"APPROVED", "PAID"} or not run.journal_entry_id:
        raise HTTPException(status_code=409, detail="Only an approved or paid run with a ledger entry can be reversed")
    if reversal_date < run.period_end:
        raise HTTPException(status_code=422, detail="Reversal date cannot be before the payroll period ends")
    connection, _, reverse_journal_entry = _ledger_connection()
    try:
        payroll_reversal_source = f"REV-{run.journal_entry_id}"
        payroll_reversal = _existing_entry(connection, "REVERSAL", payroll_reversal_source)
        if not payroll_reversal:
            payroll_reversal = reverse_journal_entry(
                connection, run.journal_entry_id, reversal_date.isoformat(), reason.strip()
            )
        run.reversal_entry_id = payroll_reversal
        if run.payment_entry_id:
            payment_reversal_source = f"REV-{run.payment_entry_id}"
            payment_reversal = _existing_entry(connection, "REVERSAL", payment_reversal_source)
            if not payment_reversal:
                payment_reversal = reverse_journal_entry(
                    connection, run.payment_entry_id, reversal_date.isoformat(), reason.strip()
                )
            run.payment_reversal_entry_id = payment_reversal
        run.status = "REVERSED"
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        connection.close()
    return get_run(db, run_id)


def check2_reconciliation(db: Session) -> list[dict]:
    runs = db.query(PayrollRun).filter(PayrollRun.status.in_(["APPROVED", "PAID", "REVERSED"])).order_by(PayrollRun.period_start).all()
    connection, _, _ = _ledger_connection()
    try:
        output = []
        for run in runs:
            entry_id = _existing_entry(connection, "PAYROLL_RUN", run.run_id)
            entry = connection.execute(
                "SELECT total_debit, total_credit FROM journal_entries WHERE entry_id = ? AND status = 'POSTED'",
                (entry_id,),
            ).fetchone() if entry_id else None
            debit = money(entry[0]) if entry else ZERO
            credit = money(entry[1]) if entry else ZERO
            reversal = connection.execute(
                "SELECT total_debit, total_credit FROM journal_entries WHERE entry_id = ? AND status = 'POSTED'",
                (run.reversal_entry_id,),
            ).fetchone() if run.reversal_entry_id else None
            reversal_debit = money(reversal[0]) if reversal else ZERO
            reversal_credit = money(reversal[1]) if reversal else ZERO
            expected = ZERO if run.status == "REVERSED" else money(run.total_employer_cost)
            net_debit = money(debit - reversal_credit)
            net_credit = money(credit - reversal_debit)
            difference = money(net_debit - expected)
            payment = connection.execute(
                "SELECT total_debit, total_credit FROM journal_entries WHERE entry_id = ? AND status = 'POSTED'",
                (run.payment_entry_id,),
            ).fetchone() if run.payment_entry_id else None
            payment_reversal = connection.execute(
                "SELECT total_debit, total_credit FROM journal_entries WHERE entry_id = ? AND status = 'POSTED'",
                (run.payment_reversal_entry_id,),
            ).fetchone() if run.payment_reversal_entry_id else None
            payment_debit = money(payment[0]) if payment else ZERO
            payment_credit = money(payment[1]) if payment else ZERO
            payment_reversal_debit = money(payment_reversal[0]) if payment_reversal else ZERO
            payment_reversal_credit = money(payment_reversal[1]) if payment_reversal else ZERO
            payment_expected = ZERO if run.status == "REVERSED" else money(run.total_net) if run.status == "PAID" else ZERO
            payment_net_debit = money(payment_debit - payment_reversal_credit)
            payment_net_credit = money(payment_credit - payment_reversal_debit)
            payment_matches = payment_net_debit == payment_net_credit == payment_expected
            balanced = net_debit == net_credit == expected and run.journal_entry_id == entry_id and payment_matches
            output.append({
                "run_id": run.run_id,
                "period_start": run.period_start,
                "period_end": run.period_end,
                "status": run.status,
                "employees_paid": run.employees_paid,
                "journal_entry_id": run.journal_entry_id,
                "payment_entry_id": run.payment_entry_id,
                "expected_employer_cost": expected,
                "ledger_debit_net_of_reversal": net_debit,
                "ledger_credit_net_of_reversal": net_credit,
                "expected_net_pay": payment_expected,
                "payment_debit_net_of_reversal": payment_net_debit,
                "payment_credit_net_of_reversal": payment_net_credit,
                "payment_matches": payment_matches,
                "difference": difference,
                "matches": balanced,
            })
        return output
    finally:
        connection.close()
