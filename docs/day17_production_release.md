# Day 17 — Production release

## Hosting comparison and decision

Prices and quotas checked on 17 November 2026. Free tiers are suitable for a demo, with service-specific limitations:

| Option | Sleeping behavior | Database limit / storage | Monthly price | Fit for LedgerForge |
| --- | --- | --- | --- | --- |
| Render Free | Web service sleeps after 15 idle minutes; wake is about one minute. Free workers and persistent disks are unavailable. | Free Postgres: 1 GB, expires after 30 days; no backups. Free Key Value is memory-only. | $0 | Good for a disposable web preview; does not preserve the SQLite accounting ledger or run the worker. |
| Railway Hobby | Services run continuously unless Serverless is enabled; then inactivity detection is after 5 minutes without outbound traffic. | Up to 5 GB storage on Hobby. Run API and worker together so both use the same ledger volume; PostgreSQL and Redis can be separate services. | $5/month minimum, includes $5 usage; usage above that is extra. |
| Neon Free (database only) | PostgreSQL compute scales to zero after inactivity (default 5 minutes). | 1 GB per project and 100 compute-hours/month under the current Free plan. | $0 | Useful hosted PostgreSQL paired with an app host, but it does not host the API, queue, or SQLite ledger file. |

**Selected target: Railway Hobby** for a real release candidate. It can run the API, worker, PostgreSQL, and Redis while retaining the accounting ledger on a mounted volume. Set a usage limit before starting services; the $5 minimum is not a guaranteed total if resource usage exceeds the included credit. This target requires an authenticated Railway workspace and a billing-enabled Hobby plan. No account was available in the current desktop session, so no cloud resource has been created.

**Release status:** local implementation is prepared, but this is not a live release yet. No public URL, live smoke output, live ledger check output, or phone verification exists until the hosting account is connected.

Sources: [Render free service limits](https://render.com/docs/free), [Railway pricing](https://railway.com/pricing), [Railway usage billing](https://docs.railway.com/pricing/understanding-your-bill), [Railway Serverless behavior](https://docs.railway.com/deployments/serverless), [Neon Free plan](https://neon.com/blog/neon-free-plan-1-gb-per-project?a=d1d838a4-ed12-4a55-948f-01079b60dd68), [Neon scale-to-zero](https://neon.com/platforms).

## Railway setup

Connect the repository `https://github.com/Nayan0223/Ledgerforge` to Railway and select the release commit after the Day 17 changes are committed. The existing `v1.0.0-rc1` tag points to the earlier Day 16 commit, so deploying that tag would omit this UI and the production seed safeguards. Do not move the existing tag; cut a new candidate tag after review.

Create PostgreSQL and Redis services in Railway, and set these variables on the app service:

```text
APP_ENV=production
COOKIE_SECURE=true
DATABASE_URL=<Railway PostgreSQL private connection URL>
REDIS_URL=<Railway Redis private connection URL>
SECRET_KEY=<long random value from the Railway secret manager>
SEED_ADMIN_USERNAME=<chosen admin login>
SEED_ADMIN_PASSWORD=<unique password from the Railway secret manager>
SEED_HR_USERNAME=<chosen HR login>
SEED_HR_PASSWORD=<unique password from the Railway secret manager>
SEED_EMPLOYEE_USERNAME=<chosen employee login>
SEED_EMPLOYEE_PASSWORD=<unique password from the Railway secret manager>
DATA_DIR=data/csv
PAYROLL_DATA_DIR=data/csv
INVOICE_DATA_DIR=data/csv
LEDGER_DB_PATH=/var/lib/ledgerforge/ledgerforge_ledger.db
PAYROLL_CSV_CACHE=true
```

Attach a persistent volume at `/var/lib/ledgerforge`. Use `python -m scripts.start_web_and_worker` as the app start command. It runs migrations and the idempotent seed before starting the web API and one Celery worker in the same container, so both processes use the same SQLite ledger volume. Keep one app replica until the accounting ledger is moved to a shared transactional database. Deploy only after checking that the hosted service accepts writes at the volume mount path.

Do not configure `POSTGRES_PASSWORD` in the API source or image; use Railway's private database URL as a managed secret. The production loader refuses to seed unless the admin, HR, employee passwords, and `SECRET_KEY` are present. Local `.env.example` demo values are not production credentials.

## Smoke test and live ledger check

Install the project's requirements, set the smoke credentials in the shell (never in a file committed to Git), and run:

```bash
SMOKE_USERNAME='your-admin-login' SMOKE_PASSWORD='your-secret' \
python smoke_test.py --base-url 'https://<your-public-host>' --period 2026-09
```

The script checks public `/docs`, login, authenticated health, one monthly payroll calculation, and a payslip. It prints status and payroll totals without printing the access token.

For the official ledger check, run this inside the deployed app container, where the mounted ledger file is available:

```bash
python -m scripts.export_live_ledger --output /tmp/live-ledger-export
python verify_ledgerforge.py checks --data /tmp/live-ledger-export
```

Save the smoke output and verifier output in the release report. Verify `/docs` and the login, payroll, and payslip screens from a phone after the public deployment is available.

## Capacity guess

The first likely bottleneck at 100 concurrent users is the 512 MB application container and its synchronous payroll calculation, followed by the single Celery worker and PostgreSQL connection capacity. The SQLite ledger also serializes writes. Task 18 should measure request latency, queue delay, memory, and ledger write contention before increasing replicas.
