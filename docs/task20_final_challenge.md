# Task 20 Final Challenge

The task20-final-challenge branch contains a read-only payroll summary grouped
by department for a selected run. The assignment's independent-work
requirement is not complete until the author personally reviews, tests, and
can explain the change.

## Decision

The department summary is intended to help a payroll reviewer see headcount
and total gross, deductions, and net pay by cost center before opening
individual payslips. It does not change payroll calculation, approval, or
payment behavior.

## Implementation

The endpoint is `GET /api/v1/payroll-runs/{run_id}/department-summary`. It
groups the persisted payroll rows by department and returns employee count,
gross pay, deductions, and net pay, plus run-level totals. Amounts are returned
as two-decimal strings to avoid float rounding. Missing runs return 404; legacy
department IDs without a matching HR department remain visible as
“Unknown department.” It uses the existing payroll-report access policy.

Example request:

```bash
curl -H "Authorization: Bearer $TOKEN" \
  "$BASE_URL/api/v1/payroll-runs/PR-2025-04/department-summary"
```

## Limits

This is an additional demo report. It does not replace payroll reconciliation,
finance approval, or an official live export comparison. Behavior tests and
author review remain pending. The change is not included in the `v1.0.0`
release tag.
