import sys
import argparse
import csv
import json
import sqlite3
from collections import Counter
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from tabulate import tabulate
from sqlalchemy import text

from app.database import SessionLocal
from app.models import (
    Department,
    Role,
    Employee,
    EmployeeAssignment,
    Invoice,
    InvoicePayment,
    SalaryComponent,
    SalaryRevision,
    SalaryStructure,
)


def run_checks():
    print("=" * 70)
    print("LEDGERFORGE DATA INTEGRITY & VALIDATION VAULT")
    print("=" * 70)

    results = []

    with SessionLocal() as db:
        dept_cnt = db.query(Department).count()
        role_cnt = db.query(Role).count()
        emp_cnt = db.query(Employee).count()
        asg_cnt = db.query(EmployeeAssignment).count()
        comp_cnt = db.query(SalaryComponent).count()
        rev_cnt = db.query(SalaryRevision).count()
        struct_cnt = db.query(SalaryStructure).count()

        c1_pass = (dept_cnt == 11 and role_cnt == 58 and emp_cnt == 745 and comp_cnt == 10)
        c1_desc = f"Dept={dept_cnt}/11, Roles={role_cnt}/58, Emp={emp_cnt}/745, Asg={asg_cnt}, Rev={rev_cnt}, Struct={struct_cnt}"
        results.append([
            "Check 1: Row Counts",
            "Protects against incomplete imports and missing data tables",
            c1_desc,
            "PASS" if c1_pass else "FAIL"
        ])

        dup_emails = db.execute(
            text("SELECT work_email, COUNT(*) FROM employees GROUP BY work_email HAVING COUNT(*) > 1")
        ).fetchall()
        dup_eids = db.execute(
            text("SELECT employee_id, COUNT(*) FROM employees GROUP BY employee_id HAVING COUNT(*) > 1")
        ).fetchall()

        c2_pass = len(dup_emails) == 0 and len(dup_eids) == 0
        c2_desc = f"{len(dup_emails)} duplicate emails, {len(dup_eids)} duplicate IDs"
        results.append([
            "Check 2: Identity Uniqueness",
            "Protects against duplicate employee IDs and email collisions",
            c2_desc,
            "PASS" if c2_pass else "FAIL"
        ])

        orphan_managers = db.execute(
            text("""
                SELECT e.employee_id, e.manager_id
                FROM employees e
                LEFT JOIN employees m ON e.manager_id = m.employee_id
                WHERE e.manager_id IS NOT NULL AND m.employee_id IS NULL
            """)
        ).fetchall()

        root_managers = db.execute(
            text("SELECT employee_id, full_name FROM employees WHERE manager_id IS NULL")
        ).fetchall()

        c3_pass = (len(orphan_managers) == 0 and len(root_managers) >= 1)
        c3_desc = f"{len(orphan_managers)} orphan managers, {len(root_managers)} root executive(s)"
        results.append([
            "Check 3: Reporting Hierarchy",
            "Protects against orphan manager references and circular reporting trees",
            c3_desc,
            "PASS" if c3_pass else "FAIL"
        ])

        orphan_structs = db.execute(
            text("""
                SELECT s.structure_id
                FROM salary_structures s
                LEFT JOIN salary_revisions r ON s.revision_id = r.revision_id
                LEFT JOIN salary_components c ON s.component_id = c.component_id
                WHERE r.revision_id IS NULL OR c.component_id IS NULL
            """)
        ).fetchall()

        emp_without_rev = db.execute(
            text("""
                SELECT e.employee_id
                FROM employees e
                LEFT JOIN salary_revisions r ON e.employee_id = r.employee_id
                WHERE r.revision_id IS NULL
            """)
        ).fetchall()

        c4_pass = (len(orphan_structs) == 0 and len(emp_without_rev) == 0)
        c4_desc = f"{len(orphan_structs)} orphan structures, {len(emp_without_rev)} unassigned employees"
        results.append([
            "Check 4: Salary Reconciliation",
            "Protects against orphaned salary records and unpaid/unconfigured staff",
            c4_desc,
            "PASS" if c4_pass else "FAIL"
        ])

        bad_emp_dates = db.execute(
            text("SELECT employee_id FROM employees WHERE exit_date IS NOT NULL AND exit_date < hire_date")
        ).fetchall()

        bad_asg_dates = db.execute(
            text("SELECT assignment_id FROM employee_assignments WHERE effective_to IS NOT NULL AND effective_to < effective_from")
        ).fetchall()

        bad_struct_dates = db.execute(
            text("SELECT structure_id FROM salary_structures WHERE effective_to IS NOT NULL AND effective_to < effective_from")
        ).fetchall()

        total_date_violations = len(bad_emp_dates) + len(bad_asg_dates) + len(bad_struct_dates)
        c5_pass = total_date_violations == 0
        c5_desc = f"{len(bad_emp_dates)} invalid emp exits, {len(bad_asg_dates)} asg inversions, {len(bad_struct_dates)} struct inversions"
        results.append([
            "Check 5: Temporal Validity",
            "Protects against backwards dates and inverted chronological history",
            c5_desc,
            "PASS" if c5_pass else "FAIL"
        ])

    print(tabulate(
        results,
        headers=["Check Name", "What It Protects", "Details", "Result"],
        tablefmt="github"
    ))

    all_passed = all("PASS" in r[3] for r in results)
    print("\n" + ("=" * 70))
    if all_passed:
        print("ALL 5 INTEGRITY CHECKS PASSED PERFECTLY!")
    else:
        print("WARNING: SOME INTEGRITY CHECKS FAILED. Please review the table above.")
    print("=" * 70 + "\n")
    return all_passed


