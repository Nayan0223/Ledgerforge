from datetime import date
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient

from app.main import app
from scripts.load_all import load_all_data

client = TestClient(app)


@pytest.fixture(scope="module", autouse=True)
def setup_database():
    load_all_data()
    yield
    load_all_data()


def test_get_salary_structure_success():
    response = client.get("/api/v1/employees/EMP0001/salary?as_of=2026-09-30")
    assert response.status_code == 200
    data = response.json()
    assert data["employee_id"] == "EMP0001"
    assert "monthly_fixed_gross" in data
    assert Decimal(str(data["monthly_fixed_gross"])) > 0
    assert "components" in data
    assert len(data["components"]) > 0

    component_codes = [c["component_code"] for c in data["components"]]
    assert "BASIC" in component_codes
    assert "HRA" in component_codes


def test_salary_structure_not_found_404():
    response = client.get("/api/v1/employees/EMP999999/salary")
    assert response.status_code == 404


def test_salary_decimal_precision():
    response = client.get("/api/v1/employees/EMP0001/salary?as_of=2026-09-30")
    assert response.status_code == 200
    data = response.json()
    gross = Decimal(str(data["monthly_fixed_gross"]))

    earnings_sum = sum(
        Decimal(str(c["amount"]))
        for c in data["components"]
        if c["component_type"] == "EARNING"
    )
    assert gross == earnings_sum, f"Gross {gross} does not match earnings sum {earnings_sum}"


def test_salary_revisions_history():
    response = client.get("/api/v1/employees/EMP0001/salary/revisions")
    assert response.status_code == 200
    result = response.json()
    revisions = result["items"]
    assert result["total"] >= 1
    assert len(revisions) >= 1

    rev = revisions[0]
    assert "revision_id" in rev
    assert "employee_id" in rev
    assert "effective_date" in rev
    assert "new_gross" in rev
    assert "reason" in rev


def test_salary_boundary_dates():
    emp_payload = {
        "full_name": "Boundary Test Employee",
        "work_email": "boundary.tester@zenithnova.com",
        "department_id": "D01",
        "role_id": "R02",
        "hire_date": "2025-06-01",
    }
    emp_res = client.post("/api/v1/employees", json=emp_payload)
    assert emp_res.status_code == 201
    eid = emp_res.json()["employee_id"]

    rev1_payload = {
        "effective_date": "2025-06-01",
        "monthly_fixed_gross": "50000.00",
        "reason": "INITIAL_HIRE",
    }
    r1 = client.post(f"/api/v1/employees/{eid}/salary/revisions", json=rev1_payload)
    assert r1.status_code == 201

    rev2_payload = {
        "effective_date": "2026-01-01",
        "monthly_fixed_gross": "65000.00",
        "reason": "ANNUAL_RAISE",
    }
    r2 = client.post(f"/api/v1/employees/{eid}/salary/revisions", json=rev2_payload)
    assert r2.status_code == 201
    assert Decimal(str(r2.json()["percent_change"])) == Decimal("30.0000")

    before_raise = client.get(f"/api/v1/employees/{eid}/salary?as_of=2025-12-31")
    assert before_raise.status_code == 200
    assert Decimal(str(before_raise.json()["monthly_fixed_gross"])) == Decimal("50000.00")

    on_raise = client.get(f"/api/v1/employees/{eid}/salary?as_of=2026-01-01")
    assert on_raise.status_code == 200
    assert Decimal(str(on_raise.json()["monthly_fixed_gross"])) == Decimal("65000.00")

    after_raise = client.get(f"/api/v1/employees/{eid}/salary?as_of=2026-06-30")
    assert after_raise.status_code == 200
    assert Decimal(str(after_raise.json()["monthly_fixed_gross"])) == Decimal("65000.00")


def test_revise_salary_validation():
    emp_payload = {
        "full_name": "Validation Test Employee",
        "work_email": "val.tester@zenithnova.com",
        "department_id": "D01",
        "role_id": "R01",
        "hire_date": "2025-01-01",
    }
    emp_res = client.post("/api/v1/employees", json=emp_payload)
    eid = emp_res.json()["employee_id"]

    client.post(
        f"/api/v1/employees/{eid}/salary/revisions",
        json={"effective_date": "2025-01-01", "monthly_fixed_gross": "40000.00", "reason": "INITIAL_HIRE"},
    )

    bad_date = client.post(
        f"/api/v1/employees/{eid}/salary/revisions",
        json={"effective_date": "2024-12-31", "monthly_fixed_gross": "45000.00", "reason": "BACKDATED"},
    )
    assert bad_date.status_code == 422

    neg_gross = client.post(
        f"/api/v1/employees/{eid}/salary/revisions",
        json={"effective_date": "2025-06-01", "monthly_fixed_gross": "-5000.00", "reason": "NEGATIVE"},
    )
    assert neg_gross.status_code == 422


def test_revise_salary_closes_old_structures():
    emp_payload = {
        "full_name": "Closing Structure Test Employee",
        "work_email": "closing.structure@zenithnova.com",
        "department_id": "D01",
        "role_id": "R03",
        "hire_date": "2025-01-01",
    }
    emp_res = client.post("/api/v1/employees", json=emp_payload)
    eid = emp_res.json()["employee_id"]

    r1 = client.post(
        f"/api/v1/employees/{eid}/salary/revisions",
        json={"effective_date": "2025-01-01", "monthly_fixed_gross": "100000.00", "reason": "INITIAL_HIRE"},
    )
    assert r1.status_code == 201

    s1 = client.get(f"/api/v1/employees/{eid}/salary?as_of=2025-06-01")
    assert s1.status_code == 200
    for comp in s1.json()["components"]:
        assert comp["effective_to"] is None

    r2 = client.post(
        f"/api/v1/employees/{eid}/salary/revisions",
        json={"effective_date": "2025-07-01", "monthly_fixed_gross": "120000.00", "reason": "PROMOTION"},
    )
    assert r2.status_code == 201

    past_structure = client.get(f"/api/v1/employees/{eid}/salary?as_of=2025-06-01")
    assert past_structure.status_code == 200
    assert Decimal(str(past_structure.json()["monthly_fixed_gross"])) == Decimal("100000.00")
    for comp in past_structure.json()["components"]:
        assert comp["effective_to"] == "2025-06-30"

    cur_structure = client.get(f"/api/v1/employees/{eid}/salary?as_of=2025-07-01")
    assert cur_structure.status_code == 200
    assert Decimal(str(cur_structure.json()["monthly_fixed_gross"])) == Decimal("120000.00")
    for comp in cur_structure.json()["components"]:
        assert comp["effective_to"] is None
