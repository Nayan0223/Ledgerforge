import sqlite3
from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.database import SessionLocal
from app.main import app
from app.models import PayrollRun
from app.services import payroll_service


client = TestClient(app)
TEST_RUNS = ["PR-2026-10", "PR-2026-11"]


@pytest.fixture(autouse=True)
def cleanup_payroll_test_runs():
    def clean():
        with SessionLocal() as db:
            for run_id in TEST_RUNS:
                run = db.get(PayrollRun, run_id)
                if run:
                    db.delete(run)
            db.commit()
    clean()
    yield
    clean()


@pytest.fixture
def payroll_ledger(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "ledger_db_path", str(tmp_path / "ledger.db"))
    return tmp_path / "ledger.db"


def create_run(month: int):
    start = date(2026, month, 1)
    end = date(2026, month, 30 if month == 11 else 31)
    body = {
        "period_start": start.isoformat(),
        "period_end": end.isoformat(),
        "pay_date": date(2026, month + 1, 3).isoformat(),
        "run_by": "TEST-PAYROLL-CREATOR",
        "idempotency_key": f"payroll:2026-{month:02d}:test",
    }
    response = client.post("/api/v1/payroll-runs", json=body)
    assert response.status_code == 201, response.text
    return response.json(), body


def test_payroll_run_idempotency_approval_and_ledger_post(payroll_ledger, monkeypatch):
    created, body = create_run(10)
    duplicate = client.post("/api/v1/payroll-runs", json=body)
    assert duplicate.status_code == 201
    assert duplicate.json()["run_id"] == created["run_id"]

    premature_approval = client.post(
        f"/api/v1/payroll-runs/{created['run_id']}/approve", json={"approved_by": "TEST-PAYROLL-APPROVER"}
    )
    assert premature_approval.status_code == 409

    processed = client.post(f"/api/v1/payroll-runs/{created['run_id']}/process")
    assert processed.status_code == 200, processed.text
    assert processed.json()["status"] == "PROCESSED"
    assert processed.json()["employees_paid"] > 0
    process_again = client.post(f"/api/v1/payroll-runs/{created['run_id']}/process")
    assert process_again.status_code == 200
    assert process_again.json()["total_employer_cost"] == processed.json()["total_employer_cost"]

    def fail_ledger_post(_run):
        raise RuntimeError("simulated ledger outage")

    original_post = payroll_service._post_run
    monkeypatch.setattr(payroll_service, "_post_run", fail_ledger_post)
    with SessionLocal() as db:
        with pytest.raises(RuntimeError, match="simulated ledger outage"):
            payroll_service.approve_run(db, created["run_id"], "TEST-PAYROLL-APPROVER")
        db.expire_all()
        unchanged = db.get(PayrollRun, created["run_id"])
        assert unchanged.status == "PROCESSED"
        assert unchanged.journal_entry_id is None
    monkeypatch.setattr(payroll_service, "_post_run", original_post)

    self_approval = client.post(
        f"/api/v1/payroll-runs/{created['run_id']}/approve", json={"approved_by": "TEST-PAYROLL-CREATOR"}
    )
    assert self_approval.status_code == 422
    approved = client.post(
        f"/api/v1/payroll-runs/{created['run_id']}/approve", json={"approved_by": "TEST-PAYROLL-APPROVER"}
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "APPROVED"
    double_click = client.post(
        f"/api/v1/payroll-runs/{created['run_id']}/approve", json={"approved_by": "TEST-PAYROLL-APPROVER"}
    )
    assert double_click.status_code == 200
    assert double_click.json()["journal_entry_id"] == approved.json()["journal_entry_id"]

    with sqlite3.connect(payroll_ledger) as ledger:
        count = ledger.execute(
            "SELECT COUNT(*) FROM journal_entries WHERE source_type='PAYROLL_RUN' AND source_id=?",
            (created["run_id"],),
        ).fetchone()[0]
        payment_count = ledger.execute(
            "SELECT COUNT(*) FROM journal_entries WHERE source_type='SALARY_PAYMENT' AND source_id=?",
            (created["run_id"],),
        ).fetchone()[0]
        total_debit, total_credit = ledger.execute(
            "SELECT total_debit, total_credit FROM journal_entries WHERE entry_id=?",
            (approved.json()["journal_entry_id"],),
        ).fetchone()
    assert count == 1
    assert payment_count == 0
    assert Decimal(total_debit) == Decimal(approved.json()["total_employer_cost"])
    assert Decimal(total_credit) == Decimal(approved.json()["total_employer_cost"])

    paid = client.post(f"/api/v1/payroll-runs/{created['run_id']}/pay", json={"paid_at": "2026-11-03"})
    assert paid.status_code == 200
    assert paid.json()["status"] == "PAID"
    assert paid.json()["payment_entry_id"]
    assert client.post(f"/api/v1/payroll-runs/{created['run_id']}/pay", json={}).json()["status"] == "PAID"
    with sqlite3.connect(payroll_ledger) as ledger:
        assert ledger.execute(
            "SELECT COUNT(*) FROM journal_entries WHERE source_type='SALARY_PAYMENT' AND source_id=?",
            (created["run_id"],),
        ).fetchone()[0] == 1


def test_reversal_is_idempotent_and_nets_payroll_to_zero(payroll_ledger):
    run, _ = create_run(11)
    processed = client.post(f"/api/v1/payroll-runs/{run['run_id']}/process")
    assert processed.status_code == 200, processed.text
    approved = client.post(
        f"/api/v1/payroll-runs/{run['run_id']}/approve", json={"approved_by": "TEST-PAYROLL-APPROVER"}
    )
    assert approved.status_code == 200, approved.text
    paid = client.post(f"/api/v1/payroll-runs/{run['run_id']}/pay", json={"paid_at": "2026-12-03"})
    assert paid.status_code == 200, paid.text
    payload = {"reversal_date": "2026-12-01", "reason": "Test correction"}
    first = client.post(f"/api/v1/payroll-runs/{run['run_id']}/reverse", json=payload)
    assert first.status_code == 200, first.text
    second = client.post(f"/api/v1/payroll-runs/{run['run_id']}/reverse", json=payload)
    assert second.status_code == 200
    assert first.json()["status"] == "REVERSED"
    assert first.json()["reversal_entry_id"] == second.json()["reversal_entry_id"]
    assert first.json()["payment_reversal_entry_id"] == second.json()["payment_reversal_entry_id"]

    response = client.get("/api/v1/payroll-runs/reconciliation")
    row = next(item for item in response.json() if item["run_id"] == run["run_id"])
    assert row["matches"] is True
    assert Decimal(str(row["difference"])) == Decimal("0.00")
