"""Compare an API payroll CSV export with the supplied payroll answer-key CSV."""

import argparse
import csv
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path


FIELDS = ("run_id", "employee_id", "gross_pay", "total_deductions", "net_pay")


def load_rows(path: Path, run_id: str | None) -> dict[tuple[str, str], tuple[Decimal, Decimal, Decimal]]:
    rows = {}
    with path.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        missing = set(FIELDS) - set(reader.fieldnames or ())
        if missing:
            raise ValueError(f"{path} is missing required columns: {', '.join(sorted(missing))}")
        for line_number, row in enumerate(reader, start=2):
            if run_id and row["run_id"] != run_id:
                continue
            key = (row["run_id"], row["employee_id"])
            if key in rows:
                raise ValueError(f"Duplicate payroll row {key} in {path} at line {line_number}")
            try:
                rows[key] = tuple(Decimal(row[field]) for field in FIELDS[2:])
            except InvalidOperation as exc:
                raise ValueError(f"Invalid amount in {path} at line {line_number}") from exc
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path, help="CSV downloaded from /api/v1/exports/payroll")
    parser.add_argument("official", type=Path, help="Official payroll answer-key CSV")
    parser.add_argument("--run-id", help="Compare one run only, for example PR-2025-04")
    args = parser.parse_args()

    try:
        exported = load_rows(args.export, args.run_id)
        official = load_rows(args.official, args.run_id)
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    missing = sorted(official.keys() - exported.keys())
    extra = sorted(exported.keys() - official.keys())
    mismatches = [key for key in official.keys() & exported.keys() if official[key] != exported[key]]
    print(f"Official rows: {len(official)}")
    print(f"Exported rows: {len(exported)}")
    print(f"Missing rows: {len(missing)}")
    print(f"Extra rows: {len(extra)}")
    print(f"Amount mismatches: {len(mismatches)}")
    for key in missing[:10]:
        print(f"MISSING {key}")
    for key in extra[:10]:
        print(f"EXTRA {key}")
    for key in mismatches[:10]:
        print(f"MISMATCH {key}: export={exported[key]} official={official[key]}")
    if not missing and not extra and not mismatches:
        print("PASS: payroll export matches the official rows exactly.")
        return 0
    print("FAIL: payroll export does not match the official rows.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
