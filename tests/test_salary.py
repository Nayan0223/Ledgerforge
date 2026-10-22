"""Comprehensive test suite for Salary Structures and Revision History (Day 5)."""

from datetime import date
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient

from app.main import app
from scripts.load_all import load_all_data

client = TestClient(app)


@pytest.fixture(scope="module", autouse=True)
def setup_database():
    """Ensure database is seeded before running salary tests and restored after."""
    load_all_data()
    yield
    load_all_data()


def test_get_salary_structure_success():
    """Test 1: Read active salary structure as of demo date."""
    response = client.get("/employees/EMP0001/salary?as_of=2026-09-30")
    assert response.status_code == 200
    data = response.json()
    assert data["employee_id"] == "EMP0001"
    assert "monthly_fixed_gross" in data
    assert Decimal(str(data["monthly_fixed_gross"])) > 0
    assert "components" in data
    assert len(data["components"]) > 0

    # Verify components have codes and Decimal-compatible amounts
    component_codes = [c["component_code"] for c in data["components"]]
    assert "BASIC" in component_codes
    assert "HRA" in component_codes


def test_salary_structure_not_found_404():
    """Test 2: Unknown employee returns 404."""
    response = client.get("/employees/EMP999999/salary")
    assert response.status_code == 404


def test_salary_decimal_precision():
    """Test 3: Money uses Decimal without floating point inaccuracies."""
    response = client.get("/employees/EMP0001/salary?as_of=2026-09-30")
    assert response.status_code == 200
    data = response.json()
    gross = Decimal(str(data["monthly_fixed_gross"]))

    # Sum earning components
    earnings_sum = sum(
        Decimal(str(c["amount"]))
        for c in data["components"]
        if c["component_type"] == "EARNING"
    )
    assert gross == earnings_sum, f"Gross {gross} does not match earnings sum {earnings_sum}"


def test_salary_revisions_history():
    """Test 4: Revision history returns chronological changes and reasons."""
    response = client.get("/employees/EMP0001/salary/revisions")
    assert response.status_code == 200
    revisions = response.json()
    assert isinstance(revisions, list)
    assert len(revisions) >= 1
    # Check fields
    rev = revisions[0]
    assert "revision_id" in rev
    assert "employee_id" in rev
    assert "effective_date" in rev
    assert "new_gross" in rev
    assert "reason" in rev


def test_salary_boundary_dates():
    """Test 5: Boundary-date testing (Raise effective on Jan 1: pay on Dec 31 vs pay on Jan 1)."""
    # Create a fresh employee with known hire date and initial salary
    emp_payload = {
        "full_name": "Boundary Test Employee",
        "work_email": "boundary.tester@zenithnova.com",
        "department_id": "D01",
        "role_id": "R02",
        "hire_date": "2025-06-01",
    }
    emp_res = client.post("/employees", json=emp_payload)
    assert emp_res.status_code == 201
    eid = emp_res.json()["employee_id"]

    # Set initial salary on 2025-06-01
    rev1_payload = {
        "effective_date": "2025-06-01",
        "monthly_fixed_gross": "50000.00",
        "reason": "INITIAL_HIRE",
    }
    r1 = client.post(f"/employees/{eid}/salary/revisions", json=rev1_payload)
    assert r1.status_code == 201

    # Give a raise effective exactly on 2026-01-01
    rev2_payload = {
        "effective_date": "2026-01-01",
        "monthly_fixed_gross": "65000.00",
        "reason": "ANNUAL_RAISE",
    }
    r2 = client.post(f"/employees/{eid}/salary/revisions", json=rev2_payload)
    assert r2.status_code == 201
    assert Decimal(str(r2.json()["percent_change"])) == Decimal("30.0000")

    # Day BEFORE raise: 2025-12-31 MUST return exactly 50000.00
    before_raise = client.get(f"/employees/{eid}/salary?as_of=2025-12-31")
    assert before_raise.status_code == 200
    assert Decimal(str(before_raise.json()["monthly_fixed_gross"])) == Decimal("50000.00")

    # Day OF raise: 2026-01-01 MUST return exactly 65000.00
    on_raise = client.get(f"/employees/{eid}/salary?as_of=2026-01-01")
    assert on_raise.status_code == 200
    assert Decimal(str(on_raise.json()["monthly_fixed_gross"])) == Decimal("65000.00")

    # Future date: 2026-06-30 MUST return 65000.00
    after_raise = client.get(f"/employees/{eid}/salary?as_of=2026-06-30")
    assert after_raise.status_code == 200
    assert Decimal(str(after_raise.json()["monthly_fixed_gross"])) == Decimal("65000.00")


