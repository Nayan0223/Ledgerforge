# Phase 4 — Day 16 Release Candidate

## Start from a clean checkout

Requirements: Git and Docker Desktop with the Compose plugin.

```bash
git clone https://github.com/Nayan0223/Ledgerforge.git
cd Ledgerforge
cp .env.example .env
```

The checked-in `.env.example` values are for a local demo only. Before using the stack outside a local machine, replace `SECRET_KEY` and `POSTGRES_PASSWORD` with unique values supplied through the deployment secret manager.

Start the seeded API, PostgreSQL database, Redis queue, and payroll worker:

```bash
docker compose up --build
```

When startup completes, the API listens at `http://localhost:8000`. The release candidate exposes the versioned API under `/api/v1`. Its routes require a bearer token, including the health endpoint. For a local demo login, use `admin@zenithnova.com` / `AdminPass123!` at `POST /api/v1/auth/login` and pass the returned `access_token` in an `Authorization: Bearer ...` header.

The Compose `seed` service runs Alembic migrations and loads tracked demo data once. PostgreSQL data and the SQLite accounting ledger live in named Docker volumes. The worker uses the same image and data directory as the API.

## Background payroll history

Submit the 18-month sample payroll history:

```bash
curl -X POST http://localhost:8000/api/v1/payroll-history/jobs \
  -H "Authorization: Bearer $TOKEN"
```

The response contains a `job_id` and `status_url`. Poll the status URL to read `state`, `current`, `total`, `percentage`, and `current_run`. A completed job reports its count of processed payroll periods. The task processes payroll periods and posts their accounting entries; it does not initiate external bank transfers.

Stop the stack with `Ctrl+C`; remove the named data volumes only when you intentionally want to discard the local demo database and ledger:

```bash
docker compose down
# Destructive reset, only when intended:
docker compose down --volumes
```

## Tests and coverage

Run the suite and print coverage by module:

```bash
pip install -r requirements.txt
pytest --cov=app --cov-report=term-missing --cov-report=xml
```

GitHub Actions runs this command on each push and pull request. It catches regressions in the API, payroll calculations and state transitions, and queue progress endpoint before changes are merged. The XML report is `coverage.xml`.

## Container and secret handling

The image installs dependencies and copies application code plus the tracked demo CSVs. `.dockerignore` excludes `.env`, local databases, the ignored `03_Data` directory, and caches. The Dockerfile does not copy secrets or set a `SECRET_KEY`; Compose supplies local environment values at container runtime.

## Release-candidate tag

Once the tests and clean Compose start both pass, create the annotated tag:

```bash
git tag -a v1.0.0-rc1 -m "LedgerForge 1.0.0 release candidate 1"
```
