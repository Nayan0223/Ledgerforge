# LedgerForge - consolidated project report

**Author:** Nayan Bharodiya  
**Track:** Python & Backend Engineering  
**Repository:** https://github.com/Nayan0223/Ledgerforge  
**Live demo:** https://ledgerforge-api-5ww3.onrender.com/ui  
**Release tag:** v1.0.0  
**Demo video:** Not recorded yet; add the tested unlisted video link after recording.

## Project in one page

LedgerForge is a learning project that joins employee administration, time and
leave records, Indian payroll calculations, payslips, invoices, vendor expenses,
and double-entry accounting in one Python service. It is designed for HR,
finance, and employees who need consistent records, and developers who need a
repeatable local setup.

The service uses FastAPI, SQLAlchemy, PostgreSQL, Alembic, Celery, Redis, and a
SQLite accounting ledger. Authentication uses signed bearer tokens and
role-based route checks. Payroll is processed into employee-level snapshots;
approval and payment create separate ledger entries. Posted entries are
immutable and corrected through reversals. CSV and Excel exports support
inclusive dates and incremental cutoffs.

The public demo runs on Render's free resources. The owner confirmed successful
sign-in and a payslip view. The public health check returned HTTP 200 and
database status ok. The authenticated live payroll export has not been audited
from this workspace, so this report separates local evidence from live evidence.

## Architecture

The API receives authenticated web and JSON requests. PostgreSQL stores
employees, payroll, invoices, and expenses; Redis queues longer payroll
history jobs; a Celery worker processes them. The accounting ledger is stored
in SQLite. That file-based ledger is useful in this demo, but its ephemeral
Render storage is not durable enough for production accounting.

```text
HR / Finance / Employee
        | HTTPS, UI, JSON, CSV, XLSX
        v
FastAPI API -- JWT / role checks
   |         |          |
   |         |          +--> Tracked payroll input CSVs
   |         +--> SQLite accounting ledger (append-only postings)
   +--> PostgreSQL business data
   |
   +--> Redis queue --> Celery payroll worker
                           |          |
                           +--> PostgreSQL
                           +--> SQLite ledger
```

The detailed Mermaid diagram is in docs/architecture.md.

## Module 1 - Organization and salary history

This module models departments, roles, employees, reporting lines, assignments,
salary components, and effective-dated salary revisions. The initial dataset
contains 11 departments, 58 roles, and 745 employees. Employee history is
preserved rather than overwritten so an earlier pay structure can be
reconstructed by date.

**Proof:** the five-check local integrity script reports the expected row
counts, no duplicate employee IDs or work emails, no orphan managers, and no
salary-revision gaps.

**Lesson:** effective dates and exact decimal amounts are core payroll design
choices. Replacing historical rows would make past payroll difficult to
explain or reproduce.

## Module 2 - Attendance, shifts, and leave

This module records shifts, daily attendance, clock-in and checkout times,
overtime, leave types, requests, approvals, balances, and holidays. Monthly
summaries distinguish present, work-from-home, absent, leave, late, overtime,
and missing-checkout measures. Leave decisions update balances in the same
database transaction.

**Proof:** the September 2026 hand-count report compares three employees with
API summaries. It checks a half-day, holiday exclusions, late arrivals,
overtime, and a missing checkout. Module tests cover these rules.

**Lesson:** policy details matter. A holiday changes leave-day counts, and a
missing checkout should not silently receive credited work time.

## Module 3 - Payroll, tax, and payslips

The payroll engine calculates payable days, fixed pay, variable pay, overtime,
statutory deductions, employer contributions, and net pay. Effective-dated tax
and statutory rules are snapshotted into processed payroll rows. The API
supports payroll run processing and employee payslips in JSON and PDF.

**Proof:** the final local comparison for PR-2025-04 matched 386 official rows
with zero missing, extra, or mismatched rows. Local release-candidate
validation processed all 18 supplied history periods through the queue. Local
Compose smoke evidence covers login, payroll calculation, and payslip retrieval.

**Lesson:** calculations, approvals, and payments should be separate recorded
steps. An employee-level run snapshot gives one consistent basis for payslips,
reports, and accounting postings.

## Module 4 - Invoices, expenses, and accounting reports

Invoices, vendor expenses, and payroll events post balanced journal entries.
Invoice payments and expense payments clear receivables or payables through
separate entries. Financial reporting exposes trial balance, profit and loss,
and balance sheet. Payroll accrual and salary disbursement are posted
separately; reversing a run creates reversing entries and preserves history.

