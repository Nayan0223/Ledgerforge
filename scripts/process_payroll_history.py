import argparse
import csv
from datetime import date
from pathlib import Path

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.schemas import PayrollRunApprove, PayrollRunCreate
from app.services.payroll_service import approve_run, create_run, pay_run, process_run


def source_runs(data_dir: Path) -> list[dict[str, str]]:
    with (data_dir / "payroll_runs.csv").open(newline="", encoding="utf-8-sig") as source:
        return list(csv.DictReader(source))


def process_all(data_dir: Path) -> int:
    Base.metadata.create_all(engine)
    count = 0
    with SessionLocal() as db:
        for source in source_runs(data_dir):
            run = create_run(db, PayrollRunCreate(
                period_start=date.fromisoformat(source["period_start"]),
                period_end=date.fromisoformat(source["period_end"]),
                pay_date=date.fromisoformat(source["pay_date"]) if source.get("pay_date") else None,
                run_by=source["run_by"],
                idempotency_key=source["idempotency_key"],
            ))
            run = process_run(db, run.run_id)
            run = approve_run(db, run.run_id, source["approved_by"])
            if source["status"] == "PAID":
                run = pay_run(db, run.run_id, date.fromisoformat(source["pay_date"]))
            print(f"{run.run_id}: {run.status}; employees={run.employees_paid}; journal={run.journal_entry_id}")
            count += 1
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description="Process, approve, and pay the supplied 18-month payroll history")
    parser.add_argument("--data-dir", type=Path, default=Path(settings.payroll_data_dir))
    args = parser.parse_args()
    count = process_all(args.data_dir)
    print(f"Processed {count} monthly payroll runs")


if __name__ == "__main__":
    main()
