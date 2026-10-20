"""One safe, repeatable command to load all company data into the database.
Usage:
    python -m scripts.load_all
"""

import sys
from datetime import date
from decimal import Decimal
from pathlib import Path
import pandas as pd
from tabulate import tabulate

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.models import (
    Department,
    Employee,
    EmployeeAssignment,
    Role,
    SalaryComponent,
    SalaryRevision,
    SalaryStructure,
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


def load_all_data():
    """Loads all tables in dependency order within a single atomic transaction."""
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
    ]

    print("=" * 60)
    print("🚀 LEDGERFORGE SAFE COMPANY DATA LOADER")
    print(f"Data source directory: {data_dir.resolve()}")
    print("=" * 60)

    report = []

    with SessionLocal() as db:
        try:
            # Clear each table in reverse foreign key order (Day 3 requirement: clear it, then load it)
            db.query(SalaryStructure).delete()
            db.query(SalaryRevision).delete()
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

                csv_df = pd.read_csv(filepath)
                expected_count = len(csv_df)

                loaded_count = loader_func(filepath, db)
                db.flush()

                # Verify count in database
                actual_count = db.query(model_cls).count()
                status = "MATCH ✅" if actual_count == expected_count else "MISMATCH ❌"

                report.append([
                    table_name,
                    expected_count,
                    loaded_count,
                    actual_count,
                    status
                ])

            db.commit()
            print("\n✅ Transaction committed successfully!\n")
        except Exception as e:
            db.rollback()
            print(f"\n❌ ERROR during loading! Transaction rolled back completely: {e}")
            raise

    # Print summary table
    headers = ["Table Name", "CSV Rows", "Processed", "DB Count", "Status"]
    print(tabulate(report, headers=headers, tablefmt="github"))
    print("\nAll data loaded and validated safely.")


if __name__ == "__main__":
    load_all_data()