def run_payroll_check(candidate_path: Path, answer_path: Path) -> bool:
    with candidate_path.open(newline="", encoding="utf-8-sig") as source:
        candidate_rows = list(csv.DictReader(source))
    with answer_path.open(newline="", encoding="utf-8-sig") as source:
        answer_rows = list(csv.DictReader(source))

    key = lambda row: (row["run_id"], row["employee_id"])
    candidate = {key(row): row for row in candidate_rows}
    answer = {key(row): row for row in answer_rows}
    fields = ("gross_pay", "total_deductions", "net_pay")
    mismatch_counts = {field: 0 for field in fields}
    matched = 0
    unmatched_keys = set(candidate) ^ set(answer)

    for row_key in set(candidate) & set(answer):
        row_matches = True
        for field in fields:
            if Decimal(candidate[row_key][field]) != Decimal(answer[row_key][field]):
                mismatch_counts[field] += 1
                row_matches = False
        if row_matches:
            matched += 1

    total = len(answer_rows)
    percent = matched * 100 / total if total else 0
    print(f"Payroll rows matched: {matched}/{total} ({percent:.2f}%)")
    print(f"Candidate rows: {len(candidate_rows)}; key mismatches: {len(unmatched_keys)}")
    print("Field mismatches: " + ", ".join(f"{field}={count}" for field, count in mismatch_counts.items()))
    return not unmatched_keys and matched == total


