import csv
from decimal import Decimal
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.services import payroll_batch, payslip_service
from app.services.payslip_service import create_payslip_pdf, format_indian_amount, payslip_from_row


client = TestClient(app)


def token(username: str = "employee@zenithnova.com", password: str = "EmployeePass123!") -> str:
    response = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200
    return response.json()["access_token"]


def engine_row(employee_id: str = "EMP0001") -> dict[str, str]:
    return {
        "run_id": "PR-2025-04",
        "employee_id": employee_id,
        "employee_name": "Anita Rao",
        "period_start": "2025-04-01",
        "period_end": "2025-04-30",
        "loss_of_pay_days": "0",
        "monthly_fixed_gross": "470000",
        "earned_fixed_pay": "470000",
        "basic": "188000",
        "hra": "94000",
        "conveyance": "1600",
        "medical": "1250",
        "special_allowance": "185150",
        "overtime_hours_paid": "0",
        "overtime_pay": "0",
        "variable_pay": "9000",
        "gross_pay": "479000",
        "pf_employee": "1800",
        "esi_employee": "0",
        "professional_tax": "200",
        "tds": "50000",
        "other_deductions": "0",
        "total_deductions": "52000",
        "net_pay": "427000",
    }


@pytest.fixture
def mocked_payroll_rows(monkeypatch):
    monkeypatch.setattr(payslip_service, "calculate_rows", lambda data_dir: [engine_row()])


def test_owner_can_read_their_payslip(mocked_payroll_rows):
    response = client.get(
        "/api/v1/payslips/EMP0001/PR-2025-04",
        headers={"Authorization": f"Bearer {token()}"},
    )
    assert response.status_code == 200
    assert Decimal(response.json()["net_pay"]) == Decimal("427000")


def test_hr_can_read_an_employee_payslip(mocked_payroll_rows):
    response = client.get(
        "/api/v1/payslips/EMP0001/PR-2025-04",
        headers={"Authorization": f"Bearer {token('hr@zenithnova.com', 'HrPass123!')}"},
    )
    assert response.status_code == 200


def test_stranger_is_refused(mocked_payroll_rows):
    response = client.get(
        "/api/v1/payslips/EMP0002/PR-2025-04",
        headers={"Authorization": f"Bearer {token()}"},
    )
    assert response.status_code == 403


def test_missing_token_is_refused(mocked_payroll_rows):
    response = client.get("/api/v1/payslips/EMP0001/PR-2025-04")
    assert response.status_code == 401


def test_pdf_response_is_valid_and_uses_indian_number_format(mocked_payroll_rows):
    response = client.get(
        "/api/v1/payslips/EMP0001/PR-2025-04/pdf",
        headers={"Authorization": f"Bearer {token()}"},
    )
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF-1.4")
    assert b"4,27,000.00" in response.content
    assert response.content.rstrip().endswith(b"%%EOF")
    from pypdf import PdfReader

    reader = PdfReader(BytesIO(response.content))
    assert len(reader.pages) == 1
    assert "4,27,000.00" in reader.pages[0].extract_text()


def test_money_uses_indian_grouping():
    assert format_indian_amount(Decimal("123456.00")) == "1,23,456.00"


@pytest.mark.skipif(not Path("03_Data/csv/payroll_items.csv").exists(), reason="uploaded payroll source files are unavailable")
def test_three_generated_payslips_match_the_official_rows():
    source_dir = Path("03_Data/csv")
    generated = {
        (row["run_id"], row["employee_id"]): row
        for row in payroll_batch.calculate_rows(source_dir)
    }
    with (source_dir / "payroll_items.csv").open(newline="", encoding="utf-8-sig") as source:
        official = {
            (row["run_id"], row["employee_id"]): row
            for row in csv.DictReader(source)
        }

    samples = [
        ("PR-2025-04", "EMP-0006"),
        ("PR-2025-04", "EMP-0011"),
        ("PR-2025-04", "EMP-0294"),
    ]
    from pypdf import PdfReader

    for key in samples:
        payslip = payslip_from_row(generated[key])
        answer = official[key]
        assert payslip["gross_pay"] == Decimal(answer["gross_pay"])
        assert payslip["total_deductions"] == Decimal(answer["total_deductions"])
        assert payslip["net_pay"] == Decimal(answer["net_pay"])
        pdf = PdfReader(BytesIO(create_payslip_pdf(payslip)))
        assert len(pdf.pages) == 1
        assert format_indian_amount(payslip["net_pay"]) in pdf.pages[0].extract_text()
