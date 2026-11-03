import argparse
import csv
import sqlite3
from pathlib import Path

from tabulate import tabulate

from app.database import Base, SessionLocal, engine
from app.config import settings
from app.services.payroll_service import check2_reconciliation
from verify_ledgerforge import create_ledger_tables, export_ledger


FIELDS = [
    "run_id", "period_start", "period_end", "status", "employees_paid", "journal_entry_id", "payment_entry_id",
    "expected_employer_cost", "ledger_debit_net_of_reversal", "ledger_credit_net_of_reversal",
    "difference", "expected_net_pay", "payment_debit_net_of_reversal", "payment_credit_net_of_reversal",
    "payment_matches", "matches",
]


def write_report(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row[field] for field in FIELDS})


def main() -> None:
    parser = argparse.ArgumentParser(description="Reconcile each processed payroll run to its linked ledger entry")
    parser.add_argument("--output", type=Path, default=Path("reports/phase3_day12_payroll_check2.csv"))
    parser.add_argument("--export-dir", type=Path, default=Path("03_Data/your_export"))
    args = parser.parse_args()
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        rows = check2_reconciliation(db)
    write_report(args.output, rows)
    with sqlite3.connect(settings.ledger_db_path) as ledger:
        create_ledger_tables(ledger)
        counts = export_ledger(ledger, args.export_dir)
    table = [[
        row["run_id"], row["status"], row["employees_paid"], row["journal_entry_id"] or "MISSING",
        row["payment_entry_id"] or "—", f"{row['expected_employer_cost']:.2f}",
        f"{row['ledger_debit_net_of_reversal']:.2f}", f"{row['ledger_credit_net_of_reversal']:.2f}",
        f"{row['difference']:.2f}", f"{row['expected_net_pay']:.2f}",
        f"{row['payment_debit_net_of_reversal']:.2f}", f"{row['payment_credit_net_of_reversal']:.2f}",
        "PASS" if row["payment_matches"] else "FAIL", "PASS" if row["matches"] else "FAIL",
    ] for row in rows]
    print(tabulate(table, headers=[
        "Run", "Status", "Employees", "Payroll JE", "Payment JE", "Payroll cost",
        "Debit", "Credit", "Diff", "Net pay", "Pay debit", "Pay credit", "Payment", "Check 2",
    ], tablefmt="github", disable_numparse=True))
    passed = len(rows) == 18 and all(row["matches"] for row in rows)
    print(f"Check 2 - Payroll to ledger: {'PASS' if passed else 'FAIL'} ({sum(row['matches'] for row in rows)}/{len(rows)} runs)")
    print(f"Report: {args.output}")
    print(f"Ledger export: {args.export_dir} ({counts})")
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
