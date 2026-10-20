# LedgerForge

**LedgerForge** is a high-performance, double-entry-ready payroll, accounting, and employee data engine engineered for **Zenith Nova Technologies**. It manages organizational structures, employee lifecycles, and date-effective salary histories with mathematical auditability using Python 3.12, FastAPI, SQLAlchemy 2.0, Alembic, and Pydantic v2.

---

## 🏃 Run This Project in 10 Steps

Anyone can replicate, build, and test this entire repository from scratch in under 5 minutes:

```bash
# Step 1: Clone the repository
git clone https://github.com/nayanbharodiya/ledgerforge.git
cd ledgerforge

# Step 2: Create a clean Python 3.11+ virtual environment
python3 -m venv .venv

# Step 3: Activate the virtual environment
source .venv/bin/activate    # On Windows: .venv\Scripts\activate

# Step 4: Install production and development dependencies
pip install -r requirements.txt

# Step 5: Configure your local environment
cp .env.example .env

# Step 6: Generate or verify company CSV seed data
python -m scripts.generate_data

# Step 7: Apply database migrations with Alembic
alembic upgrade head

# Step 8: Load company data into the database (safe & repeatable)
python -m scripts.load_all

# Step 9: Run the 5-point Data Integrity Validation Vault
python verify_ledgerforge.py

# Step 10: Run the complete automated test suite
pytest -v
```

To run the interactive API server locally:
```bash
uvicorn app.main:app --reload
```
Open **[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)** to explore and test the interactive Swagger documentation.

---

## 🏛️ Architecture & Database Design

LedgerForge uses SQLAlchemy 2.0 declarative models and Alembic migrations.

### Tables & Relationships
1. **`departments`**: Cost centers and organizational units (11 departments).
2. **`roles`**: Job titles, salary CTC bands, overtime eligibility, and job families (58 roles).
3. **`employees`**: Zenith Nova staff records (745 employees). Uses self-referential `manager_id` foreign key (Adjacency List Model) to build the reporting tree.
4. **`employee_assignments`**: Effective-dated career history (transfers, promotions, department shifts).
5. **`salary_components`**: Payslip component definitions (Basic, HRA, Medical, PF, etc.).
6. **`salary_revisions`**: Audit trail of salary adjustments, percent changes, and approval tracking.
7. **`salary_structures`**: Effective-dated pay breakdowns (`effective_from`, `effective_to`) computed with exact `Decimal` precision.

Detailed ER diagram and documentation: **[`docs/ER_DIAGRAM.md`](docs/ER_DIAGRAM.md)**.

---

## 🛡️ Validation Vault: What the 5 Integrity Checks Protect

Run: `python verify_ledgerforge.py`

| Check | Name | What It Protects |
|---|---|---|
| **Check 1** | **Table Row Counts** | Protects against incomplete data imports, truncated CSVs, and silent loading dropouts. Verifies all 11 departments, 58 roles, 745 employees, assignments, revisions, and structures. |
| **Check 2** | **Identity Uniqueness** | Protects against duplicate employee IDs and work email collisions that would compromise security and cause duplicate payroll processing. |
| **Check 3** | **Reporting Hierarchy** | Protects against orphaned employees, broken manager references, and circular management loops (e.g. A reports to B reports to A). Confirms exactly 1 root executive (CEO). |
| **Check 4** | **Salary Reconciliation** | Protects against orphaned salary structure records, unassigned active staff, and component discrepancies. |
| **Check 5** | **Temporal Validity** | Protects against inverted chronological dates (e.g., `exit_date < hire_date` or `effective_to < effective_from`) and overlapping date windows. |

---

## 🌐 API Endpoints Reference

### 1. System
- `GET /health` — Service health check.

### 2. Departments
- `GET /departments` — List all 11 departments.
- `GET /departments/{department_id}` — Get department details (or 404).

### 3. Employees & Teams
- `GET /employees` — List employees with search (`search`), department filter (`department_id`), active status (`is_active`), and pagination (`page`, `size`). Excludes sensitive fields (e.g., `date_of_birth`).
- `GET /employees/{employee_id}` — Get single employee profile.
- `POST /employees` — Enroll employee with validation on departments, roles, and emails (returns 201 or 422).
- `PATCH /employees/{employee_id}` — Partial employee record update.
- `DELETE /employees/{employee_id}` — **Soft delete**: Sets `exit_date` and marks `is_active=False`. Preserves full historical payroll and tax compliance records.
- `GET /employees/{employee_id}/team` — Returns direct reports for a manager. Defaults to active team members with optional `include_inactive=true` for audits.

### 4. Salary & Pay History
- `GET /employees/{employee_id}/salary?as_of=YYYY-MM-DD` — Answers: *"What was this person's pay on any date?"* Returns active components and monthly gross in Decimal precision.
- `GET /employees/{employee_id}/salary/revisions` — Full chronological revision history with percentages and reasons.
- `POST /employees/{employee_id}/salary/revisions` — Executes a salary raise: automatically closes previous open structures (`effective_to = effective_date - 1`) and instantiates new component breakdowns.

---

## 💡 Key Design Decisions & "Think For Yourself" Insights

### 1. Why `employees.manager_id` points to `employees`
Every manager is an employee with their own contract, salary, department, and tax filing. Modeling the reporting tree as a self-referential adjacency list avoids table duplication and enables recursive query traversal.

### 2. Why payroll needs soft delete (never `DELETE FROM employees`)
In payroll and statutory taxation (PF, ESI, TDS, Form 16), historical payslips, tax deductions, and audit trails must remain permanently verifiable. Hard-deleting an ex-employee would orphan historical payslips and violate accounting audit laws.

### 3. Should a manager's team endpoint include people who left?
By default, **no** (`include_inactive=False`), because day-to-day managerial operations focus on current capacity and task delegation. However, LedgerForge supports `include_inactive=True` to allow HR auditors to reconstruct past team structures for performance or incident reviews.

### 4. Boundary date logic (raise on January 1)
If a raise takes effect on January 1:
- Query on **31 December** returns the pre-raise salary structure.
- Query on **01 January** returns the new revised salary structure.
- This prevents off-by-one prorated payroll errors during annual compensation reviews.

---

## 🧪 Test Suite

Run all tests with:
```bash
pytest -v
```

Includes 21 automated tests spanning:
- Health check and department lookups.
- Employee pagination, search, department filters, and privacy masking.
- Validation rejection (422) for bad emails, empty names, and non-existent departments.
- Soft-deletion mechanics.
- Manager direct reports and 404 checks.
- Date-effective salary structure lookups.
- Exact boundary-date verification (Dec 31 vs Jan 1).
- Decimal financial arithmetic (no floating point errors).
# Ledgerforge
