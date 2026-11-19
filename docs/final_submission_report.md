# LedgerForge — final submission report

**Prepared:** 2026-11-19  
**Release:** `v1.0.0` (source release)  
**Live demo:** [https://ledgerforge-api-5ww3.onrender.com/ui](https://ledgerforge-api-5ww3.onrender.com/ui)

## Audit results

| Evidence | Result | Scope |
| --- | --- | --- |
| Official integrity checks 1–5 | All passed | Local SQLite database (`ledgerforge.db`), not Render |
| Check 1: expected row counts | Departments 11/11, roles 58/58, employees 745/745, salary components 10/10 | Local |
| Check 2: unique identity | 0 duplicate emails; 0 duplicate employee IDs | Local |
| Check 3: reporting hierarchy | 0 orphan managers; 1 root executive | Local |
| Check 4: salary reconciliation | 0 orphan salary structures; 0 employees without a salary revision | Local |
| Check 5: date validity | 0 invalid employee exit dates; 0 assignment inversions; 0 structure inversions | Local |
| Payroll comparison, `PR-2025-04` | 386/386 official rows; 0 missing; 0 extra; 0 amount mismatches | Local export compared with official answer key |
| Live health endpoint | HTTP 200; `status=ok`, `database=ok` | Render live service, 2026-11-19 |
| Live UI | Owner confirmed sign-in and a payslip page displayed | Render live service; screenshot evidence in the project conversation |
| Live authenticated exports and integrity checks | Not run | No authenticated Render export session or access to the personal Render workspace was available to this audit |

The health response confirms that the deployed process can reach its configured
database. It does not prove that live payroll rows match the official answer
key. No live payroll comparison is claimed. Earlier local rebuild evidence is
recorded in [`task19_validation.md`](task19_validation.md), and it is not a
substitute for exporting the deployed data.

Reproduce the local five-check audit:

```bash
DATABASE_URL='sqlite:///./ledgerforge.db' ./.venv/bin/python verify_ledgerforge.py
```

Reproduce the local official-row comparison:

```bash
./.venv/bin/python scripts/compare_payroll_export.py \
  reports/payroll_calculated.csv 03_Data/csv/payroll_items.csv \
  --run-id PR-2025-04
```

To complete the live comparison, authenticate with the owner's private
credentials, download `/api/v1/exports/payroll` for the official run, then run
the comparison command against `reports/payroll_calculated.csv`. Do not put
credentials, bearer tokens, or exported personal payroll data in this
repository. To run live ledger validation, use the deployed container's
`python -m scripts.export_live_ledger --output /tmp/live-ledger-export` and
`python verify_ledgerforge.py checks --data /tmp/live-ledger-export` commands.

## Release and handover

- Release notes: [`../RELEASE_NOTES.md`](../RELEASE_NOTES.md)
- Phase 4 PDF report: [`../output/pdf/Python_Nayan_Bharodiya_Phase4_Report.pdf`](../output/pdf/Python_Nayan_Bharodiya_Phase4_Report.pdf)
- Consolidated project PDF: [`../output/pdf/Python_Nayan_Bharodiya_Consolidated_Report.pdf`](../output/pdf/Python_Nayan_Bharodiya_Consolidated_Report.pdf)
- Submission checklist: [`final_submission_checklist.md`](final_submission_checklist.md)
- API setup and examples: [`../README.md`](../README.md)
- Architecture: [`architecture.md`](architecture.md)
- Deployment limitations and setup: [`day17_production_release.md`](day17_production_release.md)
- Demo run-of-show: [`task20_demo_script.md`](task20_demo_script.md)
- Final Challenge: payroll-by-department summary on branch `task20-final-challenge`, commit `8daceb7`; documented in [`task20_final_challenge.md`](task20_final_challenge.md). The endpoint file compiled and `git diff --check` passed. Behavior tests and author review remain pending; verify and explain the change yourself before claiming the independent challenge complete. The branch is separate from the `v1.0.0` release.

The release tag identifies the source delivered for review. This report does
not certify a live payroll audit or a recorded demo. Before presenting to
management, finish the authenticated export/audit, record and test the demo
link, and share the known free-tier storage and backup limits.

## Career lesson

I would separate the accounting ledger from ephemeral service storage earlier,
because a restart or redeploy on the free demo host can remove posted ledger
history even when the main payroll database is healthy.
