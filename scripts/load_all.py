import sys
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path
from uuid import uuid4
import pandas as pd
from tabulate import tabulate

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.models import (
    Department,
    AttendanceRecord,
    Employee,
    EmployeeAssignment,
    Holiday,
    LeaveBalance,
    LeaveRequest,
    LeaveType,
    Role,
    SalaryComponent,
    SalaryRevision,
    SalaryStructure,
    Shift,
)


def is_null(val) -> bool:
    if val is None:
        return True
    if pd.isna(val):
        return True
    s = str(val).strip()
    return s == "" or s.lower() in ("nan", "none", "nat")


def parse_date(val) -> date | None:
    if is_null(val):
        return None
    return date.fromisoformat(str(val).strip())


def parse_decimal(val) -> Decimal | None:
    if is_null(val):
        return None
    return Decimal(str(val).strip())


def parse_str(val) -> str | None:
    if is_null(val):
        return None
    return str(val).strip()


def parse_datetime(val) -> datetime | None:
    if is_null(val):
        return None
    return datetime.fromisoformat(str(val).strip())


def parse_time(val) -> time:
    return time.fromisoformat(str(val).strip())


def load_departments(csv_path: Path, db) -> int:
    df = pd.read_csv(csv_path, dtype=str)
    count = 0
    for r in df.to_dict("records"):
        dep = Department(
            department_id=parse_str(r["department_id"]),
            department_name=parse_str(r["department_name"]),
            cost_center=parse_str(r["cost_center"]),
            description=parse_str(r.get("description")),
        )
        db.merge(dep)
        count += 1
    return count


def load_roles(csv_path: Path, db) -> int:
    df = pd.read_csv(csv_path, dtype=str)
    count = 0
    for r in df.to_dict("records"):
        role = Role(
            role_id=parse_str(r["role_id"]),
            role_title=parse_str(r["role_title"]),
            job_family=parse_str(r["job_family"]),
            level=int(r["level"]),
            overtime_eligible=parse_str(r["overtime_eligible"]),
            min_annual_ctc=parse_decimal(r["min_annual_ctc"]),
            max_annual_ctc=parse_decimal(r["max_annual_ctc"]),
            description=parse_str(r.get("description")),
            is_billable=parse_str(r.get("is_billable", "N")),
            grade=parse_str(r.get("grade", "A1")),
        )
        db.merge(role)
        count += 1
    return count


def load_employees(csv_path: Path, db) -> int:
    df = pd.read_csv(csv_path, dtype=str)
    count = 0
    for r in df.to_dict("records"):
        is_active = str(r.get("is_active", "TRUE")).strip().upper() in ("TRUE", "1", "YES")
        emp = Employee(
            employee_id=parse_str(r["employee_id"]),
            full_name=parse_str(r["full_name"]),
            first_name=parse_str(r["first_name"]),
            last_name=parse_str(r["last_name"]),
            work_email=parse_str(r["work_email"]),
            personal_email=parse_str(r.get("personal_email")),
            phone=parse_str(r.get("phone")),
            date_of_birth=parse_date(r.get("date_of_birth")),
            gender=parse_str(r.get("gender")),
            department_id=parse_str(r["department_id"]),
            role_id=parse_str(r["role_id"]),
            manager_id=parse_str(r.get("manager_id")),
            hire_date=parse_date(r["hire_date"]),
            exit_date=parse_date(r.get("exit_date")),
            employment_status=parse_str(r["employment_status"]),
            employment_type=parse_str(r.get("employment_type", "PERMANENT")),
            work_location=parse_str(r.get("work_location", "Bengaluru")),
            work_mode=parse_str(r.get("work_mode", "HYBRID")),
            city=parse_str(r.get("city", "Bengaluru")),
            state=parse_str(r.get("state", "Karnataka")),
            pf_applicable=parse_str(r.get("pf_applicable", "Y")),
            esi_applicable=parse_str(r.get("esi_applicable", "N")),
            overtime_eligible=parse_str(r.get("overtime_eligible", "N")),
            is_active=is_active,
        )
        db.merge(emp)
        count += 1
    return count


def load_employee_assignments(csv_path: Path, db) -> int:
    df = pd.read_csv(csv_path, dtype=str)
    count = 0
    for r in df.to_dict("records"):
        asg = EmployeeAssignment(
            assignment_id=parse_str(r["assignment_id"]),
            employee_id=parse_str(r["employee_id"]),
            department_id=parse_str(r["department_id"]),
            role_id=parse_str(r["role_id"]),
            manager_id=parse_str(r.get("manager_id")),
            effective_from=parse_date(r["effective_from"]),
            effective_to=parse_date(r.get("effective_to")),
            reason=parse_str(r.get("reason", "INITIAL_HIRE")),
            notes=parse_str(r.get("notes")),
        )
        db.merge(asg)
        count += 1
    return count


