import time
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from .routers import auth, departments, employees, expenses, exports, financial_reports, invoices, payroll_history, payroll_runs, payslips, salary, statutory_reports, tax_rules, time_tracking, ui
from .database import get_db
from .observability import get_request_logger
from .security import require_authenticated, require_roles
from .openapi_examples import add_operation_examples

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
request_logger = get_request_logger()


@app.middleware("http")
async def structured_request_log(request: Request, call_next):
    started = time.perf_counter()
    request_id = request.headers.get("x-request-id", "")[:80] or str(uuid4())
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        response.headers["X-Request-ID"] = request_id
        return response
    finally:
        request_logger.info(
            "http_request",
            extra={
                "event": "http_request",
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": status_code,
                "duration_ms": round((time.perf_counter() - started) * 1000, 3),
            },
        )


def _check_database(db: Session) -> None:
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail="Database health check failed") from exc


@app.get("/health", tags=["system"], include_in_schema=False)
def public_health(db: Session = Depends(get_db)):
    _check_database(db)
    return {"status": "ok", "database": "ok"}


@app.get(f"{API_V1_PREFIX}/health", tags=["system"], dependencies=[Depends(require_authenticated)])
def health(db: Session = Depends(get_db)):
    _check_database(db)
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
app.include_router(exports.router, prefix=API_V1_PREFIX, dependencies=[Depends(require_roles("admin", "hr"))])
app.include_router(ui.router)


def _openapi_with_examples():
    if app.openapi_schema:
        return app.openapi_schema
    from fastapi.openapi.utils import get_openapi

    schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )
    app.openapi_schema = add_operation_examples(schema)
    return app.openapi_schema


app.openapi = _openapi_with_examples


@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse(url="/ui", status_code=307)
