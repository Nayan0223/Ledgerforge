from fastapi import Depends, FastAPI
from .routers import auth, departments, employees, expenses, financial_reports, invoices, payroll_history, payroll_runs, payslips, salary, statutory_reports, tax_rules, time_tracking
from .security import require_authenticated, require_roles

API_V1_PREFIX = "/api/v1"

app = FastAPI(
    title="LedgerForge API",
    version="1.0.0-rc1",
    description="Payroll, accounting and employee data engine for Zenith Nova Technologies",
    # Do not expose the generated API description anonymously; the application
    # routes themselves are authenticated, and /api/v1/auth/login is the only public API.
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)


@app.get(f"{API_V1_PREFIX}/health", tags=["system"], dependencies=[Depends(require_authenticated)])
def health():
    return {"status": "ok", "service": "ledgerforge"}


app.include_router(auth.router, prefix=API_V1_PREFIX)
app.include_router(departments.router, prefix=API_V1_PREFIX, dependencies=[Depends(require_authenticated)])
app.include_router(employees.router, prefix=API_V1_PREFIX, dependencies=[Depends(require_authenticated)])
app.include_router(salary.router, prefix=API_V1_PREFIX, dependencies=[Depends(require_authenticated)])
app.include_router(time_tracking.router, prefix=API_V1_PREFIX, dependencies=[Depends(require_authenticated)])
app.include_router(payslips.router, prefix=API_V1_PREFIX, dependencies=[Depends(require_authenticated)])
app.include_router(invoices.router, prefix=API_V1_PREFIX, dependencies=[Depends(require_roles("admin", "hr"))])
app.include_router(expenses.router, prefix=API_V1_PREFIX, dependencies=[Depends(require_roles("admin", "hr"))])
app.include_router(payroll_runs.router, prefix=API_V1_PREFIX, dependencies=[Depends(require_roles("admin", "hr"))])
app.include_router(tax_rules.router, prefix=API_V1_PREFIX, dependencies=[Depends(require_authenticated)])
app.include_router(statutory_reports.router, prefix=API_V1_PREFIX, dependencies=[Depends(require_authenticated)])
app.include_router(financial_reports.router, prefix=API_V1_PREFIX, dependencies=[Depends(require_roles("admin", "hr"))])

app.include_router(payroll_history.router, prefix=API_V1_PREFIX, dependencies=[Depends(require_roles("admin", "hr"))])
