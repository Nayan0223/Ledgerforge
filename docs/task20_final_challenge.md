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

See the branch diff and commit history for the endpoint and report shape. The
summary takes a payroll run ID and groups its persisted payroll rows by
department. It is protected by the existing payroll-report access policy.

## Limits

This is an additional demo report. It does not replace payroll reconciliation,
finance approval, or an official live export comparison. Behavior tests and
author review remain pending. The change is not included in the `v1.0.0`
release tag.
