from datetime import date
from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import settings
from app.database import SessionLocal
from app.main import app
from app.models import PayrollRun, PayrollRunItem, TaxSlab
from app.schemas import PayrollRunCreate
from app.services.payroll_service import create_run, process_run
from app.services.tax_rules import configuration_for


client = TestClient(app)
TEST_RUN_ID = "PR-2026-12"
BASELINE_RUN_ID = "PR-2026-09"
SLAB_VERSIONS = (date(2026, 12, 1), date(2027, 1, 1))


def create_and_process(run_id: str, year: int, month: int):
    import calendar

    start = date(year, month, 1)
    end = date(year, month, calendar.monthrange(year, month)[1])
    with SessionLocal() as db:
        run = create_run(db, PayrollRunCreate(
            period_start=start,
            period_end=end,
            pay_date=end,
            run_by="TASK14_TEST",
            idempotency_key=f"task14:{run_id}",
        ))
        assert run.run_id == run_id
        return process_run(db, run_id)


def item_tds(run_id: str, employee_id: str) -> Decimal:
    with SessionLocal() as db:
        item = db.query(PayrollRunItem).filter_by(run_id=run_id, employee_id=employee_id).one()
        return item.tds


def test_tax_slab_versions_drive_payroll_and_statutory_report_totals():
    try:
        create_and_process(BASELINE_RUN_ID, 2026, 9)
        with SessionLocal() as db:
            past_item = db.query(PayrollRunItem).filter_by(run_id=BASELINE_RUN_ID, employee_id="EMP0006").one()
            past_tds_before = past_item.tds
        december_spec = [{
            "run_id": "PR-2026-12",
            "period_start": "2026-12-01",
            "period_end": "2026-12-31",
        }]
        with SessionLocal() as db:
            before_rules = configuration_for(db, date(2026, 12, 31))
        from app.services.payroll_batch import calculate_rows
        before_row = next(
            row for row in calculate_rows(Path(settings.payroll_data_dir), december_spec, before_rules)
            if row["employee_id"] == "EMP0006"
        )
        before_tds = Decimal(before_row["tds"])

        hr_login = client.post("/api/v1/auth/login", json={
            "username": "hr@zenithnova.com", "password": "HrPass123!",
        })
        hr_headers = {"Authorization": f"Bearer {hr_login.json()['access_token']}"}
        denied = client.patch(
            "/api/v1/tax-rules/slabs/TS-014",
            json={"rate_percent": "31", "effective_from": "2026-12-01"},
            headers=hr_headers,
        )
        assert denied.status_code == 403

        changed = client.patch("/api/v1/tax-rules/slabs/TS-014", json={
            "rate_percent": "31",
            "effective_from": "2026-12-01",
            "note": "Task 14 temporary rate-change verification",
        })
        assert changed.status_code == 200, changed.text
        assert Decimal(changed.json()["rate_percent"]) == Decimal("31")

        create_and_process("PR-2026-12", 2026, 12)
        after_tds = item_tds("PR-2026-12", "EMP0006")
        assert after_tds > before_tds
        assert item_tds(BASELINE_RUN_ID, "EMP0006") == past_tds_before

        report = client.get("/api/v1/statutory-reports?period=2026-12")
        assert report.status_code == 200, report.text
        body = report.json()
        assert body["run_id"] == "PR-2026-12"
        with SessionLocal() as db:
            run_items = db.query(PayrollRunItem).filter_by(run_id="PR-2026-12").all()
        sums = {
            "pf_employee": sum((row.pf_employee for row in run_items), Decimal("0")),
            "pf_employer": sum((row.pf_employer for row in run_items), Decimal("0")),
            "esi_employee": sum((row.esi_employee for row in run_items), Decimal("0")),
            "esi_employer": sum((row.esi_employer for row in run_items), Decimal("0")),
            "tds": sum((row.tds for row in run_items), Decimal("0")),
        }
        totals = body["totals"]
        assert Decimal(totals["pf_employee"]) == sums["pf_employee"]
        assert Decimal(totals["pf_employer"]) == sums["pf_employer"]
        assert Decimal(totals["pf_total"]) == sums["pf_employee"] + sums["pf_employer"]
        assert Decimal(totals["esi_employee"]) == sums["esi_employee"]
        assert Decimal(totals["esi_employer"]) == sums["esi_employer"]
        assert Decimal(totals["esi_total"]) == sums["esi_employee"] + sums["esi_employer"]
        assert Decimal(totals["tds"]) == sums["tds"]

        restored = client.patch("/api/v1/tax-rules/slabs/TS-014", json={
            "rate_percent": "30",
            "effective_from": "2027-01-01",
            "note": "Restored after task verification",
        })
        assert restored.status_code == 200, restored.text
        with SessionLocal() as db:
            january_rules = configuration_for(db, date(2027, 1, 31))
        assert january_rules["slabs"][-1][2] == Decimal("0.30")
    finally:
        with SessionLocal() as db:
            for run_id in (TEST_RUN_ID, BASELINE_RUN_ID):
                run = db.get(PayrollRun, run_id)
                if run is not None:
                    db.delete(run)
            for effective_from in SLAB_VERSIONS:
                slab = db.get(TaxSlab, ("TS-014", effective_from))
                if slab is not None:
                    db.delete(slab)
            db.commit()


def test_employee_role_cannot_read_statutory_reports_or_change_tax_rules():
    login = client.post("/api/v1/auth/login", json={
        "username": "employee@zenithnova.com", "password": "EmployeePass123!",
    })
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get("/api/v1/statutory-reports?period=2026-12", headers=headers).status_code == 403
    assert client.patch(
        "/api/v1/tax-rules/slabs/TS-014",
        json={"rate_percent": "31", "effective_from": "2026-12-01"},
        headers=headers,
    ).status_code == 403
