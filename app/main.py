from fastapi import FastAPI
from .database import Base, engine
from .routers import departments, employees, expenses, invoices, payroll_runs, payslips, salary, time_tracking

Base.metadata.create_all(engine)

app = FastAPI(
    title="LedgerForge API",
    version="0.1.0",
    description="Payroll, accounting and employee data engine for Zenith Nova Technologies",
)


@app.get("/health", tags=["system"])
def health():
    return {"status": "ok", "service": "ledgerforge"}


app.include_router(departments.router)
app.include_router(employees.router)
app.include_router(salary.router)
app.include_router(time_tracking.router)
app.include_router(payslips.router)
app.include_router(invoices.router)
app.include_router(expenses.router)
app.include_router(payroll_runs.router)
