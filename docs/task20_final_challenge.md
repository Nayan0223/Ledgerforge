# Task 20 Final Challenge

This file is completed on the independent `codex/task20-final-challenge`
branch. The branch adds a read-only payroll summary grouped by department for a
selected run.

## Decision

I chose a department summary because a payroll reviewer often needs to see
headcount and total gross, deductions, and net pay by cost center before
opening individual payslips. It adds a useful report without changing payroll
calculation, approval, or payment behavior.

## Implementation

See the branch diff and commit history for the endpoint and report shape. The
summary takes a payroll run ID and groups its persisted payroll rows by
department. It is protected by the existing payroll-report access policy.

## Limits

This is an additional demo report. It does not replace payroll reconciliation,
finance approval, or an official live export comparison. The change remains on
its own branch for review and is not included in the `v1.0.0` release tag.
