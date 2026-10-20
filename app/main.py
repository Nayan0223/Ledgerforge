"""LedgerForge Core API Application."""

from fastapi import FastAPI
from .database import Base, engine
from .routers import departments, employees, salary

# Ensure schema exists (Alembic handles migrations in production)
Base.metadata.create_all(engine)

app = FastAPI(
    title="LedgerForge API",
    version="0.1.0",
    description="Payroll, accounting and employee data engine for Zenith Nova Technologies",
)


@app.get("/health", tags=["system"])
def health():
    return {"status": "ok", "service": "ledgerforge"}


# Register API Routers
app.include_router(departments.router)
app.include_router(employees.router)
app.include_router(salary.router)
