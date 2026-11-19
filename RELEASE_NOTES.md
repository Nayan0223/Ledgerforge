# LedgerForge v1.0.0

**Release date:** 2026-11-19

## Included

- FastAPI payroll and HR workflows with role-based access, payroll processing,
  payslips, statutory calculations, and accounting journal posting.
- Financial reports, payroll reconciliation, and CSV/XLSX exports for employee,
  payroll, and posted-ledger rows. Export endpoints support inclusive date
  filters and incremental `since` filters.
- Docker Compose quick start, OpenAPI examples, ten copy-paste API examples,
  Mermaid architecture documentation, and deployment guidance.
- Public demo deployment at [LedgerForge](https://ledgerforge-api-5ww3.onrender.com/ui).

## Verification status

- The five official integrity checks passed against the local SQLite dataset
  on 2026-11-19. This is local evidence, not a live database audit.
- The local payroll comparison matched all 386 official rows for
  `PR-2025-04` with no missing, extra, or mismatched rows.
- The live `/health` endpoint returned HTTP 200 with both service and database
  status `ok` on 2026-11-19.
- A final authenticated export and the five checks against the live Render
  database could not be completed from this workspace. See
  [`docs/final_submission_report.md`](docs/final_submission_report.md).
- The demo walkthrough is prepared, but a screen recording and tested share
  link still need to be recorded by the project owner.

## Known limits

- The live deployment uses Render's free resources for demonstration. Free
  services may sleep; free PostgreSQL has limited retention and no backups; the
  SQLite ledger and queue state are ephemeral. Do not use this setup for real
  payroll or durable accounting records.
- The application has no self-service password recovery or admin password
  rotation workflow. Use a unique secret and arrange a controlled reset before
  sharing the demo with others.
- The local official checks do not establish the correctness of the live
  database. The authenticated live export and audit remain outstanding.
- The five-minute demo recording and friend-led README walkthrough are not
  included in this release evidence.

See [`CHANGELOG.md`](CHANGELOG.md) for the feature summary and the final report
for evidence and remaining handover work.
