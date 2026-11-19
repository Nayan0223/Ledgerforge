# Task 19 validation record

## Payroll export reconciliation

The new payroll history was rebuilt in an isolated temporary SQLite database
and ledger from `03_Data/csv`, then the same query used by the API payroll
export was compared with `reports/payroll_calculated.csv` using exact decimal
arithmetic for `PR-2025-04`.

| Measure | Result |
|---|---:|
| Official rows | 386 |
| Exported rows | 386 |
| Missing / extra rows | 0 / 0 |
| Amount mismatches | 0 |

**PASS:** all 386 exported payroll rows match the official rows exactly. The
comparison command returned exit code 0.

An older local `ledgerforge.db` snapshot did show one mismatch: employee
`EMP-0303` was missing an INR 3,000.00 adjustment recorded in
`03_Data/csv/payroll_adjustments.csv`. That existing snapshot was left
unchanged. Rebuilding from the current payroll source produced an exact match;
the export endpoint reads the persisted payroll run items and does not rewrite
historical payroll records.

Reproduce the comparison after saving an API payroll CSV to
`payroll-april-2025.csv`:

```bash
python scripts/compare_payroll_export.py payroll-april-2025.csv reports/payroll_calculated.csv --run-id PR-2025-04
```

## Other checks

- Python compilation passed for the modified routers, models, migration,
  OpenAPI example helper, and payroll comparison command.
- An isolated SQLite database upgraded through the full Alembic chain to
  `c46a102e9b8d`, the single migration head.
- Rebuilt all 18 source payroll periods in that isolated database, then
  compared the API export query with the official April 2025 answer key.
- Generated OpenAPI docs for 64 operations; all 64 had at least one request,
  parameter, or response example. The three export operations document both
  CSV and XLSX response types.
- CSV quoting and exact decimal output passed a sample check; an XLSX response
  generated a valid workbook. The April 2025 posted ledger export query
  returned 43 lines.
- A clean Docker startup was not run because this environment cannot connect to
  the Docker daemon.
- A friend walkthrough is pending. The reviewer card is in
  [`task19_friend_review.md`](task19_friend_review.md); no external feedback is
  claimed.