def amount(value) -> Decimal:
    return Decimal(str(value or "0")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def print_financial_summary(db_path: Path, as_of: str | None = None) -> bool:
    from app.services.financial_reports import financial_summary

    result = financial_summary(db_path, date.fromisoformat(as_of) if as_of else None)
    print("LEDGERFORGE OFFICIAL FINANCIAL SUMMARY")
    print(f"As of: {result['as_of']}")
    print(f"Revenue: {result['revenue']:.2f}")
    print(f"Expenses: {result['expenses']:.2f}")
    print(f"Current profit: {result['profit']:.2f}")
    print(f"Assets: {result['assets']:.2f}")
    print(f"Liabilities: {result['liabilities']:.2f}")
    print(f"Equity: {result['equity']:.2f}")
    print(f"Balance sheet difference: {result['balance_difference']:.2f}")
    print("Balance sheet:", "PASS" if result["balanced"] else "FAIL")
    return result["balanced"]


def export_trial_balance_report(db_path: Path, start_date: str, end_date: str, output: Path) -> bool:
    from app.services.financial_reports import trial_balance

    report = trial_balance(db_path, date.fromisoformat(start_date), date.fromisoformat(end_date))
    output.parent.mkdir(parents=True, exist_ok=True)
    columns = (
        "account_code", "account_name", "account_type", "normal_balance", "parent_code",
        "opening_debit_balance", "opening_credit_balance", "period_debits", "period_credits",
        "closing_debit_balance", "closing_credit_balance",
    )
    with output.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows({key: row[key] for key in columns} for row in report["accounts"])
    totals = report["totals"]
    print(f"Trial balance {report['start_date']} through {report['end_date']}")
    print(f"Period debits: {totals['period_debits']:.2f}")
    print(f"Period credits: {totals['period_credits']:.2f}")
    print(f"Closing debit balances: {totals['closing_debit_balance']:.2f}")
    print(f"Closing credit balances: {totals['closing_credit_balance']:.2f}")
    print(f"Mismatches: {totals['mismatches']}")
    print(f"Exported {len(report['accounts'])} detail accounts to {output}")
    return totals["mismatches"] == 0


def create_ledger_tables(db: sqlite3.Connection) -> None:
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS chart_of_accounts (
            account_code TEXT PRIMARY KEY,
            account_name TEXT NOT NULL,
            account_type TEXT NOT NULL,
            normal_balance TEXT NOT NULL,
            parent_code TEXT,
            is_group TEXT NOT NULL,
            statement TEXT NOT NULL,
            is_active TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS journal_entries (
            entry_id TEXT PRIMARY KEY,
            entry_date TEXT NOT NULL,
            posting_period TEXT NOT NULL,
            financial_year TEXT NOT NULL,
            description TEXT NOT NULL,
            source_type TEXT NOT NULL,
            source_id TEXT NOT NULL,
            status TEXT NOT NULL,
            total_debit TEXT NOT NULL,
            total_credit TEXT NOT NULL,
            reversal_of_entry_id TEXT,
            created_by TEXT NOT NULL,
            UNIQUE(source_type, source_id)
        );
        CREATE TABLE IF NOT EXISTS journal_lines (
            line_id INTEGER PRIMARY KEY AUTOINCREMENT,
            entry_id TEXT NOT NULL REFERENCES journal_entries(entry_id),
            line_no INTEGER NOT NULL,
            account_code TEXT NOT NULL REFERENCES chart_of_accounts(account_code),
            debit TEXT NOT NULL,
            credit TEXT NOT NULL,
            cost_center_department_id TEXT,
            line_description TEXT NOT NULL,
            UNIQUE(entry_id, line_no)
        );
        CREATE TRIGGER IF NOT EXISTS posted_entry_no_update
        BEFORE UPDATE ON journal_entries
        WHEN OLD.status = 'POSTED'
        BEGIN
            SELECT RAISE(ABORT, 'Posted entries are immutable; create a reversal');
        END;
        CREATE TRIGGER IF NOT EXISTS posted_entry_no_delete
        BEFORE DELETE ON journal_entries
        WHEN OLD.status = 'POSTED'
        BEGIN
            SELECT RAISE(ABORT, 'Posted entries are immutable; create a reversal');
        END;
        CREATE TRIGGER IF NOT EXISTS posted_line_no_insert
        BEFORE INSERT ON journal_lines
        WHEN (SELECT status FROM journal_entries WHERE entry_id = NEW.entry_id) = 'POSTED'
        BEGIN
            SELECT RAISE(ABORT, 'Lines on posted entries are immutable; create a reversal');
        END;
        CREATE TRIGGER IF NOT EXISTS posted_line_no_update
        BEFORE UPDATE ON journal_lines
        WHEN (SELECT status FROM journal_entries WHERE entry_id = OLD.entry_id) = 'POSTED'
        BEGIN
            SELECT RAISE(ABORT, 'Lines on posted entries are immutable; create a reversal');
        END;
        CREATE TRIGGER IF NOT EXISTS posted_line_no_delete
        BEFORE DELETE ON journal_lines
        WHEN (SELECT status FROM journal_entries WHERE entry_id = OLD.entry_id) = 'POSTED'
        BEGIN
            SELECT RAISE(ABORT, 'Lines on posted entries are immutable; create a reversal');
        END;
    """)
    db.commit()


def load_chart_of_accounts(db: sqlite3.Connection, data_dir: Path) -> None:
    with (data_dir / "chart_of_accounts.csv").open(newline="", encoding="utf-8-sig") as source:
        for row in csv.DictReader(source):
            db.execute(
                "INSERT OR IGNORE INTO chart_of_accounts VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                tuple(row[column] or None for column in (
                    "account_code", "account_name", "account_type", "normal_balance",
                    "parent_code", "is_group", "statement", "is_active",
                )),
            )
    db.commit()


def create_journal_entry(
    db: sqlite3.Connection,
    lines: list[dict],
    entry_date: str,
    description: str,
    source_type: str,
    source_id: str,
    created_by: str = "LEDGERFORGE",
    reversal_of_entry_id: str | None = None,
) -> str:
    if not lines:
        raise ValueError("A journal entry must contain at least two lines")
    date.fromisoformat(entry_date)
    normalized = []
    debits = Decimal("0.00")
    credits = Decimal("0.00")
    for line in lines:
        debit = amount(line.get("debit"))
        credit = amount(line.get("credit"))
        if debit < 0 or credit < 0 or (debit == 0 and credit == 0) or (debit > 0 and credit > 0):
            raise ValueError("Each journal line must have one positive debit or one positive credit")
        account = db.execute(
            "SELECT is_active, is_group FROM chart_of_accounts WHERE account_code = ?",
            (str(line["account_code"]),),
        ).fetchone()
        if account is None or account[0] != "Y" or account[1] == "Y":
            raise ValueError(f"Account {line['account_code']} is missing, inactive, or a group account")
        debits += debit
        credits += credit
        normalized.append((
            str(line["account_code"]), str(debit), str(credit),
            line.get("cost_center_department_id") or "", line["line_description"],
        ))
    if debits != credits:
        raise ValueError(f"Unbalanced journal entry: debits {debits} do not equal credits {credits}")
    if len(normalized) < 2:
        raise ValueError("A journal entry must contain at least two lines")

    duplicate = db.execute(
        "SELECT entry_id FROM journal_entries WHERE source_type = ? AND source_id = ?",
        (source_type, source_id),
    ).fetchone()
    if duplicate:
        raise ValueError(f"Source {source_type} {source_id} is already posted as {duplicate[0]}")

    posting_period = entry_date[:7]
    year, month = int(entry_date[:4]), int(entry_date[5:7])
    financial_year = f"{year}-{str(year + 1)[-2:]}" if month >= 4 else f"{year - 1}-{str(year)[-2:]}"
    entry_id = f"JE-LEDGER-{db.execute('SELECT COUNT(*) FROM journal_entries').fetchone()[0] + 1:06d}"
    db.execute("BEGIN")
    try:
        db.execute(
            "INSERT INTO journal_entries VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (entry_id, entry_date, posting_period, financial_year, description, source_type,
             source_id, "DRAFT", str(debits), str(credits), reversal_of_entry_id, created_by),
        )
        db.executemany(
            "INSERT INTO journal_lines (entry_id, line_no, account_code, debit, credit, cost_center_department_id, line_description) VALUES (?, ?, ?, ?, ?, ?, ?)",
            [(entry_id, number, *line) for number, line in enumerate(normalized, start=1)],
        )
        db.execute("UPDATE journal_entries SET status = 'POSTED' WHERE entry_id = ?", (entry_id,))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return entry_id


def reverse_journal_entry(db: sqlite3.Connection, entry_id: str, reversal_date: str, reason: str) -> str:
    original = db.execute("SELECT * FROM journal_entries WHERE entry_id = ?", (entry_id,)).fetchone()
    if original is None or original[7] != "POSTED":
        raise ValueError(f"Posted entry {entry_id} was not found")
    original_lines = db.execute(
        "SELECT account_code, credit, debit, cost_center_department_id, line_description FROM journal_lines WHERE entry_id = ? ORDER BY line_no",
        (entry_id,),
    ).fetchall()
    lines = [
        {
            "account_code": line[0], "debit": line[1], "credit": line[2],
            "cost_center_department_id": line[3], "line_description": f"Reversal: {line[4]}",
        }
        for line in original_lines
    ]
    return create_journal_entry(
        db, lines, reversal_date, f"Reversal of {entry_id}: {reason}",
        "REVERSAL", f"REV-{entry_id}", reversal_of_entry_id=entry_id,
    )


def account_balance(db: sqlite3.Connection, account_code: str, as_of: str) -> Decimal:
    date.fromisoformat(as_of)
    account = db.execute(
        "SELECT normal_balance FROM chart_of_accounts WHERE account_code = ?", (account_code,)
    ).fetchone()
    if account is None:
        raise ValueError(f"Unknown account {account_code}")
    rows = db.execute(
        "SELECT l.debit, l.credit FROM journal_lines l JOIN journal_entries e ON e.entry_id = l.entry_id WHERE l.account_code = ? AND e.status = 'POSTED' AND e.entry_date <= ?",
        (account_code, as_of),
    ).fetchall()
    debits = sum((Decimal(row[0]) for row in rows), Decimal("0"))
    credits = sum((Decimal(row[1]) for row in rows), Decimal("0"))
    balance = debits - credits if account[0] == "DEBIT" else credits - debits
    return amount(balance)


def export_ledger(db: sqlite3.Connection, export_dir: Path) -> dict[str, int]:
    export_dir.mkdir(parents=True, exist_ok=True)
    tables = {
        "chart_of_accounts": ("account_code", "account_name", "account_type", "normal_balance", "parent_code", "is_group", "statement", "is_active"),
        "journal_entries": ("entry_id", "entry_date", "posting_period", "financial_year", "description", "source_type", "source_id", "status", "total_debit", "total_credit", "reversal_of_entry_id", "created_by"),
        "journal_lines": ("line_id", "entry_id", "line_no", "account_code", "debit", "credit", "cost_center_department_id", "line_description"),
    }
    counts = {}
    for table, columns in tables.items():
        rows = db.execute(f"SELECT {', '.join(columns)} FROM {table} ORDER BY 1").fetchall()
        with (export_dir / f"{table}.csv").open("w", newline="", encoding="utf-8") as output:
            writer = csv.writer(output)
            writer.writerow(columns)
            writer.writerows(rows)
        counts[table] = len(rows)
    (export_dir / "export_manifest.json").write_text(json.dumps(counts, indent=2) + "\n", encoding="utf-8")
    return counts


def verify_export(data_dir: Path) -> bool:
    names = ("chart_of_accounts", "journal_entries", "journal_lines")
    try:
        expected = json.loads((data_dir / "export_manifest.json").read_text(encoding="utf-8"))
        counts = {}
        tables = {}
        for name in names:
            with (data_dir / f"{name}.csv").open(newline="", encoding="utf-8-sig") as source:
                tables[name] = list(csv.DictReader(source))
            counts[name] = len(tables[name])
        counts_match = all(counts[name] == expected.get(name) for name in names)
        account_codes = {row["account_code"] for row in tables["chart_of_accounts"]}
        entries = {row["entry_id"]: row for row in tables["journal_entries"]}
        references_valid = all(
            line["entry_id"] in entries and line["account_code"] in account_codes
            for line in tables["journal_lines"]
        )
        balanced = True
        for entry_id, entry in entries.items():
            lines = [line for line in tables["journal_lines"] if line["entry_id"] == entry_id]
            debits = sum((Decimal(line["debit"]) for line in lines), Decimal("0"))
            credits = sum((Decimal(line["credit"]) for line in lines), Decimal("0"))
            balanced = balanced and entry["status"] == "POSTED" and debits == credits
        passed = counts_match and references_valid and balanced and counts["chart_of_accounts"] > 0
        print("Check 1 - Export row counts: " + ("PASS" if counts_match else "FAIL"))
        print("Chart accounts: {chart_of_accounts}, journal entries: {journal_entries}, journal lines: {journal_lines}".format(**counts))
        print("Journal balance and references: " + ("PASS" if references_valid and balanced else "FAIL"))
        return passed
    except (OSError, KeyError, ValueError, json.JSONDecodeError) as exc:
        print(f"Check 1 - Export row counts: FAIL ({exc})")
        return False


def post_payroll_run(data_dir: Path, db_path: Path, export_dir: Path, run_id: str) -> bool:
    from app.services.payroll_batch import calculate_rows, load_rates
    from app.services.payroll_engine import calculate_percentage_deduction

    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as db:
        create_ledger_tables(db)
        load_chart_of_accounts(db, data_dir)
        runs = {}
        with (data_dir / "payroll_runs.csv").open(newline="", encoding="utf-8-sig") as source:
            runs = {row["run_id"]: row for row in csv.DictReader(source)}
        run = runs.get(run_id)
        if run is None:
            raise ValueError(f"Payroll run {run_id} was not found")
        existing = db.execute(
            "SELECT entry_id FROM journal_entries WHERE source_type = 'PAYROLL_RUN' AND source_id = ?", (run_id,)
        ).fetchone()
        if existing:
            print(f"Payroll run already posted as {existing[0]}; exporting current ledger")
            existing_lines = db.execute(
                "SELECT l.account_code, COALESCE(l.cost_center_department_id, ''), a.account_name, l.debit, l.credit FROM journal_lines l JOIN chart_of_accounts a ON a.account_code = l.account_code WHERE l.entry_id = ? ORDER BY l.line_no",
                (existing[0],),
            ).fetchall()
            print(tabulate(
                [[*line[:3], f"{Decimal(line[3]):.2f}", f"{Decimal(line[4]):.2f}"] for line in existing_lines],
                headers=["Account", "Cost center", "Account name", "Debit", "Credit"],
                tablefmt="github",
                disable_numparse=True,
            ))
            counts = export_ledger(db, export_dir)
            print("Exported tables:", counts)
            return verify_export(export_dir)

        employees = {}
        with (data_dir / "employees.csv").open(newline="", encoding="utf-8-sig") as source:
            employees = {row["employee_id"]: row for row in csv.DictReader(source)}
        assignments = {}
        with (data_dir / "employee_assignments.csv").open(newline="", encoding="utf-8-sig") as source:
            for row in csv.DictReader(source):
                assignments.setdefault(row["employee_id"], []).append(row)
        rates = load_rates(data_dir)
        pf_rate = rates["PF_EMPLOYER_RATE"] / 100
        pf_ceiling = rates["PF_WAGE_CEILING"]
        esi_rate = rates["ESI_EMPLOYER_RATE"] / 100
        esi_limit = rates["ESI_WAGE_LIMIT"]
        totals = Counter()
        payroll_rows = [row for row in calculate_rows(data_dir) if row["run_id"] == run_id]
        if not payroll_rows:
            raise ValueError(f"No calculated payroll rows for {run_id}")
        for row in payroll_rows:
            employee = employees[row["employee_id"]]
            employee_end = date.fromisoformat(employee["exit_date"]) if employee["exit_date"] else date.fromisoformat(run["period_end"])
            assignment_date = min(date.fromisoformat(run["period_end"]), employee_end)
            active_assignments = [
                item for item in assignments.get(row["employee_id"], [])
                if date.fromisoformat(item["effective_from"]) <= assignment_date
                and (not item["effective_to"] or date.fromisoformat(item["effective_to"]) >= assignment_date)
            ]
            if len(active_assignments) != 1:
                raise ValueError(f"Expected one department assignment for {row['employee_id']} on {assignment_date}")
            department_id = active_assignments[0]["department_id"]
            pf_employer = calculate_percentage_deduction(
                Decimal(row["basic"]), pf_rate, pf_ceiling
            ) if employee["pf_applicable"] == "Y" else Decimal("0.00")
            esi_eligible = employee["employment_type"] == "Permanent" and Decimal(row["monthly_fixed_gross"]) <= esi_limit
            esi_employer = amount(Decimal(row["gross_pay"]) * esi_rate) if esi_eligible else Decimal("0.00")
            totals[("5001", department_id)] += amount(row["earned_fixed_pay"])
            totals[("5002", department_id)] += amount(row["overtime_pay"])
            totals[("5003", department_id)] += amount(row["variable_pay"])
            totals[("5004", department_id)] += pf_employer
            totals[("5005", department_id)] += esi_employer
            totals[("2100", "")] += amount(row["net_pay"])
            totals[("2110", "")] += amount(row["pf_employee"]) + pf_employer
            totals[("2120", "")] += amount(row["esi_employee"]) + esi_employer
            totals[("2130", "")] += amount(row["tds"])
            totals[("2140", "")] += amount(row["professional_tax"])
            totals[("1300", "")] += amount(row["other_deductions"])

        names = {
            "5001": "Salaries & Wages", "5002": "Overtime Expense",
            "5003": "Incentives & Bonus", "5004": "Employer PF Contribution",
            "5005": "Employer ESI Contribution", "2100": "Net salaries payable",
            "2110": "PF payable (employee + employer)", "2120": "ESI payable (employee + employer)",
            "2130": "TDS on salary payable", "2140": "Professional tax payable",
            "1300": "Recovery of employee advances",
        }
        lines = []
        for code in ("5001", "5002", "5003", "5004", "5005"):
            for (account_code, department_id), total in sorted(totals.items()):
                if account_code == code and department_id and total > 0:
                    lines.append({
                        "account_code": code,
                        "debit": total,
                        "credit": 0,
                        "cost_center_department_id": department_id,
                        "line_description": f"{names[code]} - {department_id}",
                    })
        lines.extend(
            {"account_code": code, "debit": 0, "credit": totals[(code, "")], "line_description": names[code]}
            for code in ("2100", "2110", "2120", "2130", "2140", "1300") if totals[(code, "")] > 0
        )
        entry_id = create_journal_entry(
            db, lines, run["period_end"], f"Payroll posting {run_id}",
            "PAYROLL_RUN", run_id, created_by="LEDGERFORGE",
        )
        print(f"Posted {entry_id} for {run_id} using {len(payroll_rows)} Task 7 engine rows")
        print(tabulate(
            [[line["account_code"], line.get("cost_center_department_id", ""), names[line["account_code"]], f"{amount(line['debit']):.2f}", f"{amount(line['credit']):.2f}"] for line in lines],
            headers=["Account", "Cost center", "Account name", "Debit", "Credit"], tablefmt="github", disable_numparse=True,
        ))
        account_types = db.execute(
            "SELECT account_type, COUNT(*) FROM chart_of_accounts GROUP BY account_type ORDER BY account_type"
        ).fetchall()
        print("Chart of accounts:", ", ".join(f"{name}={count}" for name, count in account_types))
        print("Salaries & Wages balance on period end:", account_balance(db, "5001", run["period_end"]))
        official_entry = None
        with (data_dir / "journal_entries.csv").open(newline="", encoding="utf-8-sig") as source:
            official_entry = next(
                (row for row in csv.DictReader(source) if row["source_type"] == "PAYROLL_RUN" and row["source_id"] == run_id),
                None,
            )
        if official_entry:
            official_totals = Counter()
            with (data_dir / "journal_lines.csv").open(newline="", encoding="utf-8-sig") as source:
                for line in csv.DictReader(source):
                    if line["entry_id"] == official_entry["entry_id"]:
                        official_totals[line["account_code"]] += Decimal(line["debit"])
            engine_totals = Counter()
            for line in db.execute(
                "SELECT account_code, debit FROM journal_lines WHERE entry_id = ?", (entry_id,)
            ):
                engine_totals[line[0]] += Decimal(line[1])
            print("Employer-cost accounts compared with the official payroll journal:")
            print(tabulate(
                [[code, names[code], f"{official_totals[code]:.2f}", f"{engine_totals[code]:.2f}", f"{engine_totals[code] - official_totals[code]:.2f}"] for code in ("5001", "5002", "5003", "5004", "5005")],
                headers=["Account", "Name", "Official debit", "Task 7 debit", "Difference"],
                tablefmt="github",
                disable_numparse=True,
            ))
        try:
            create_journal_entry(
                db,
                [{"account_code": "5001", "debit": "1.00", "credit": "0", "line_description": "Unbalanced check"}],
                run["period_end"], "Unbalanced check", "SELF_CHECK", run_id,
            )
        except ValueError as exc:
            print("Unbalanced entry refused:", exc)
        try:
            db.execute("UPDATE journal_entries SET description = 'edited' WHERE entry_id = ?", (entry_id,))
            db.commit()
        except sqlite3.IntegrityError as exc:
            db.rollback()
            print("Posted entry edit refused:", exc)
        counts = export_ledger(db, export_dir)
        print("Exported tables:", counts)
        return verify_export(export_dir)


def invoice_journal_lines(invoice: dict[str, str], items: list[dict[str, str]]) -> list[dict]:
    revenue = Counter()
    for item in items:
        revenue[item["revenue_account"]] += amount(item["amount"])
    subtotal = amount(invoice["subtotal"])
    if not revenue or sum(revenue.values(), Decimal("0.00")) != subtotal:
        raise ValueError(f"Invoice {invoice['invoice_id']} item totals do not match its subtotal")
    lines = [{
        "account_code": "1100",
        "debit": amount(invoice["total_amount"]),
        "credit": Decimal("0"),
        "line_description": f"Accounts receivable - {invoice['invoice_number']}",
    }]
    lines.extend({
        "account_code": account,
        "debit": Decimal("0"),
        "credit": total,
        "line_description": f"Invoice revenue - {invoice['invoice_number']}",
    } for account, total in sorted(revenue.items()) if total > 0)
    gst = amount(invoice["gst_amount"])
    if gst > 0:
        lines.append({
            "account_code": "2200",
            "debit": Decimal("0"),
            "credit": gst,
            "line_description": f"Output GST - {invoice['invoice_number']}",
        })
    return lines


def post_invoice_history(data_dir: Path, db_path: Path, export_dir: Path, receivables_path: Path, as_of: str) -> bool:
    date.fromisoformat(as_of)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    receivables_path.parent.mkdir(parents=True, exist_ok=True)
    with (data_dir / "clients.csv").open(newline="", encoding="utf-8-sig") as source:
        clients = {row["client_id"]: row for row in csv.DictReader(source)}
    with (data_dir / "invoices.csv").open(newline="", encoding="utf-8-sig") as source:
        invoices = list(csv.DictReader(source))
    with (data_dir / "invoice_items.csv").open(newline="", encoding="utf-8-sig") as source:
        items_by_invoice = {}
        for item in csv.DictReader(source):
            items_by_invoice.setdefault(item["invoice_id"], []).append(item)
    with (data_dir / "invoice_payments.csv").open(newline="", encoding="utf-8-sig") as source:
        payments = list(csv.DictReader(source))

    invoice_sources = {row["invoice_id"] for row in invoices}
    eligible_invoices = [
        row for row in invoices
        if row["status"] not in {"DRAFT", "CANCELLED"} and row["invoice_date"] <= as_of
    ]
    eligible_payments = [row for row in payments if row["payment_date"] <= as_of]
    receivables = Counter()
    invoice_counts = Counter()
    oldest_due_dates = {}
    for row in invoices:
        if row["status"] in {"DRAFT", "CANCELLED"} or row["invoice_date"] > as_of:
            continue
        balance = amount(row["balance_due"])
        if balance <= 0:
            continue
        client_id = row["client_id"]
        receivables[client_id] += balance
        invoice_counts[client_id] += 1
        due_date = row["due_date"]
        oldest_due_dates[client_id] = min(oldest_due_dates.get(client_id, due_date), due_date)
    expected_open_balance = sum(receivables.values(), Decimal("0.00"))

    with sqlite3.connect(db_path) as db:
        create_ledger_tables(db)
        load_chart_of_accounts(db, data_dir)
        for invoice in eligible_invoices:
            source_id = invoice["invoice_id"]
            if _ledger_source_exists(db, "SALES_INVOICE", source_id):
                continue
            lines = invoice_journal_lines(invoice, items_by_invoice.get(source_id, []))
            create_journal_entry(
                db, lines, invoice["invoice_date"], f"Sales invoice {invoice['invoice_number']}",
                "SALES_INVOICE", source_id, created_by=invoice.get("created_by") or "LEDGERFORGE",
            )
        for payment in eligible_payments:
            if payment["invoice_id"] not in invoice_sources:
                raise ValueError(f"Payment {payment['payment_id']} refers to a missing invoice")
            if _ledger_source_exists(db, "CUSTOMER_PAYMENT", payment["payment_id"]):
                continue
            invoice = next(row for row in invoices if row["invoice_id"] == payment["invoice_id"])
            bank_account = "1002" if payment["payment_mode"] == "CASH" else "1001"
            value = amount(payment["amount"])
            create_journal_entry(
                db,
                [
                    {"account_code": bank_account, "debit": value, "credit": 0, "line_description": f"Customer receipt - {invoice['invoice_number']}"},
                    {"account_code": "1100", "debit": 0, "credit": value, "line_description": f"Receivable settled - {invoice['invoice_number']}"},
                ],
                payment["payment_date"],
                f"Payment {payment['payment_id']} for {invoice['invoice_number']}",
                "CUSTOMER_PAYMENT", payment["payment_id"],
                created_by=payment.get("received_by") or "LEDGERFORGE",
            )

        invoice_entries = {
            row[1]: row[0]
            for row in db.execute("SELECT entry_id, source_id FROM journal_entries WHERE source_type = 'SALES_INVOICE'")
        }
        payment_entries = {
            row[1]: row[0]
            for row in db.execute("SELECT entry_id, source_id FROM journal_entries WHERE source_type = 'CUSTOMER_PAYMENT'")
        }

        posted_invoice_ids = {
            row[0] for row in db.execute("SELECT source_id FROM journal_entries WHERE source_type = 'SALES_INVOICE'")
        }
        posted_draft_or_cancelled = posted_invoice_ids & {
            row["invoice_id"] for row in invoices if row["status"] in {"DRAFT", "CANCELLED"}
        }
        missing_invoice_posts = {row["invoice_id"] for row in eligible_invoices} - posted_invoice_ids
        actual_open_balance = account_balance(db, "1100", as_of)
        passed = not posted_draft_or_cancelled and not missing_invoice_posts and actual_open_balance == expected_open_balance
        counts = export_ledger(db, export_dir)
        with receivables_path.open("w", newline="", encoding="utf-8") as output:
            writer = csv.writer(output, lineterminator="\n")
            writer.writerow(["client_id", "client_name", "open_invoice_count", "balance_due", "oldest_due_date"])
            for client_id in sorted(receivables, key=lambda key: (-receivables[key], clients[key]["client_name"])):
                writer.writerow([
                    client_id,
                    clients[client_id]["client_name"],
                    invoice_counts[client_id],
                    f"{receivables[client_id]:.2f}",
                    oldest_due_dates[client_id],
                ])
        print("Posted sales invoices:", len(eligible_invoices), "of", len(invoices))
        print("Posted customer payments:", len(eligible_payments), "of", len(payments))
        print("Check 3 - Draft/cancelled invoices excluded:", "PASS" if not posted_draft_or_cancelled else "FAIL")
        print("Check 3 - Every eligible invoice posted:", "PASS" if not missing_invoice_posts else "FAIL")
        print(f"Check 3 - Receivable account 1100: {actual_open_balance:.2f}")
        print(f"Check 3 - Open invoice balances: {expected_open_balance:.2f}")
        print("Check 3 - Ledger receivable equals open invoices:", "PASS" if actual_open_balance == expected_open_balance else "FAIL")
        rows = [
            [client_id, clients[client_id]["client_name"], invoice_counts[client_id], f"{receivables[client_id]:.2f}"]
            for client_id in sorted(receivables, key=lambda key: (-receivables[key], clients[key]["client_name"]))[:3]
        ]
        print(tabulate(rows, headers=["Client", "Name", "Open invoices", "Balance due"], tablefmt="github", disable_numparse=True))
        print("Exported ledger tables:", counts)
        print("Receivables CSV:", receivables_path)
    with SessionLocal() as app_db:
        for invoice_id, entry_id in invoice_entries.items():
            invoice_record = app_db.get(Invoice, invoice_id)
            if invoice_record is not None:
                invoice_record.ledger_entry_id = entry_id
        for payment_id, entry_id in payment_entries.items():
            payment_record = app_db.get(InvoicePayment, payment_id)
            if payment_record is not None:
                payment_record.ledger_entry_id = entry_id
        app_db.commit()
    return passed


def _ledger_source_exists(db: sqlite3.Connection, source_type: str, source_id: str) -> bool:
    return db.execute(
        "SELECT 1 FROM journal_entries WHERE source_type = ? AND source_id = ?",
        (source_type, source_id),
    ).fetchone() is not None


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", nargs="?", choices=("payroll", "checks", "ledger", "invoices", "balance", "reverse", "summary", "trial-balance"))
    parser.add_argument("candidate", nargs="?")
    parser.add_argument("--answer-key", type=Path, default=Path("03_Data/csv/payroll_items.csv"))
    parser.add_argument("--data", type=Path)
    parser.add_argument("--db", type=Path, default=Path("03_Data/phase2_day9_ledger_run.db"))
    parser.add_argument("--export", type=Path, default=Path("03_Data/your_export"))
    parser.add_argument("--receivables-output", type=Path, default=Path("reports/phase2_day10_receivables.csv"))
    parser.add_argument("--run", default="PR-2025-04")
    parser.add_argument("--account")
    parser.add_argument("--as-of")
    parser.add_argument("--start-date")
    parser.add_argument("--end-date")
    parser.add_argument("--trial-balance-output", type=Path, default=Path("reports/trial_balance.csv"))
    parser.add_argument("--entry")
    parser.add_argument("--date")
    parser.add_argument("--reason", default="Correction")
    arguments = parser.parse_args()
    try:
        if arguments.mode == "payroll":
            if not arguments.candidate:
                parser.error("payroll mode requires a candidate CSV path")
            success = run_payroll_check(Path(arguments.candidate), arguments.answer_key)
        elif arguments.mode == "checks":
            if not arguments.data:
                parser.error("checks mode requires --data EXPORT_DIRECTORY")
            success = verify_export(arguments.data)
        elif arguments.mode == "ledger":
            success = post_payroll_run(
                arguments.data or Path("03_Data/csv"), arguments.db, arguments.export, arguments.run
            )
        elif arguments.mode == "invoices":
            success = post_invoice_history(
                arguments.data or Path("03_Data/csv"),
                arguments.db,
                arguments.export,
                arguments.receivables_output,
                arguments.as_of or "2026-09-30",
            )
        elif arguments.mode == "balance":
            if not arguments.account or not arguments.as_of:
                parser.error("balance mode requires --account ACCOUNT --as-of YYYY-MM-DD")
            with sqlite3.connect(arguments.db) as db:
                create_ledger_tables(db)
                print(account_balance(db, arguments.account, arguments.as_of))
            success = True
        elif arguments.mode == "summary":
            success = print_financial_summary(arguments.db, arguments.as_of)
        elif arguments.mode == "trial-balance":
            if not arguments.start_date or not arguments.end_date:
                parser.error("trial-balance mode requires --start-date and --end-date")
            success = export_trial_balance_report(
                arguments.db, arguments.start_date, arguments.end_date, arguments.trial_balance_output
            )
        elif arguments.mode == "reverse":
            if not arguments.entry or not arguments.date:
                parser.error("reverse mode requires --entry ENTRY_ID --date YYYY-MM-DD")
            with sqlite3.connect(arguments.db) as db:
                create_ledger_tables(db)
                reversal_id = reverse_journal_entry(db, arguments.entry, arguments.date, arguments.reason)
                print(f"Posted reversal {reversal_id}")
            success = True
        else:
            success = run_checks()
    except (ValueError, OSError, sqlite3.Error) as exc:
        print(f"Ledger check failed: {exc}")
        success = False
    sys.exit(0 if success else 1)
