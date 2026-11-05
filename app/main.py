from fastapi import Depends, FastAPI
from .database import Base, engine
from .routers import auth, departments, employees, expenses, financial_reports, invoices, payroll_runs, payslips, salary, statutory_reports, tax_rules, time_tracking
from .security import require_authenticated, require_roles

Base.metadata.create_all(engine)

app = FastAPI(
    title="LedgerForge API",
    version="0.1.0",
    description="Payroll, accounting and employee data engine for Zenith Nova Technologies",
    # Do not expose the generated API description anonymously; the application
    # routes themselves are authenticated, and /auth/login is the only public API.
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)


@app.get("/health", tags=["system"], dependencies=[Depends(require_authenticated)])
def health():
    return {"status": "ok", "service": "ledgerforge"}


app.include_router(auth.router)
app.include_router(departments.router, dependencies=[Depends(require_authenticated)])
app.include_router(employees.router, dependencies=[Depends(require_authenticated)])
app.include_router(salary.router, dependencies=[Depends(require_authenticated)])
app.include_router(time_tracking.router, dependencies=[Depends(require_authenticated)])
app.include_router(payslips.router, dependencies=[Depends(require_authenticated)])
app.include_router(invoices.router, dependencies=[Depends(require_roles("admin", "hr"))])
app.include_router(expenses.router, dependencies=[Depends(require_roles("admin", "hr"))])
app.include_router(payroll_runs.router, dependencies=[Depends(require_roles("admin", "hr"))])
app.include_router(tax_rules.router, dependencies=[Depends(require_authenticated)])
app.include_router(statutory_reports.router, dependencies=[Depends(require_authenticated)])
app.include_router(financial_reports.router, dependencies=[Depends(require_roles("admin", "hr"))])