def test_revise_salary_validation():
    """Test 6: Validation rejects back-dated revision or negative gross."""
    emp_payload = {
        "full_name": "Validation Test Employee",
        "work_email": "val.tester@zenithnova.com",
        "department_id": "D01",
        "role_id": "R01",
        "hire_date": "2025-01-01",
    }
    emp_res = client.post("/employees", json=emp_payload)
    eid = emp_res.json()["employee_id"]

    # Initial revision
    client.post(
        f"/employees/{eid}/salary/revisions",
        json={"effective_date": "2025-01-01", "monthly_fixed_gross": "40000.00", "reason": "INITIAL_HIRE"},
    )

    # Invalid: Effective date on or before latest revision date
    bad_date = client.post(
        f"/employees/{eid}/salary/revisions",
        json={"effective_date": "2024-12-31", "monthly_fixed_gross": "45000.00", "reason": "BACKDATED"},
    )
    assert bad_date.status_code == 422

    # Invalid: Negative gross salary
    neg_gross = client.post(
        f"/employees/{eid}/salary/revisions",
        json={"effective_date": "2025-06-01", "monthly_fixed_gross": "-5000.00", "reason": "NEGATIVE"},
    )
    assert neg_gross.status_code == 422


def test_revise_salary_closes_old_structures():
    """Test 7: Verify that creating a revision closes open salary structures with effective_to."""
    emp_payload = {
        "full_name": "Closing Structure Test Employee",
        "work_email": "closing.structure@zenithnova.com",
        "department_id": "D01",
        "role_id": "R03",
        "hire_date": "2025-01-01",
    }
    emp_res = client.post("/employees", json=emp_payload)
    eid = emp_res.json()["employee_id"]

    # Initial pay
    r1 = client.post(
        f"/employees/{eid}/salary/revisions",
        json={"effective_date": "2025-01-01", "monthly_fixed_gross": "100000.00", "reason": "INITIAL_HIRE"},
    )
    assert r1.status_code == 201

    # Check structure as of 2025-06-01 (should have effective_to is None)
    s1 = client.get(f"/employees/{eid}/salary?as_of=2025-06-01")
    assert s1.status_code == 200
    for comp in s1.json()["components"]:
        assert comp["effective_to"] is None

    # Revise pay on 2025-07-01
    r2 = client.post(
        f"/employees/{eid}/salary/revisions",
        json={"effective_date": "2025-07-01", "monthly_fixed_gross": "120000.00", "reason": "PROMOTION"},
    )
    assert r2.status_code == 201

    # Fetch past structure: effective_to should now be closed to '2025-06-30'
    past_structure = client.get(f"/employees/{eid}/salary?as_of=2025-06-01")
    assert past_structure.status_code == 200
    assert Decimal(str(past_structure.json()["monthly_fixed_gross"])) == Decimal("100000.00")
    for comp in past_structure.json()["components"]:
        assert comp["effective_to"] == "2025-06-30"

    # Fetch current structure: effective_to is None
    cur_structure = client.get(f"/employees/{eid}/salary?as_of=2025-07-01")
    assert cur_structure.status_code == 200
    assert Decimal(str(cur_structure.json()["monthly_fixed_gross"])) == Decimal("120000.00")
    for comp in cur_structure.json()["components"]:
        assert comp["effective_to"] is None

