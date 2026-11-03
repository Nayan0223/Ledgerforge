# Phase 3, Day 12: Payroll runs and ledger posting

## Run lifecycle

`POST /payroll-runs` creates a monthly draft. The period must cover one calendar month. Its default idempotency key is `payroll:YYYY-MM:ZNT`, and the database also permits only one run for each period.

`POST /payroll-runs/{run_id}/process` calls the Task 7 payroll engine for every eligible employee, stores the employee-level snapshot and calculates gross, deductions, net pay, employer contributions, and employer cost. Processing is one database transaction: if an employee calculation fails, the run stays in `DRAFT` and no partial item rows remain.

`POST /payroll-runs/{run_id}/approve` requires a different approver from the run creator. Approval posts the payroll accrual once: expense and employer contribution debits against payroll liability credits. `POST /payroll-runs/{run_id}/pay` posts a separate salary disbursement that debits net salaries payable and credits the operating bank. Both entries are keyed by run ID and can be safely retried.

## Failure and retries

Each journal entry is written in its own SQLite transaction. If ledger posting fails before commit, no partial entry is visible and the run remains in its prior app status (`PROCESSED` for a failed approval, `APPROVED` for a failed payment). Retrying checks the unique source key first and links an entry that already committed, so an app-database failure after a successful ledger commit cannot create a second entry.

`POST /payroll-runs/{run_id}/reverse` creates reversing entries for the payroll accrual and, if it was paid, the salary disbursement. The operation is idempotent and leaves the original posted entries unchanged.

## Reconciliation

`GET /payroll-runs/reconciliation` checks each processed run against its linked ledger entry to the cent. `python -m scripts.check_payroll_reconciliation` writes `reports/phase3_day12_payroll_check2.csv`, exports the ledger to `03_Data/your_export/`, and prints Check 2 output. Run `python verify_ledgerforge.py checks --data 03_Data/your_export` to verify the exported ledger tables. The report includes the accrual and salary-payment entry IDs, debit/credit totals, net differences, and reversal effects.

The check compares ledger entries with the totals produced and stored by Task 7 for each run. Task 7's known source-data gaps for sales incentives, spot awards, and loan recoveries remain documented in `docs/phase2_day7_mismatch_log.md`; this reconciliation confirms that the books match the processed run, not that missing source inputs have been recovered.

## Process all supplied months

```bash
python -m scripts.process_payroll_history
python -m scripts.check_payroll_reconciliation
python verify_ledgerforge.py checks --data 03_Data/your_export
```

The history script is safe to rerun. It uses the supplied monthly run IDs and idempotency keys, processes each run through the same service used by the API, approves it, and marks the 17 months with a pay date as paid. The September 2026 run stays approved because its source row has no pay date.
