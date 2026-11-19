# Phase 4 Report — LedgerForge

**Author:** Nayan Bharodiya  
**Track:** Python & Backend Engineering  
**Phase:** Phase 4 — Release, Days 16–20  
**Repository:** https://github.com/Nayan0223/Ledgerforge  
**Phase tag:** phase-4  
**Release tag:** v1.0.0

## Task summary

| Day | Result | Evidence |
| --- | --- | --- |
| 16 — Release candidate | Done | 86 passed, 1 skipped; 88% coverage; 18/18 history periods processed by queue; Compose services healthy; CI workflow and secret-excluded image. See reports/phase4_day16_verification.md. |
| 17 — Public deployment | Partial | Live UI: https://ledgerforge-api-5ww3.onrender.com/ui. Owner confirmed sign-in and payslip view; /health returned 200 with database ok. Authenticated live smoke test and live-data checks remain outstanding. |
| 18 — Performance and recovery | Done locally | Query/report timing, health-failure response, backup restore comparison across 26 PostgreSQL and 3 SQLite tables. See docs/day18_performance.md. |
| 19 — Exports and handover docs | Partial | Employee, payroll, and ledger CSV/XLSX exports; inclusive date and incremental filters; API examples; ten README commands; architecture diagram. Local comparison matched 386/386 payroll rows. Friend walkthrough remains pending. |
| 20 — Final audit and handover | Partial | v1.0.0, release notes, reports, and Final Challenge branch published. Five checks and payroll comparison passed locally; live audit and demo video remain outstanding. |

## Proof it works

The last local integrity audit passed all five checks: 11/11 departments,
58/58 roles, 745/745 employees, 0 duplicate emails or IDs, 0 orphan managers,
0 orphan salary structures, 0 employees without salary revisions, and no
invalid date ranges. The PR-2025-04 comparison matched all 386 official rows,
with no missing rows, extra rows, or amount mismatches.

These results are from the local SQLite dataset. The live deployment's public
health check passed, but the payroll export requires authentication. This
workspace had no authorized live session, so live payroll comparison and live
integrity checks are not claimed.

## Performance and recovery

Locally, the warm trial-balance median improved from 11.97 ms to 2.36 ms
(about 80%). A payroll-items query measured 0.448 ms before and 0.114 ms after
index use while the table grew from 1,446 to 12,284 rows. This is directional
because data volume changed. The backup restore check passed for all 26
PostgreSQL tables and 3 SQLite ledger tables. Stopping PostgreSQL caused
/health to return HTTP 503; after restart it returned 200.

## Problems and lessons

The first queued payroll-history attempt encountered a period already created
by an earlier run. I changed the loader to reuse an existing matching period,
so processing can resume without duplicating work. A healthy application and
database do not prove live payroll matches its official answer key; that
comparison must use deployed rows.

## Honest limits and next steps

Render's free demo resources may sleep, have limited database retention and no
backups, and keep the SQLite ledger on ephemeral storage. This deployment is
not suitable for real payroll or durable accounting records. Before final
presentation, authenticate and export live payroll, run the live checks,
complete the README friend walkthrough, and record the five-minute video in
your own voice. Share passwords privately, not in this report or the public
repository.

## Final Challenge and career lesson

Branch task20-final-challenge contains a read-only payroll summary by
department. Its rationale is to let reviewers compare headcount, gross pay,
deductions, and net pay by cost center before opening individual payslips.
The code compiled, but behavior tests and author review remain pending. Do not
claim the independent challenge complete until you can explain and verify the
change yourself.

I would separate the accounting ledger from ephemeral service storage earlier,
because a restart or redeploy on a free demo host can remove posted ledger
history even while the main payroll database is healthy.

## Links

- Live UI: https://ledgerforge-api-5ww3.onrender.com/ui
- GitHub repository: https://github.com/Nayan0223/Ledgerforge
- Phase tag: https://github.com/Nayan0223/Ledgerforge/tree/phase-4
- Release tag: https://github.com/Nayan0223/Ledgerforge/tree/v1.0.0
- Final Challenge branch: https://github.com/Nayan0223/Ledgerforge/tree/task20-final-challenge
- Demo video: Not recorded yet; add the tested unlisted video link after recording.
