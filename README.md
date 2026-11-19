LedgerForge
===========

**LedgerForge** is a payroll, accounting, and employee data system for **Zenith Nova Technologies**. It uses Python 3.12, FastAPI, SQLAlchemy, Alembic, and Pydantic.

## Start here

LedgerForge is a FastAPI payroll, HR, and accounting demo. The quickest complete
setup uses Docker Compose, which starts PostgreSQL, Redis, the seeded API, and
the payroll worker. You need Git and Docker Desktop (or Docker Engine with the
Compose plugin).

```bash
git clone https://github.com/Nayan0223/Ledgerforge.git
cd Ledgerforge
cp .env.example .env
docker compose up --build
```

Wait for the API at <http://localhost:8000/health> to return `{"status":"ok","database":"ok"}`.
Open interactive API docs at <http://localhost:8000/docs>. The API uses a local
demo admin account (`admin@zenithnova.com` / `AdminPass123!`); never reuse these
demo credentials outside your own machine. See [environment variables and
security](docs/phase4_day16_release_candidate.md#container-and-secret-handling)
before deploying. Stop the stack with `Ctrl+C`, then run `docker compose down`.

For local development without Docker, use Python 3.12+, install
`requirements.txt`, configure a PostgreSQL database and Redis, run `alembic
upgrade head`, then `python -m scripts.seed_demo` and
`uvicorn app.main:app --reload`. The Compose path is recommended because it
configures these dependencies for you.

## Ten copy-paste API examples

Run these in Bash or zsh after starting Compose. The token is kept in your
current shell only. All examples use the seeded local demo account.

1. Log in and save a bearer token:

   ```bash
   TOKEN=$(curl -fsS http://localhost:8000/api/v1/auth/login -H 'Content-Type: application/json' -d '{"username":"admin@zenithnova.com","password":"AdminPass123!"}' | python -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
   ```

2. Check the authenticated API and database:

   ```bash
   curl -fsS http://localhost:8000/api/v1/health -H "Authorization: Bearer $TOKEN"
   ```

3. List the first two departments:

   ```bash
   curl -fsS 'http://localhost:8000/api/v1/departments?page=1&size=2' -H "Authorization: Bearer $TOKEN"
   ```

4. Search employees by department:

   ```bash
   curl -fsS 'http://localhost:8000/api/v1/employees?department_id=D01&is_active=true&page=1&size=5' -H "Authorization: Bearer $TOKEN"
   ```

5. Read the seeded employee profile for `EMP0001`:

   ```bash
   curl -fsS http://localhost:8000/api/v1/employees/EMP0001 -H "Authorization: Bearer $TOKEN"
   ```

6. Download an employee CSV for hires in 2026:

   ```bash
   curl -fsS 'http://localhost:8000/api/v1/exports/employees?start_date=2026-01-01&end_date=2026-09-30' -H "Authorization: Bearer $TOKEN" -o employees.csv
   ```

7. Download employees changed since September 1, 2026:

   ```bash
   curl -fsS 'http://localhost:8000/api/v1/exports/employees?since=2026-09-01' -H "Authorization: Bearer $TOKEN" -o employees-changed.csv
   ```

8. Download April 2025 payroll details as an Excel workbook:

   ```bash
   # Run once on a fresh demo database to create the sample payroll history.
   docker compose exec api python -m scripts.process_payroll_history
   curl -fsS 'http://localhost:8000/api/v1/exports/payroll?start_date=2025-04-01&end_date=2025-04-30&format=xlsx' -H "Authorization: Bearer $TOKEN" -o payroll-april-2025.xlsx
   ```

9. Download April 2025 posted journal lines as CSV:

   ```bash
   curl -fsS 'http://localhost:8000/api/v1/exports/ledger?start_date=2025-04-01&end_date=2025-04-30' -H "Authorization: Bearer $TOKEN" -o ledger-april-2025.csv
   ```

10. Read the April 2025 trial balance:

    ```bash
    curl -fsS 'http://localhost:8000/api/v1/financial-reports/trial-balance?start_date=2025-04-01&end_date=2025-04-30' -H "Authorization: Bearer $TOKEN"
    ```

Exports are restricted to admin and HR roles. CSV responses stream in batches;
Excel files are written in low-memory mode. Date range bounds are inclusive.
For incremental exports, employee changes use `updated_at`, payroll returns the
whole run snapshot when a lifecycle timestamp changed, and ledger uses the
immutable journal entry date. See the [architecture diagram](docs/architecture.md),
[API docs](http://localhost:8000/docs), and [changelog](CHANGELOG.md).

To remove the local demo database and ledger volumes, use
`docker compose down --volumes`; that permanently erases the local demo data.
The full project handover and release notes are below, with the original
phase-by-phase design and validation details.

---

Phase Deliverables
------------------

This repository contains the current integrated LedgerForge application at the root and a complete project snapshot for each submitted phase. Each phase folder includes that phase's source, data, migrations, tests, documentation, and reports. The snapshots are cumulative: Phase 2 builds on Phase 1, and Phase 3 builds on Phases 1 and 2. Snapshot details and source commits are recorded in each folder's `PHASE_SNAPSHOT.md`.

- [Phase 1 — Foundation project snapshot](phase-1/README.md)
- [Phase 2 — Core Development project snapshot](phase-2/README.md)
- [Phase 3 — Connected System project snapshot](phase-3/README.md)
- [Phase 4 — Release candidate](docs/phase4_day16_release_candidate.md)

The release candidate tag is `v1.0.0-rc1`.

---

Architecture & Database Design
------------------------------

LedgerForge uses SQLAlchemy 2.0 declarative models and Alembic migrations.

**Tables & Relationships**
1. **`departments`**: Cost centers and organizational units (11 departments).
2. **`roles`**: Job titles, salary CTC bands, overtime eligibility, and job families (58 roles).
3. **`employees`**: Zenith Nova staff records (745 employees). Uses self-referential `manager_id` foreign key (Adjacency List Model) to build the reporting tree.
4. **`employee_assignments`**: Effective-dated career history (transfers, promotions, department shifts).
5. **`salary_components`**: Payslip component definitions (Basic, HRA, Medical, PF, etc.).
6. **`salary_revisions`**: Audit trail of salary adjustments, percent changes, and approval tracking.
7. **`salary_structures`**: Effective-dated pay breakdowns (`effective_from`, `effective_to`) computed with exact `Decimal` precision.

Detailed ER diagram and documentation: **[`docs/ER_DIAGRAM.md`](docs/ER_DIAGRAM.md)**.

---

Validation Vault: What the 5 Integrity Checks Protect
-----------------------------------------------------

Run: `python verify_ledgerforge.py`

| Check | Name | What It Protects |
|---|---|---|
| **Check 1** | **Table Row Counts** | Protects against incomplete data imports, truncated CSVs, and silent loading dropouts. Verifies all 11 departments, 58 roles, 745 employees, assignments, revisions, and structures. |
| **Check 2** | **Identity Uniqueness** | Protects against duplicate employee IDs and work email collisions that would compromise security and cause duplicate payroll processing. |
| **Check 3** | **Reporting Hierarchy** | Protects against orphaned employees, broken manager references, and circular management loops (e.g. A reports to B reports to A). Confirms exactly 1 root executive (CEO). |
| **Check 4** | **Salary Reconciliation** | Protects against orphaned salary structure records, unassigned active staff, and component discrepancies. |
| **Check 5** | **Temporal Validity** | Protects against inverted chronological dates (e.g., `exit_date < hire_date` or `effective_to < effective_from`) and overlapping date windows. |

---

API Endpoints Reference
-----------------------

**1. System**
- Every endpoint below is prefixed with `/api/v1`.
- `GET /health` — Service health check.

**2. Departments**
- `GET /departments` — List all 11 departments.
- `GET /departments/{department_id}` — Get department details (or 404).

**3. Employees & Teams**
- `GET /employees` — List employees with search (`search`), department filter (`department_id`), active status (`is_active`), and pagination (`page`, `size`). Excludes sensitive fields (e.g., `date_of_birth`).
- `GET /employees/{employee_id}` — Get single employee profile.
- `POST /employees` — Enroll employee with validation on departments, roles, and emails (returns 201 or 422).
- `PATCH /employees/{employee_id}` — Partial employee record update.
- `DELETE /employees/{employee_id}` — **Soft delete**: Sets `exit_date` and marks `is_active=False`. Preserves full historical payroll and tax compliance records.
- `GET /employees/{employee_id}/team` — Returns direct reports for a manager. Defaults to active team members with optional `include_inactive=true` for audits.

**4. Salary & Pay History**
- `GET /employees/{employee_id}/salary?as_of=YYYY-MM-DD` — Answers: *"What was this person's pay on any date?"* Returns active components and monthly gross in Decimal precision.
- `GET /employees/{employee_id}/salary/revisions` — Full chronological revision history with percentages and reasons.
- `POST /employees/{employee_id}/salary/revisions` — Executes a salary raise: automatically closes previous open structures (`effective_to = effective_date - 1`) and instantiates new component breakdowns.

**5. Attendance, Shifts & Leave (Phase 2 foundation)**
- `GET/POST /shifts` — Configure work shifts and their expected work and break minutes.
- `POST /employees/{employee_id}/attendance` — Record one attendance status per employee per date. When clock-in and clock-out are supplied, worked minutes are calculated using the shift break duration.
- `GET /employees/{employee_id}/attendance?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD` — Retrieve an employee's attendance in a date range.
- `GET /employees/{employee_id}/attendance/monthly-summary?year=YYYY&month=M` — Summarize working days, present, WFH, absent, leave, late arrivals, overtime, and missing checkouts.
- `GET/POST /leave-types` — Read or configure leave categories and annual quota/carry-forward policy values.
- `POST /employees/{employee_id}/leave-requests` — Submit a pending request with explicit requested days.
- `GET /employees/{employee_id}/leave-requests` — Review requests, optionally filtered by dates.
- `GET /employees/{employee_id}/leave-balances?year=YYYY` — Review annual balances by leave type.
- `PATCH /leave-requests/{request_id}/decision` — Approve or reject a pending request and record the approver.

**6. Payslips**
- `GET /payslips/{employee_id}/{run_id}` — Returns a payslip calculated by the payroll engine. The employee or an HR bearer token can access it.
- `GET /payslips/{employee_id}/{run_id}/pdf` — Downloads the same figures as a formatted PDF.

Set `PAYROLL_DATA_DIR` in your local `.env` to the folder containing the payroll input CSV files. For local API practice, create a short-lived signed token with `python -m scripts.make_payslip_token EMP-0011`, then paste the printed token into Swagger's Authorize box. See [`docs/phase2_day8_payslips.md`](docs/phase2_day8_payslips.md) for the PDF sample, authorization details, and three-row comparison.

**6a. CSV and Excel exports (admin and HR)**
- `GET /exports/employees?start_date=2026-01-01&end_date=2026-09-30` — Employee rows filtered by inclusive hire-date range.
- `GET /exports/payroll?start_date=2025-04-01&end_date=2025-04-30` — One row per employee in payroll runs whose period start is in the range.
- `GET /exports/ledger?start_date=2025-04-01&end_date=2025-04-30` — One row per line in posted journal entries dated in the range.
- Add `since=YYYY-MM-DD` to any export for an inclusive incremental export. Employee exports use `updated_at`; payroll exports include the full run snapshot when its `updated_at` is at or after the cutoff; posted ledger entries are immutable, so ledger exports use the journal entry date.
- CSV is the default and streams rows in batches. Add `format=xlsx` for an Excel workbook. The `start_date` and `end_date` bounds are inclusive and may be used with `since`.

Every JSON API operation has an example for its request, parameters, or response in `/docs`; export operations include concrete CSV response samples. The README's ten commands above demonstrate common calls; see [`docs/architecture.md`](docs/architecture.md) for the system diagram and [`CHANGELOG.md`](CHANGELOG.md) for release notes.

To reconcile an exported payroll run against the official answer-key file, save
both CSVs locally and run:

```bash
python scripts/compare_payroll_export.py payroll-april-2025.csv /path/to/official-payroll.csv --run-id PR-2025-04
```

The command compares run and employee IDs plus gross pay, deductions, and net
pay using exact decimal arithmetic. It exits non-zero and prints a short sample
of missing, extra, or mismatched rows when a difference exists. Record the
result alongside the independent [README reviewer notes](docs/task19_friend_review.md).

**7. Clients, Invoices & Payments**
- `POST/GET /clients` — Create and list clients.
- `GET /clients/{client_id}` — View one client.
- `POST/GET /invoices` — Create draft invoices and list invoices. Filter with `client_id`, `status`, and `as_of`.
- `GET /invoices/{invoice_id}` — View invoice items, GST, payments, balance, and posting IDs.
- `POST /invoices/{invoice_id}/send` — Send a draft invoice and post it to the ledger.
- `POST /invoices/{invoice_id}/payments` — Record a full or partial payment and post it to the ledger.
- `POST /invoices/{invoice_id}/cancel` — Cancel a draft without posting, or reverse an unpaid sent invoice.
- `GET /receivables` — List open invoice balances by client.

See [`docs/phase2_day10_invoices.md`](docs/phase2_day10_invoices.md) for GST and posting rules, example requests, cancellation behavior, and Check 3 results.

The CSV loader imports attendance in 5,000-row chunks. Weekdays are Monday through Friday; Saturday and Sunday are non-working days. A leave day is counted only on a weekday that is not a global or employee-state holiday. Leave requests support half days (`half_day=true`, `half_day_period=AM|PM`). An arrival after shift start is late (no grace period). A missing checkout is retained for review and credits zero worked minutes and no overtime; the clock-in can still count toward late arrivals.

The sample data is intentionally small and hand-auditable. For September 2026, EMP0001 has 21 company working days, 17.5 present days, 1 WFH day, 1.5 absent days, 1 approved leave day, 3 late arrivals, 1.33 overtime hours, and 1 missing checkout. The leave request reduces the Casual Leave balance from 12 to 11 days.

See the [Phase 2 Day 6 hand-count report](docs/phase2_day6_report.md) for the three employee checks and expected API output.

Payroll Calculation Engine (Phase 2, Day 7)
-------------------------------------------

Run the monthly payroll calculation and compare its 7,340 rows with the supplied answer key:

```bash
python -m app.services.payroll_batch
python verify_ledgerforge.py payroll reports/payroll_calculated.csv
```

The calculator uses `Decimal` and reads source CSV files from `03_Data/csv`. Gross, deductions and net pay are calculated by the engine rather than copied from the answer key. Sales incentives, spot awards and loan recoveries are payroll inputs loaded from `payroll_adjustments.csv`. The engine matches 7,340 of 7,340 rows (100.00%). See the [calculation rules](docs/phase2_day7_rules.md) and [mismatch log](docs/phase2_day7_mismatch_log.md).

Accounting Ledger (Phase 2, Day 9)
----------------------------------

The ledger tools are available from `verify_ledgerforge.py`. The chart of accounts is loaded from `03_Data/csv/chart_of_accounts.csv`. Debits record expenses or assets; credits record liabilities, income, or equity. Every posted entry must have equal debit and credit totals.

Post the April 2025 payroll run from the Task 7 calculation engine and export the ledger tables:

```bash
python verify_ledgerforge.py ledger --run PR-2025-04
```

This creates a local SQLite ledger at `03_Data/phase2_day9_ledger_run.db` and CSV exports in `03_Data/your_export/`. The `03_Data/` folder is ignored by Git, so the training dataset and generated ledger exports stay out of the repository.

The payroll expense accounts are `5001` Salaries & Wages, `5002` Overtime Expense, `5003` Incentives & Bonus, `5004` Employer PF, and `5005` Employer ESI. The posting credits payroll liabilities in accounts `2100` through `2140` and employee advance recoveries in `1300`.

Check the export, or get an account balance through a date:

```bash
python verify_ledgerforge.py checks --data 03_Data/your_export
python verify_ledgerforge.py balance --account 5001 --as-of 2025-04-30
```

Posted journal entries and their lines cannot be edited or deleted. To correct one, create a reversing entry that swaps each debit and credit, then post the corrected entry. For example:

```bash
python verify_ledgerforge.py reverse --entry JE-LEDGER-000001 --date 2025-05-01 --reason "Correction"
```

The April 2025 Task 7 payroll posting balances at INR 53,363,392.08 on both sides and matches the official payroll journal (`JE-000105`) with zero difference across all accounts (`5001` through `5005`, `2100` through `2140`, and `1300`).

**Invoices and Receivables (Phase 2, Day 10)**

The invoice loader imports `clients.csv`, `invoices.csv`, `invoice_items.csv`, and `invoice_payments.csv` from `03_Data/csv`. Create and send invoices through the API, or post the supplied invoice history and reconcile receivables with:

```bash
python verify_ledgerforge.py invoices --data 03_Data/csv --db 03_Data/phase2_day9_ledger_run.db --export 03_Data/your_export --as-of 2026-09-30 --receivables-output reports/phase2_day10_receivables.csv
```

The posting debits accounts receivable (1100), credits service income (4001–4004), and credits output GST payable (2200). A receipt debits bank (1001), or cash (1002), and credits receivables (1100). Draft invoices are not posted. Cancelling a draft leaves the ledger untouched. Cancelling a sent invoice with no payments posts a reversal; an invoice with payments requires a credit note and refund workflow.

The supplied history posts 738 of 743 invoices and all 709 customer payments. At 2026-09-30 the ledger's account 1100 and invoice balances both equal INR 139,394,278.00. The reconciliation evidence and client receivables export are in [`reports/phase2_day10_receivables.csv`](reports/phase2_day10_receivables.csv); implementation and API examples are in [`docs/phase2_day10_invoices.md`](docs/phase2_day10_invoices.md).

**Payroll Runs and Books (Phase 3, Day 12)**

Run the supplied 18 monthly payrolls through the Task 7 engine, approve them into the ledger, and post salary disbursements for months with a pay date:

```bash
python -m scripts.process_payroll_history
python -m scripts.check_payroll_reconciliation
python verify_ledgerforge.py checks --data 03_Data/your_export
```

The reconciliation report is [`reports/phase3_day12_payroll_check2.csv`](reports/phase3_day12_payroll_check2.csv). It checks the processed payroll accrual and payment against linked, balanced ledger entries. Approval, idempotency, payout, reversal, and retry behavior are documented in [`docs/phase3_day12_payroll.md`](docs/phase3_day12_payroll.md).

---

Key Design Decisions & "Think For Yourself" Insights
----------------------------------------------------

**1. Why `employees.manager_id` points to `employees`**
Every manager is an employee with their own contract, salary, department, and tax filing. Modeling the reporting tree as a self-referential adjacency list avoids table duplication and enables recursive query traversal.

**2. Why payroll needs soft delete (never `DELETE FROM employees`)**
In payroll and statutory taxation (PF, ESI, TDS, Form 16), historical payslips, tax deductions, and audit trails must remain permanently verifiable. Hard-deleting an ex-employee would orphan historical payslips and violate accounting audit laws.

**3. Should a manager's team endpoint include people who left?**
By default, **no** (`include_inactive=False`), because day-to-day managerial operations focus on current capacity and task delegation. However, LedgerForge supports `include_inactive=True` to allow HR auditors to reconstruct past team structures for performance or incident reviews.

**4. Boundary date logic (raise on January 1)**
If a raise takes effect on January 1:
- Query on **31 December** returns the pre-raise salary structure.
- Query on **01 January** returns the new revised salary structure.
- This prevents off-by-one prorated payroll errors during annual compensation reviews.

---

Test Suite
----------

Run all tests with:
```bash
pytest -v
```

Includes 49 automated tests spanning:
- Health check and department lookups.
- Employee pagination, search, department filters, and privacy masking.
- Validation rejection (422) for bad emails, empty names, and non-existent departments.
- Soft-deletion mechanics.
- Manager direct reports and 404 checks.
- Date-effective salary structure lookups.
- Exact boundaryV-date verification (Dec 31 vs Jan 1).
- Decimal financial arithmetic (no floating point errors).
- Payroll rules, payslip calculations, PDF generation, and owner/HR access checks.
- Invoice GST, posting, cancellations, payments, and receivables reconciliation.
