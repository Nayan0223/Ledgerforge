import calendar
import html
import re
from datetime import date
from urllib.parse import parse_qs

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from starlette import status

from app.config import settings
from app.database import get_db
from app.models import PayrollRun, User
from app.schemas import PayrollRunCreate
from app.security import TOKEN_MINUTES, get_current_principal, require_payslip_access, verify_password
from app.services import payroll_service, payslip_service


router = APIRouter(tags=["web"])
SESSION_COOKIE = "ledgerforge_session"


def page(title: str, content: str, message: str = "") -> HTMLResponse:
    notice = f'<p class="notice">{html.escape(message)}</p>' if message else ""
    body = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)} · LedgerForge</title><style>
:root{{font-family:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:#17211d;background:#f3f6f4}}
body{{margin:0}}header{{background:#123a2b;color:white;padding:1rem max(1rem,calc((100vw - 760px)/2))}}main{{max-width:760px;margin:2rem auto;padding:0 1rem}}
.card{{background:white;border:1px solid #d9e4de;border-radius:14px;padding:1.2rem;margin:1rem 0;box-shadow:0 5px 18px #123a2b0a}}
label{{display:block;font-weight:650;margin:.8rem 0 .25rem}}input{{box-sizing:border-box;width:100%;padding:.75rem;border:1px solid #a9bbb1;border-radius:8px;font:inherit}}
button,.button{{display:inline-block;margin-top:1rem;background:#176b49;color:white;border:0;border-radius:8px;padding:.75rem 1rem;font:inherit;font-weight:650;text-decoration:none}}
a{{color:#176b49}}.muted{{color:#53645b}}.notice{{padding:.75rem;background:#fff3cd;border-radius:8px}}dl{{display:grid;grid-template-columns:1fr auto;gap:.5rem}}dt,dd{{margin:0;padding:.25rem 0;border-bottom:1px solid #e6ece8}}dd{{text-align:right;font-variant-numeric:tabular-nums}}
@media(max-width:520px){{main{{margin:1rem auto}}.card{{padding:1rem}}}}
</style></head><body><header><strong>LedgerForge</strong> <span>· payroll workspace</span></header><main><h1>{html.escape(title)}</h1>{notice}{content}</main></body></html>"""
    return HTMLResponse(body)


def principal_for_ui(request: Request, db: Session):
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
    try:
        return get_current_principal(credentials=credentials, db=db)
    except HTTPException:
        return None


async def form_fields(request: Request) -> dict[str, str]:
    raw = (await request.body()).decode("utf-8", errors="replace")
    return {key: values[-1] for key, values in parse_qs(raw, keep_blank_values=True).items()}


def login_page(message: str = "") -> HTMLResponse:
    content = """<section class="card"><p class="muted">Sign in with your LedgerForge account.</p>
<form method="post" action="/ui/login"><label for="username">Email or username</label><input id="username" name="username" autocomplete="username" required>
<label for="password">Password</label><input id="password" name="password" type="password" autocomplete="current-password" required>
<button type="submit">Sign in</button></form></section><p class="muted">Payroll and payslip details are visible only to authorized accounts.</p>"""
    return page("Sign in", content, message)


@router.get("/ui", response_class=HTMLResponse, include_in_schema=False)
def dashboard(request: Request, db: Session = Depends(get_db)):
    principal = principal_for_ui(request, db)
    if principal is None:
        return login_page()
    if principal.role not in {"admin", "hr"}:
        return page("Payroll workspace", "<section class=\"card\"><p>Your account can view only its assigned payslips.</p></section>")
    content = """<section class="card"><h2>Run monthly payroll</h2><p class="muted">Choose a full month represented in the loaded payroll source data.</p>
<form method="post" action="/ui/run"><label for="month">Payroll month</label><input id="month" name="month" type="month" value="2026-09" required>
<button type="submit">Calculate payroll</button></form></section>
<section class="card"><p>API reference: <a href="/docs">Open /docs</a></p><form method="post" action="/ui/logout"><button type="submit">Sign out</button></form></section>"""
    return page("Payroll workspace", content)


@router.post("/ui/login", include_in_schema=False)
async def ui_login(request: Request, db: Session = Depends(get_db)):
    fields = await form_fields(request)
    username = fields.get("username", "").strip()
    password = fields.get("password", "")
    user = db.query(User).filter(User.username.ilike(username)).first() if username else None
    if user is None or not user.is_active or not verify_password(password, user.password_hash):
        return login_page("Sign-in failed. Check your username and password.")
    from app.security import create_access_token

    response = RedirectResponse("/ui", status_code=status.HTTP_303_SEE_OTHER)
    response.set_cookie(
        SESSION_COOKIE,
        create_access_token(user),
        max_age=TOKEN_MINUTES * 60,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/ui",
    )
    return response


@router.post("/ui/logout", include_in_schema=False)
def ui_logout():
    response = RedirectResponse("/ui", status_code=status.HTTP_303_SEE_OTHER)
    response.delete_cookie(SESSION_COOKIE, path="/ui", httponly=True, secure=settings.cookie_secure, samesite="lax")
    return response


@router.post("/ui/run", include_in_schema=False)
async def run_payroll(request: Request, db: Session = Depends(get_db)):
    principal = principal_for_ui(request, db)
    if principal is None:
        return login_page("Your session expired. Please sign in again.")
    if principal.role not in {"admin", "hr"}:
        raise HTTPException(status_code=403, detail="Only HR and admin accounts can run payroll")
    month = (await form_fields(request)).get("month", "")
    if not re.fullmatch(r"\d{4}-\d{2}", month):
        return page("Payroll workspace", "<a href='/ui'>Back to payroll workspace</a>", "Choose a valid month.")
    year, month_number = map(int, month.split("-"))
    if month_number < 1 or month_number > 12:
        return page("Payroll workspace", "<a href='/ui'>Back to payroll workspace</a>", "Choose a valid month.")
    start = date(year, month_number, 1)
    end = date(year, month_number, calendar.monthrange(year, month_number)[1])
    run = db.query(PayrollRun).filter_by(period_start=start, period_end=end).first()
    if run is None:
        run = payroll_service.create_run(db, PayrollRunCreate(
            period_start=start,
            period_end=end,
            pay_date=end,
            run_by=principal.user_id,
            idempotency_key=f"ui:{principal.user_id}:{month}",
        ))
    elif run.status == "REVERSED":
        return page("Payroll workspace", "<a href='/ui'>Back to payroll workspace</a>", "This month's payroll was reversed. Choose a different month.")
    try:
        run = payroll_service.process_run(db, run.run_id)
    except (FileNotFoundError, ValueError) as exc:
        return page("Payroll workspace", "<a href='/ui'>Back to payroll workspace</a>", str(exc))
    if not run.items:
        run = payroll_service.get_run(db, run.run_id)
    if not run.items:
        return page("Payroll workspace", "<a href='/ui'>Back to payroll workspace</a>", "The payroll run has no payslip items.")
    return RedirectResponse(f"/ui/payslip/{run.items[0].employee_id}/{run.run_id}", status_code=status.HTTP_303_SEE_OTHER)


@router.get("/ui/payslip/{employee_id}/{run_id}", response_class=HTMLResponse, include_in_schema=False)
def view_payslip(employee_id: str, run_id: str, request: Request, db: Session = Depends(get_db)):
    principal = principal_for_ui(request, db)
    if principal is None:
        return login_page("Your session expired. Please sign in again.")
    try:
        require_payslip_access(employee_id, principal)
        payslip = payslip_service.get_payslip(employee_id, run_id)
    except HTTPException as exc:
        return page("Payslip unavailable", "<a href='/ui'>Return to payroll workspace</a>", str(exc.detail))
    rows = "".join(
        f"<dt>{html.escape(str(label))}</dt><dd>₹{payslip_service.format_indian_amount(value)}</dd>"
        for group in (payslip["earnings"], payslip["deductions"])
        for label, value in group.items()
    )
    details = f"""<section class="card"><p><strong>{html.escape(payslip['employee_name'])}</strong> · {html.escape(employee_id)}</p>
<p class="muted">Pay period: {payslip['period_start']} to {payslip['period_end']} · Run {html.escape(run_id)}</p>
<h2>Pay summary</h2><dl>{rows}<dt><strong>Gross pay</strong></dt><dd>₹{payslip_service.format_indian_amount(payslip['gross_pay'])}</dd>
<dt><strong>Total deductions</strong></dt><dd>₹{payslip_service.format_indian_amount(payslip['total_deductions'])}</dd>
<dt><strong>Net pay</strong></dt><dd><strong>₹{payslip_service.format_indian_amount(payslip['net_pay'])}</strong></dd></dl>
<a class="button" href="/ui/payslip/{html.escape(employee_id)}/{html.escape(run_id)}/pdf">Download payslip PDF</a></section>
<a href="/ui">Back to payroll workspace</a>"""
    return page("Payslip", details)


@router.get("/ui/payslip/{employee_id}/{run_id}/pdf", include_in_schema=False)
def download_ui_payslip(employee_id: str, run_id: str, request: Request, db: Session = Depends(get_db)):
    principal = principal_for_ui(request, db)
    if principal is None:
        return login_page("Your session expired. Please sign in again.")
    require_payslip_access(employee_id, principal)
    payslip = payslip_service.get_payslip(employee_id, run_id)
    pdf = payslip_service.create_payslip_pdf(payslip)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="payslip_{employee_id}_{run_id}.pdf"'},
    )