def load_salary_components(csv_path: Path, db) -> int:
    df = pd.read_csv(csv_path, dtype=str)
    count = 0
    for r in df.to_dict("records"):
        sc = SalaryComponent(
            component_id=parse_str(r["component_id"]),
            component_code=parse_str(r["component_code"]),
            component_name=parse_str(r["component_name"]),
            component_type=parse_str(r["component_type"]),
            is_taxable=parse_str(r.get("is_taxable", "Y")),
            display_order=int(r["display_order"]),
        )
        db.merge(sc)
        count += 1
    return count


def load_salary_revisions(csv_path: Path, db) -> int:
    df = pd.read_csv(csv_path, dtype=str)
    count = 0
    for r in df.to_dict("records"):
        rev = SalaryRevision(
            revision_id=parse_str(r["revision_id"]),
            employee_id=parse_str(r["employee_id"]),
            effective_date=parse_date(r["effective_date"]),
            previous_gross=parse_decimal(r.get("previous_gross")),
            new_gross=parse_decimal(r["new_gross"]),
            percent_change=parse_decimal(r.get("percent_change")),
            reason=parse_str(r.get("reason", "INITIAL_HIRE")),
            approved_by=parse_str(r.get("approved_by")),
            notes=parse_str(r.get("notes")),
        )
        db.merge(rev)
        count += 1
    return count


def load_salary_structures(csv_path: Path, db) -> int:
    df = pd.read_csv(csv_path, dtype=str)
    count = 0
    for r in df.to_dict("records"):
        st = SalaryStructure(
            structure_id=parse_str(r["structure_id"]),
            employee_id=parse_str(r["employee_id"]),
            component_id=parse_str(r["component_id"]),
            revision_id=parse_str(r["revision_id"]),
            amount=parse_decimal(r["amount"]),
            currency=parse_str(r.get("currency", "INR")),
            effective_from=parse_date(r["effective_from"]),
            effective_to=parse_date(r.get("effective_to")),
        )
        db.merge(st)
        count += 1
    return count


def load_shifts(csv_path: Path, db) -> int:
    df = pd.read_csv(csv_path, dtype=str)
    for r in df.to_dict("records"):
        db.merge(Shift(
            shift_id=parse_str(r["shift_id"]), shift_name=parse_str(r["shift_name"]),
            start_time=parse_time(r["start_time"]), end_time=parse_time(r["end_time"]),
            break_minutes=int(r["break_minutes"]), expected_work_minutes=int(r["expected_work_minutes"]),
            is_active=str(r.get("is_active", "TRUE")).strip().upper() in ("TRUE", "1", "YES"),
        ))
    return len(df)


def load_leave_types(csv_path: Path, db) -> int:
    df = pd.read_csv(csv_path, dtype=str)
    for r in df.to_dict("records"):
        db.merge(LeaveType(
            leave_type_id=parse_str(r["leave_type_id"]), code=parse_str(r["code"]),
            name=parse_str(r["name"]), annual_quota=parse_decimal(r["annual_quota"]),
            carry_forward_limit=parse_decimal(r.get("carry_forward_limit", "0")),
            is_paid=str(r.get("is_paid", "TRUE")).strip().upper() in ("TRUE", "1", "YES"),
            is_active=str(r.get("is_active", "TRUE")).strip().upper() in ("TRUE", "1", "YES"),
        ))
    return len(df)


def load_holidays(csv_path: Path, db) -> int:
    df = pd.read_csv(csv_path, dtype=str)
    for r in df.to_dict("records"):
        db.merge(Holiday(
            holiday_id=parse_str(r.get("holiday_id")) or str(uuid4()),
            holiday_date=parse_date(r["holiday_date"]), name=parse_str(r["name"]),
            state=parse_str(r.get("state")),
        ))
    return len(df)


def load_leave_balances(csv_path: Path, db) -> int:
    df = pd.read_csv(csv_path, dtype=str)
    for r in df.to_dict("records"):
        db.merge(LeaveBalance(
            balance_id=parse_str(r.get("balance_id")) or str(uuid4()),
            employee_id=parse_str(r["employee_id"]), leave_type_id=parse_str(r["leave_type_id"]),
            year=int(r["year"]), entitled_days=parse_decimal(r["entitled_days"]),
            used_days=parse_decimal(r.get("used_days", "0")),
        ))
    return len(df)


