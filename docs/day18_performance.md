# Day 18 — Performance, health, and restore evidence

**Environment:** local Docker Compose seeded demo. This report is not evidence from a public production host.

## Before optimization

PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)` was captured before applying the new employee page index:

| Query path | Rows in table | Plan observation | Execution time |
| --- | ---: | --- | ---: |
| Search employees by partial name/email/ID, ordered by ID | 745 employees | Primary-key scan plus case-insensitive filters | 0.105 ms |
| List one payroll run's items by run ID | 1,446 payroll items | Sequential scan and sort; composite `(run_id, employee_id)` unique index already exists | 0.448 ms |
| Filter employees by department and active status, page by ID | 745 employees | Primary-key scan, applying both filters | 0.078 ms |
| List sent invoices | 0 invoices | Existing due/status index; no rows to sort in this dataset | 0.030 ms |

The first trial-balance endpoint baseline was measured over seven requests before caching: **median 11.97 ms**, minimum 11.65 ms, maximum 16.74 ms. The report scans the SQLite journal lines and repeats commonly, so it is the selected cache target.

The queued payroll-history request before the resume fix failed after 2.61 seconds with an idempotency conflict on a period already created by an earlier manual/smoke run. During that attempt, it added historical periods before reaching the conflict. The history loader now reuses an existing run for the same exact monthly period, allowing the queue to resume.

## Changes

- Added `(department_id, is_active, employee_id)` to support the common filtered employee-list page and keep its sort in index order.
- Cached trial-balance results by ledger path, file modification time, file size, and date range. A ledger write changes the file fingerprint and results are recalculated.
- Added `page` and `size` pagination with total/page metadata to collection endpoints; maximum page size is 100.
- Added JSON request logs containing timestamp, request ID, method, path, HTTP status, and duration, without request bodies or credentials.
- Added `/health` with a `SELECT 1` database check and a Compose API health check.
- Added a PostgreSQL + SQLite backup script with fresh-PostgreSQL restore and row-count comparison.

## After measurements

The post-change plans and request measurements were taken after the local history job completed. Dataset sizes changed during the run, so rows below call out where comparisons are not like-for-like.

| Query path | Before | After | Change |
| --- | ---: | ---: | ---: |
| Employee department + active filter | 0.078 ms (D01, 204 employees) | 0.189 ms (same filter, same 745 employees) | Planner chose department index + sort; composite index did not improve this high-volume active filter. A selective D02 + inactive filter uses the new composite index at 0.047 ms. |
| Payroll items for PR-2026-09 | 0.448 ms on 1,446 total payroll items, sequential scan + sort | 0.114 ms on 12,284 total payroll items, index-only scan | Faster despite a larger table; data volume changed, so this is directional rather than a controlled timing comparison. |
| Trial balance endpoint | 11.97 ms median across seven uncached requests | 2.36 ms median across six warm cache requests; first post-restart request was 37.80 ms | Warm repeated reads improved by about 80%; the cold read remains uncached-computation cost. |
| Queued 18-month history job | Initial attempt failed in 2.61 s after processing some periods due to an existing period/idempotency conflict | Resume processed all 18 periods in 2.08 s | The local database already contained periods from earlier work. This is a successful idempotent resume, not a clean 18-month calculation benchmark. |

The composite employee index helps selective department/status combinations. It does not help a department with hundreds of active employees enough for PostgreSQL to choose it over scanning and sorting; that remains a candidate for query-plan review if production data grows.

## Backup/restore proof

Backup and fresh-database restore were run successfully. The script compared row counts for all 26 PostgreSQL tables and all 3 SQLite ledger tables:

```bash
python scripts/backup_restore.py backup /private/tmp/ledgerforge-day18-backup
python scripts/backup_restore.py restore-check /private/tmp/ledgerforge-day18-backup --database ledgerforge_restore_day18
```

Result: **PostgreSQL restore PASS; SQLite ledger row-count comparison PASS**. Backup files were kept outside the repository.

## Health behavior

Observed response while PostgreSQL was stopped: HTTP 503 `{"detail":"Database health check failed"}`. After PostgreSQL restarted, `/health` returned HTTP 200 with `{"status":"ok","database":"ok"}`. The health check does not return database connection details.

## Verification

- Full test suite: **86 passed, 1 skipped**.
- Line coverage: **88%** across `app`.
- Release smoke script: `/docs`, `/health`, login, authenticated health, September 2026 payroll, and employee payslip all passed against local Compose.
- Request logs emitted as one-line JSON with request ID, path, status, and duration.
- Compose API, PostgreSQL, Redis, and worker containers were running; the API health check was healthy.

## Daily health metric

Watch the percentage of successful API requests each day. It includes failures users can feel; `/health` gives an immediate database availability signal when that number drops.