**Proof:** the local trial balance from February 2025 through September 2026
has zero mismatches; total period debits and credits are both
INR 4,494,114,015.71. The documented local balance-sheet difference is
INR 0.00. Day 18 backup restore compared 26 PostgreSQL tables and 3 SQLite
ledger tables successfully.

**Lesson:** a balanced ledger proves that entries balance, not that every
business input is complete. Revenue is not assigned to departments in the
current data, so departmental profit cannot be reported accurately yet.

## Module 5 - Secure, observable, documented service

The service places business endpoints under /api/v1, uses hashed passwords,
short-lived signed tokens, and role access for admin, HR, and employee users.
Long payroll history jobs run through Celery and Redis. Docker Compose starts
the API, PostgreSQL, Redis, worker, and seed process. The project includes
JSON request logs, a database-aware health check, CI, OpenAPI examples, export
routes, and a README with ten copy-paste examples.

**Proof:** Day 16 verification reports 86 tests passed and 1 skipped, 88%
coverage, 18 of 18 history periods processed, and healthy local Compose
services. Day 18 health returned 503 while PostgreSQL was stopped and 200
after it restarted. The live public health endpoint returned 200 with database
status ok.

**Lesson:** operational proofs must say where they ran. Local tests, a live
health response, and a live payroll audit are different evidence and should
not be presented as interchangeable.

## One payroll run from attendance to books

An HR user records attendance and approved leave. The payroll engine combines
the employee's effective salary structure with payable time, overtime,
variable pay, and tax rules to calculate an employee-level payroll snapshot.
The payroll run stores the results and produces a payslip. A different
approver approves the processed run, creating the payroll accrual journal
entry. Marking the approved run paid creates a separate bank disbursement
entry. Finance can inspect the trial balance, profit and loss, balance sheet,
and payroll exports. If a run needs correction, a reversal entry preserves the
earlier postings.

## Challenges, fixes, and what I learned

An earlier payroll-history attempt met a run period that had already been
created. I adjusted the loader to reuse the matching run so the job could
resume idempotently. Day 18 measurements showed that an index does not help
every filter; PostgreSQL chose it for selective combinations but continued to
scan and sort a high-volume department filter. This taught me to measure query
plans and document when comparisons are not like-for-like.

The free deployment is a demo target, not a durable payroll system: services
may sleep, database retention is limited and lacks backups, and SQLite ledger
storage is ephemeral. A healthy /health result is useful but does not replace
reconciling live payroll rows against the official answer key.

## Live demo access and verification

**Live UI:** https://ledgerforge-api-5ww3.onrender.com/ui  
**API docs:** https://ledgerforge-api-5ww3.onrender.com/docs

Configured role usernames are admin@zenithnova.com, hr@zenithnova.com, and
employee@zenithnova.com. Live passwords are set privately in Render and are
not embedded in this report or repository. Confirm live role credentials with
the project owner before submission; do not use local sample passwords on the
public service.

The owner confirmed successful sign-in and a payslip view. Live health
returned HTTP 200 with database status ok. Five official checks and the
386-row comparison passed on local data. The live export route returned 401
without an authenticated session; no live payroll comparison or live
five-check result is claimed. Add the demo video link after recording the
five-minute presentation and confirming its unlisted link in a private browser.

## Final Challenge

The task20-final-challenge branch contains a read-only payroll-by-department
summary for HR and finance reviewers who need headcount, gross, deduction, and
net totals by cost center. The change does not modify payroll calculations or
posting behavior. The route compiled, but behavior tests and author review
remain pending; verify and explain the change yourself before claiming the
independent challenge complete. It is not part of v1.0.0.

## What I would improve next

I would move the ledger to durable, backed-up storage before opening the
service to operational payroll users. I would also complete a live export
reconciliation, add a password reset and rotation path, finish an independent
README walkthrough, and test the Final Challenge endpoint before merging it.

## Release links

- Repository: https://github.com/Nayan0223/Ledgerforge
- v1.0.0: https://github.com/Nayan0223/Ledgerforge/tree/v1.0.0
- phase-4: https://github.com/Nayan0223/Ledgerforge/tree/phase-4
- Final Challenge: https://github.com/Nayan0223/Ledgerforge/tree/task20-final-challenge
- Demo video: Not recorded yet; add the tested unlisted video link after recording.
