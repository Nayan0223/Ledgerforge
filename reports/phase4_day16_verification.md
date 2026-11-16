# Phase 4 — Day 16 Verification

## Release candidate checks

- **Tests:** 86 passed, 1 skipped. The skipped check uses optional uploaded payroll source rows from ignored `03_Data`; all tracked-data tests ran.
- **Coverage:** 90% overall (`pytest --cov=app --cov-report=term-missing --cov-report=xml`). The lower-covered areas now have explicit payroll batch and time service tests: `payroll_batch.py` 80%, `time_service.py` 74%.
- **Background job:** The Redis worker completed the packaged history with `processed_runs: 18` and `total_runs: 18`. The job status endpoint exposes state, month count, percentage, and the current payroll period.
- **Compose:** A clean temporary checkout started PostgreSQL, Redis, the seeded API, and the Celery worker using `docker compose up --build -d`. Docker Desktop showed the API, database, Redis, and worker running; the one-shot seed container completed.
- **Versioning:** Application routes are under `/api/v1`; unversioned API routes return 404.
- **Image secrets:** `.env` and `.env.example` are excluded by `.dockerignore`; the built image filesystem contains neither file, and its configured environment has no `SECRET_KEY`.

## CI

`.github/workflows/tests.yml` runs the test and coverage command on every push and pull request. It catches regressions in application behavior before a change is merged and leaves a machine-readable coverage report for the run.

## Start instructions

```bash
cp .env.example .env
docker compose up --build
```

See [the release guide](../docs/phase4_day16_release_candidate.md) for the demo login, job submission, polling, and teardown commands.