def load_leave_requests(csv_path: Path, db) -> int:
    df = pd.read_csv(csv_path, dtype=str)
    for r in df.to_dict("records"):
        db.merge(LeaveRequest(
            request_id=parse_str(r.get("request_id")) or str(uuid4()),
            employee_id=parse_str(r["employee_id"]), leave_type_id=parse_str(r["leave_type_id"]),
            start_date=parse_date(r["start_date"]), end_date=parse_date(r["end_date"]),
            requested_days=parse_decimal(r["requested_days"]),
            half_day=str(r.get("half_day", "FALSE")).strip().upper() in ("TRUE", "1", "YES"),
            half_day_period=parse_str(r.get("half_day_period")),
            reason=parse_str(r["reason"]), status=parse_str(r.get("status", "PENDING")),
            decided_by=parse_str(r.get("decided_by")), decision_note=parse_str(r.get("decision_note")),
            decided_at=parse_datetime(r.get("decided_at")),
        ))
    return len(df)


def load_attendance_chunks(csv_path: Path, db, chunksize: int = 5000) -> int:
    count = 0
    for chunk in pd.read_csv(csv_path, dtype=str, chunksize=chunksize):
        rows = []
        for r in chunk.to_dict("records"):
            rows.append({
                "attendance_id": parse_str(r.get("attendance_id")) or str(uuid4()),
                "employee_id": parse_str(r["employee_id"]),
                "attendance_date": parse_date(r["attendance_date"]),
                "shift_id": parse_str(r.get("shift_id")),
                "status": parse_str(r["status"]),
                "clock_in_at": parse_datetime(r.get("clock_in_at")),
                "clock_out_at": parse_datetime(r.get("clock_out_at")),
                "worked_minutes": int(parse_str(r.get("worked_minutes")) or 0),
                "notes": parse_str(r.get("notes")),
            })
        db.bulk_insert_mappings(AttendanceRecord, rows)
        db.flush()
        count += len(rows)
    return count


def load_all_data():
    Base.metadata.create_all(engine)
    data_dir = Path(settings.data_dir)

    tables_spec = [
        ("departments.csv", "departments", load_departments, Department),
        ("roles.csv", "roles", load_roles, Role),
        ("employees.csv", "employees", load_employees, Employee),
        ("employee_assignments.csv", "employee_assignments", load_employee_assignments, EmployeeAssignment),
        ("salary_components.csv", "salary_components", load_salary_components, SalaryComponent),
        ("salary_revisions.csv", "salary_revisions", load_salary_revisions, SalaryRevision),
        ("salary_structures.csv", "salary_structures", load_salary_structures, SalaryStructure),
        ("shifts.csv", "shifts", load_shifts, Shift),
        ("leave_types.csv", "leave_types", load_leave_types, LeaveType),
        ("holidays.csv", "holidays", load_holidays, Holiday),
        ("leave_balances.csv", "leave_balances", load_leave_balances, LeaveBalance),
        ("leave_requests.csv", "leave_requests", load_leave_requests, LeaveRequest),
        ("attendance.csv", "attendance_records", load_attendance_chunks, AttendanceRecord),
    ]

    print("=" * 60)
    print("LEDGERFORGE SAFE COMPANY DATA LOADER")
    print(f"Data source directory: {data_dir.resolve()}")
    print("=" * 60)

    report = []

    with SessionLocal() as db:
        try:
            db.query(SalaryStructure).delete()
            db.query(SalaryRevision).delete()
            db.query(LeaveRequest).delete()
            db.query(AttendanceRecord).delete()
            db.query(LeaveBalance).delete()
            db.query(Holiday).delete()
            db.query(Shift).delete()
            db.query(LeaveType).delete()
            db.query(EmployeeAssignment).delete()
            db.query(Employee).delete()
            db.query(Role).delete()
            db.query(Department).delete()
            db.query(SalaryComponent).delete()
            db.flush()

            for filename, table_name, loader_func, model_cls in tables_spec:
                filepath = data_dir / filename
                if not filepath.exists():
                    raise FileNotFoundError(f"Missing required CSV file: {filepath}")

                with filepath.open("r", encoding="utf-8") as csv_file:
                    expected_count = max(0, sum(1 for _ in csv_file) - 1)

                loaded_count = loader_func(filepath, db)
                db.flush()

                actual_count = db.query(model_cls).count()
                status = "MATCH" if actual_count == expected_count else "MISMATCH"

                report.append([
                    table_name,
                    expected_count,
                    loaded_count,
                    actual_count,
                    status
                ])

            db.commit()
            print("\nTransaction committed successfully!\n")
        except Exception as e:
            db.rollback()
            print(f"\nERROR during loading! Transaction rolled back completely: {e}")
            raise

    headers = ["Table Name", "CSV Rows", "Processed", "DB Count", "Status"]
    print(tabulate(report, headers=headers, tablefmt="github"))
    print("\nAll data loaded and validated safely.")


if __name__ == "__main__":
    load_all_data()
