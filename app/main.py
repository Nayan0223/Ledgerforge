from fastapi import Depends, FastAPI
from fastapi.responses import RedirectResponse
from .routers import auth, departments, employees, expenses, financial_reports, invoices, payroll_history, payroll_runs, payslips, salary, statutory_reports, tax_rules, time_tracking, ui
from .security import require_authenticated, require_roles

API_V1_PREFIX = "/api/v1"

app = FastAPI(
    title="LedgerForge API",
    version="1.0.0-rc1",
    description="Payroll, accounting and employee data engine for Zenith Nova Technologies",
    # The docs describe the API; all business routes still require authentication.
    docs_url="/docs",
    redoc_url=None,
    openapi_url=f"{API_V1_PREFIX}/openapi.json",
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
app.include_router(ui.router)


@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse(url="/ui", status_code=307)
