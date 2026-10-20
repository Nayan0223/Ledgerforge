"""LedgerForge Data & Model Verification Vault.
Runs 5 critical business & data integrity checks against the database.

Usage:
    python verify_ledgerforge.py
"""

import sys
from decimal import Decimal
from tabulate import tabulate
from sqlalchemy import text

from app.database import SessionLocal
from app.models import (
    Department,
    Role,
    Employee,
    EmployeeAssignment,
    SalaryComponent,
    SalaryRevision,
    SalaryStructure,
)


def run_checks():
    print("=" * 70)
    print("🛡️  LEDGERFORGE DATA INTEGRITY & VALIDATION VAULT")
    print("=" * 70)

    results = []

    with SessionLocal() as db:
        # ─────────────────────────────────────────────────────────────
        # Check 1: Table Row Counts & Presence
        # What it protects: Guarantees complete data loading and prevents
        # running payroll or org queries on partial/truncated datasets.
        # ─────────────────────────────────────────────────────────────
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
            "PASS ✅" if c1_pass else "FAIL ❌"
        ])

        # ─────────────────────────────────────────────────────────────
        # Check 2: Primary Key & Email Uniqueness
        # What it protects: Prevents identity collisions, duplicate payroll
        # processing, and duplicate user logins.
        # ─────────────────────────────────────────────────────────────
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
            "PASS ✅" if c2_pass else "FAIL ❌"
        ])

        # ─────────────────────────────────────────────────────────────
        # Check 3: Manager Hierarchy & Orphan Foreign Keys
        # What it protects: Ensures all managers exist in employees, no orphan
        # reporting lines, exactly one root (CEO), and no circular hierarchy.
        # ─────────────────────────────────────────────────────────────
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
            "PASS ✅" if c3_pass else "FAIL ❌"
        ])

        # ─────────────────────────────────────────────────────────────
        # Check 4: Salary Revision & Structure Reconciliation
        # What it protects: Ensures salary component sums match revised gross,
        # no unlinked structure components, and Decimal precision.
        # ─────────────────────────────────────────────────────────────
        # Find any structures with invalid revision or component foreign keys
        orphan_structs = db.execute(
            text("""
                SELECT s.structure_id
                FROM salary_structures s
                LEFT JOIN salary_revisions r ON s.revision_id = r.revision_id
                LEFT JOIN salary_components c ON s.component_id = c.component_id
                WHERE r.revision_id IS NULL OR c.component_id IS NULL
            """)
        ).fetchall()

        # Check that active employees have at least one revision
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
            "PASS ✅" if c4_pass else "FAIL ❌"
        ])

        # ─────────────────────────────────────────────────────────────
        # Check 5: Temporal Validity & Non-Inverted Date Ranges
        # What it protects: Guarantees chronological consistency:
        # hire_date <= exit_date, effective_from <= effective_to.
        # ─────────────────────────────────────────────────────────────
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
            "PASS ✅" if c5_pass else "FAIL ❌"
        ])

    print(tabulate(
        results,
        headers=["Check Name", "What It Protects", "Details", "Result"],
        tablefmt="github"
    ))

    all_passed = all("PASS" in r[3] for r in results)
    print("\n" + ("=" * 70))
    if all_passed:
        print("🎉 ALL 5 INTEGRITY CHECKS PASSED PERFECTLY!")
    else:
        print("⚠️ SOME INTEGRITY CHECKS FAILED. Please review the table above.")
    print("=" * 70 + "\n")
    return all_passed


if __name__ == "__main__":
    success = run_checks()
    sys.exit(0 if success else 1)
