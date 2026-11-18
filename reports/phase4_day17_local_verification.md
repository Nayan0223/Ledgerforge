# Phase 4 — Day 17 Local Verification

**Scope:** local Docker Compose demo only. This is not evidence of a public production deployment.

## Local release checks

- Docker Compose configuration passed validation.
- The API and payroll worker were running; PostgreSQL and Redis reported healthy.
- `GET http://localhost:8000/docs` returned HTTP 200.
- `GET http://localhost:8000/ui` returned HTTP 200.
- `smoke_test.py` passed against `http://localhost:8000`: docs, seeded admin login, authenticated health, payroll calculation for `PR-2026-09`, and payslip retrieval.
- Payroll result: 720 employees; total net payroll was INR 75,038,776.68. The `EMP0001` payslip returned net pay INR 733,988.06.
- Browser-form flow passed locally: sign-in, run the September 2026 payroll story, render the payslip, and download its PDF.
- The official ledger export and verification passed: 47 chart-of-account rows, 1,482 journal entries, and 4,148 journal lines; all exported entry references and balances passed.

## Commands used

```bash
docker compose up --build -d
SMOKE_USERNAME='<local-admin-login>' SMOKE_PASSWORD='<local-demo-password>' \
  python smoke_test.py --base-url http://localhost:8000 --period 2026-09
docker compose exec -T api python -m scripts.export_live_ledger --output /tmp/ledgerforge-live-check
docker compose exec -T api python verify_ledgerforge.py checks --data /tmp/ledgerforge-live-check
```

Use the local demo account from the release guide only on your machine. Production credentials must be unique values supplied through the hosting provider's secret settings.

## Still needed for the final submission

- Deploy the release to a public host and replace the localhost address with its live URL.
- Run the smoke test and official ledger checks against the deployed instance.
- Open the live URL on a phone and record the required five-minute demo video with an unlisted share link.
- Capture the public deployment and test output in the Phase 4 report.
