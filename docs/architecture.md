# LedgerForge architecture

```mermaid
flowchart LR
    User[HR, finance, or employee] -->|HTTPS / JSON / CSV / XLSX| API[FastAPI application]
    API --> Auth[JWT authentication and role checks]
    API --> DB[(PostgreSQL business data)]
    API --> Ledger[(SQLite accounting ledger volume)]
    API --> Files[Tracked CSV inputs]
    API -->|enqueue payroll history| Redis[(Redis broker)]
    Redis --> Worker[Celery payroll worker]
    Worker --> DB
    Worker --> Ledger
    API -->|CSV/XLSX exports| User
    DB -->|Alembic migrations| DB
    Seed[One-shot seed container] -->|migrate and load demo data| DB
    Seed -->|create ledger and post sample books| Ledger
```

The API and worker share the same PostgreSQL database, CSV inputs, and mounted
ledger volume. Payroll batch work runs in Celery; ordinary API reads and writes
remain synchronous. Posted ledger entries are append-only: corrections are new
reversal entries. Employee and payroll incremental exports use their persisted
change timestamps; ledger incremental exports use immutable journal entry dates.
