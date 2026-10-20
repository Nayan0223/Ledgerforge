# Phase 1: Foundation Report — LedgerForge

**Author:** Nayan Bharodiya  
**Track:** Python & Backend Engineering  
**Phase:** Phase 1 (Days 1 to 5: Foundation)  
**Repository:** [https://github.com/nayanbharodiya/ledgerforge](https://github.com/nayanbharodiya/ledgerforge)  
**Git Tags:** `v0.0.1` (Day 1 Starter), `phase-1` (Phase 1 Complete)  

---

## 📋 Task Completion Summary

| Day | Task | Status | Evidence / Artifact |
|---|---|---|---|
| **Day 1** | **Task 1: Workspace, First API & Testing** | **DONE ✅** | Fast health & departments endpoint at `/health` and `/departments`. Initial tag `v0.0.1` created; README written with 10 steps. |
| **Day 2** | **Task 2: Company Model & Alembic Migrations** | **DONE ✅** | Models for `Department`, `Role`, `Employee`, `EmployeeAssignment`. Alembic migration [`alembic/versions/dfdf63f603f6_initial_schema.py`](file:///Users/nayanbharodiya/Desktop/ledgerforge/alembic/versions/dfdf63f603f6_initial_schema.py). ER Diagram in [`docs/ER_DIAGRAM.md`](file:///Users/nayanbharodiya/Desktop/ledgerforge/docs/ER_DIAGRAM.md). |
| **Day 3** | **Task 3: Safe, Repeatable Data Loader** | **DONE ✅** | [`scripts/load_all.py`](file:///Users/nayanbharodiya/Desktop/ledgerforge/scripts/load_all.py) loads 11 depts, 58 roles, 745 employees idempotently in a single transaction. All 5 checks pass in [`verify_ledgerforge.py`](file:///Users/nayanbharodiya/Desktop/ledgerforge/verify_ledgerforge.py). |
| **Day 4** | **Task 4: Employee & Team REST API** | **DONE ✅** | [`app/routers/employees.py`](file:///Users/nayanbharodiya/Desktop/ledgerforge/app/routers/employees.py) with search, dept filtering, pagination, 422 validations, soft delete (`exit_date`), and `/employees/{id}/team` hierarchy. 12 automated unit tests passing. |
| **Day 5** | **Task 5: Salary Structures & Revisions** | **DONE ✅** | Date-effective pay component calculation with `Decimal` precision in [`app/services/salary_service.py`](file:///Users/nayanbharodiya/Desktop/ledgerforge/app/services/salary_service.py). Boundary-tested raises on Dec 31 vs Jan 1 with structure closing. |

---

## 🛡️ Proof It Works: Automated Verification Vault & Test Suite

### 1. Data Integrity Vault (`python verify_ledgerforge.py`)

```
======================================================================
🛡️  LEDGERFORGE DATA INTEGRITY & VALIDATION VAULT
======================================================================
| Check Name                     | What It Protects                                                        | Details                                                             | Result   |
|--------------------------------|-------------------------------------------------------------------------|---------------------------------------------------------------------|----------|
| Check 1: Row Counts            | Protects against incomplete imports and missing data tables             | Dept=11/11, Roles=58/58, Emp=745/745, Asg=797, Rev=987, Struct=5922 | PASS ✅   |
| Check 2: Identity Uniqueness   | Protects against duplicate employee IDs and email collisions            | 0 duplicate emails, 0 duplicate IDs                                 | PASS ✅   |
| Check 3: Reporting Hierarchy   | Protects against orphan manager references and circular reporting trees | 0 orphan managers, 1 root executive(s)                              | PASS ✅   |
| Check 4: Salary Reconciliation | Protects against orphaned salary records and unpaid/unconfigured staff  | 0 orphan structures, 0 unassigned employees                         | PASS ✅   |
| Check 5: Temporal Validity     | Protects against backwards dates and inverted chronological history     | 0 invalid emp exits, 0 asg inversions, 0 struct inversions          | PASS ✅   |

======================================================================
🎉 ALL 5 INTEGRITY CHECKS PASSED PERFECTLY!
======================================================================
```

### 2. Full Test Suite (`pytest -v`)

```
============================= test session starts ==============================
platform darwin -- Python 3.12.3, pytest-9.1.1 -- .venv/bin/python
rootdir: /Users/nayanbharodiya/Desktop/ledgerforge
configfile: pytest.ini
testpaths: tests
collected 21 items

tests/test_departments.py::test_health PASSED                            [  4%]
tests/test_departments.py::test_departments_after_seed PASSED            [  9%]
tests/test_employees.py::test_list_employees_pagination PASSED           [ 14%]
tests/test_employees.py::test_list_employees_no_sensitive_fields PASSED  [ 19%]
tests/test_employees.py::test_list_employees_search PASSED               [ 23%]
tests/test_employees.py::test_list_employees_department_filter PASSED    [ 28%]
tests/test_employees.py::test_get_employee_success PASSED                [ 33%]
tests/test_employees.py::test_get_employee_not_found_404 PASSED          [ 38%]
tests/test_employees.py::test_create_employee_success PASSED             [ 42%]
tests/test_employees.py::test_create_employee_validation_errors_422 PASSED [ 47%]
tests/test_employees.py::test_update_employee_patch PASSED               [ 52%]
tests/test_employees.py::test_soft_delete_preserves_history PASSED       [ 57%]
tests/test_employees.py::test_get_team_direct_reports PASSED             [ 61%]
tests/test_employees.py::test_get_team_unknown_manager_404 PASSED        [ 66%]
tests/test_salary.py::test_get_salary_structure_success PASSED           [ 71%]
tests/test_salary.py::test_salary_structure_not_found_404 PASSED         [ 76%]
tests/test_salary.py::test_salary_decimal_precision PASSED               [ 80%]
tests/test_salary.py::test_salary_revisions_history PASSED               [ 85%]
tests/test_salary.py::test_salary_boundary_dates PASSED                  [ 90%]
tests/test_salary.py::test_revise_salary_validation PASSED               [ 95%]
tests/test_salary.py::test_revise_salary_closes_old_structures PASSED    [100%]

======================== 21 passed in 3.90s =========================
```

---

## 🧠 What I Learned (In My Own Words)

1. **Date-Effective Historical Modeling**: Real-world payroll requires strict temporal validity (`effective_from` and `effective_to`). Overwriting records destroys historical integrity; closing previous structures with `effective_to = new_date - 1 day` allows exact reconstruction of any past payslip.
2. **Financial Precision with Python `Decimal`**: Floating-point numbers introduce binary rounding artifacts that break accounting balance sheets. Using `Decimal(Numeric(14,2))` guarantees exact cent-level arithmetic for Indian payroll allowances.
3. **Transactional Safety & Idempotent Seeding**: Encapsulating data imports inside database transactions ensures zero orphaned rows upon failure, and reverse-order dependency clearing enables idempotent, repeatable rebuilds.
4. **API Privacy & Separation of Concerns**: Pydantic schemas cleanly decouple private database fields (`date_of_birth`, personal phone numbers) from public REST endpoints, eliminating security risks while providing input validation.

---

## 🛠️ Problems Hit and How They Were Solved

1. **Ambiguous Foreign Keys in SQLAlchemy Relationship**:
   - *Problem*: `EmployeeAssignment` references `employees` twice (`employee_id` and `manager_id`). SQLAlchemy threw `AmbiguousForeignKeysError` when configuring `Employee.assignments`.
   - *Solution*: Added explicit `foreign_keys="[EmployeeAssignment.employee_id]"` on the parent relationship in `Employee` to disambiguate the primary relationship.
2. **Pandas String Parsing & Null Value Normalization**:
   - *Problem*: Pandas imports empty CSV fields as `np.nan` floats, which caused `ValueError: Invalid isoformat string: 'nan'` when parsing date strings.
   - *Solution*: Implemented a clean parser utility (`parse_date`, `parse_decimal`, `parse_str`) that checks `pd.isna()` and treats whitespace or `'nan'` strings as Python `None`.
3. **Database Contamination Across Test Executions**:
   - *Problem*: Creating test employees with static work emails caused subsequent test runs to fail with `400 Bad Request` (email already exists).
   - *Solution*: Updated `scripts/load_all.py` to clear all tables in reverse foreign key order before loading in an atomic transaction, ensuring every seeding operation resets the database to pristine baseline counts (745 employees).

---

## 🚀 Plan for Next Phase (Phase 2)

1. **Attendance, Leave & Time Tracking**:
   - Model employee attendance logs, shifts, overtime hours, and leave balances (Sick Leave, Casual Leave, Paid Leave).
2. **Time-Weighted Payroll Engine**:
   - Calculate monthly payable days (`Days in Month - Unpaid Leave - Loss of Pay`) and prorate gross salary based on effective worked hours.
3. **Statutory Deductions & Double-Entry Ledger**:
   - Implement Indian tax brackets (New vs Old Regime TDS), Provident Fund (EPF 12%), Employee State Insurance (ESI 0.75%), and Professional Tax (PT).
   - Generate debit and credit ledger journal entries for every salary run.
