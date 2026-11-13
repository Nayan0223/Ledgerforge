---
title: "Phase 1: Foundation Report — LedgerForge"
author: "Nayan Bharodiya"
date: "October 2026"
geometry: margin=2cm
fontsize: 11pt
linkcolor: blue
urlcolor: blue
colorlinks: true
header-includes:
  - \usepackage{booktabs}
  - \usepackage{longtable}
  - \usepackage{array}
  - \usepackage{fancyhdr}
  - \pagestyle{fancy}
  - \fancyhead[L]{LedgerForge — Phase 1 Report}
  - \fancyhead[R]{Nayan Bharodiya}
---

# Phase 1: Foundation Report — LedgerForge

**Author:** Nayan Bharodiya  
**Track:** Python & Backend Engineering  
**Phase:** Phase 1 (Days 1 to 5: Foundation)  
**Repository:** <https://github.com/Nayan0223/Ledgerforge>  
**Git Tags:** `v0.0.1` (Day 1 Starter), `phase-1` (Phase 1 Complete)

---

## Task Completion Summary

| Day | Task | Status | Evidence |
|:---:|:------|:------:|:---------|
| **1** | Workspace, First API & Testing | **DONE** | `/health` & `/departments` endpoints live. README with 10 steps. Tag `v0.0.1`. |
| **2** | Company Model & Alembic Migrations | **DONE** | Models: `Department`, `Role`, `Employee`, `EmployeeAssignment`. Alembic migration `dfdf63f603f6`. ER Diagram in `docs/ER_DIAGRAM.md`. |
| **3** | Safe, Repeatable Data Loader | **DONE** | `scripts/load_all.py` loads 745 employees atomically & idempotently. All 5 validation checks pass. |
| **4** | Employee & Team REST API | **DONE** | `GET/POST/PATCH/DELETE /employees`, search, pagination, soft delete, `/employees/{id}/team`. 12 tests. |
| **5** | Salary Structures & Revisions | **DONE** | Date-effective pay history with `Decimal` precision. Boundary-tested raises. 7 salary tests. |

---

## Proof It Works

### 1. Data Integrity Vault — `python verify_ledgerforge.py`

```
======================================================================
LEDGERFORGE DATA INTEGRITY & VALIDATION VAULT
======================================================================
Check 1: Row Counts      Dept=11/11, Roles=58/58, Emp=745/745,
                         Asg=797, Rev=987, Struct=5922       PASS
Check 2: Identity        0 duplicate emails, 0 duplicate IDs PASS
Check 3: Hierarchy       0 orphan managers, 1 root exec      PASS
Check 4: Salary          0 orphan structures, 0 unassigned   PASS
Check 5: Temporal        0 invalid dates, 0 inversions       PASS
======================================================================
ALL 5 INTEGRITY CHECKS PASSED PERFECTLY!
======================================================================
```

### 2. Full Test Suite — `pytest -v`

```
collected 21 items

tests/test_departments.py::test_health                          PASSED
tests/test_departments.py::test_departments_after_seed          PASSED
tests/test_employees.py::test_list_employees_pagination         PASSED
tests/test_employees.py::test_list_employees_no_sensitive_fields PASSED
tests/test_employees.py::test_list_employees_search             PASSED
tests/test_employees.py::test_list_employees_department_filter  PASSED
tests/test_employees.py::test_get_employee_success              PASSED
tests/test_employees.py::test_get_employee_not_found_404        PASSED
tests/test_employees.py::test_create_employee_success           PASSED
tests/test_employees.py::test_create_employee_validation_422    PASSED
tests/test_employees.py::test_update_employee_patch             PASSED
tests/test_employees.py::test_soft_delete_preserves_history     PASSED
tests/test_employees.py::test_get_team_direct_reports           PASSED
tests/test_employees.py::test_get_team_unknown_manager_404      PASSED
tests/test_salary.py::test_get_salary_structure_success         PASSED
tests/test_salary.py::test_salary_structure_not_found_404       PASSED
tests/test_salary.py::test_salary_decimal_precision             PASSED
tests/test_salary.py::test_salary_revisions_history             PASSED
tests/test_salary.py::test_salary_boundary_dates                PASSED
tests/test_salary.py::test_revise_salary_validation             PASSED
tests/test_salary.py::test_revise_salary_closes_old_structures  PASSED

======================== 21 passed in 4.04s ========================
```

---

## What I Learned (In My Own Words)

1. **Date-Effective Historical Modeling**: Real payroll requires strict temporal validity with `effective_from` and `effective_to`. Overwriting records destroys history; closing old structures with `effective_to = new_date - 1 day` lets you reconstruct any past payslip exactly.

2. **Financial Precision with `Decimal`**: Floating-point numbers introduce rounding errors that break accounting. Using Python `Decimal` with SQL `Numeric(14,2)` guarantees cent-level accuracy for Indian payroll allowances.

3. **Transactional Safety & Idempotent Seeding**: Wrapping all CSV imports in a single database transaction ensures zero orphaned rows on failure. Clearing tables in reverse foreign-key order before reloading makes the script safe to run unlimited times.

4. **API Privacy with Pydantic**: Pydantic schemas cleanly separate private database fields (date of birth, personal phone) from public REST output — preventing accidental data leaks without extra filtering logic.

---

## Problems Hit & How They Were Solved

**1. Ambiguous Foreign Keys in SQLAlchemy**  
*Problem:* `EmployeeAssignment` references `employees` twice (`employee_id` and `manager_id`). SQLAlchemy threw `AmbiguousForeignKeysError`.  
*Solution:* Added `foreign_keys="[EmployeeAssignment.employee_id]"` to the parent relationship to explicitly resolve the ambiguity.

**2. Pandas NaN in Date Parsing**  
*Problem:* Empty CSV cells were imported as `np.nan` floats, causing `ValueError: Invalid isoformat string: 'nan'`.  
*Solution:* Built a `parse_date()` utility that checks `pd.isna()` and treats `'nan'`, whitespace, and `None` uniformly as Python `None`.

**3. Test Database Contamination**  
*Problem:* Tests creating employees with fixed emails failed on re-runs with `400 Bad Request` (email already exists).  
*Solution:* Added fixture teardowns (`yield` + `load_all_data()`) to reset the database to baseline 745 employees after each test module completes.

---

## Plan for Phase 2

1. **Attendance, Leave & Time Tracking** — Model daily attendance logs, shift records, and leave balances (Casual, Sick, Earned Leave).
2. **Time-Weighted Payroll Engine** — Calculate payable days per month and prorate gross salary against actual worked hours and loss-of-pay days.
3. **Statutory Deductions & Double-Entry Ledger** — Implement Indian TDS tax slabs, EPF (12%), ESI (0.75%), Professional Tax; generate balanced debit/credit journal entries per salary run.
