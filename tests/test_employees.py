"""Comprehensive test suite for Employee and Team APIs (Day 4)."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from scripts.load_all import load_all_data

client = TestClient(app)


@pytest.fixture(scope="module", autouse=True)
def setup_database():
    """Ensure database is loaded before running employee tests and restored after."""
    load_all_data()
    yield
    load_all_data()


def test_list_employees_pagination():
    """Test 1: Verifies pagination structure and default size of 20."""
    response = client.get("/employees?page=1&size=20")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data
    assert "page" in data
    assert "size" in data
    assert "pages" in data
    assert data["total"] == 745
    assert len(data["items"]) == 20
    assert data["page"] == 1
    assert data["size"] == 20
    assert data["pages"] == 38  # ceil(745 / 20)


def test_list_employees_no_sensitive_fields():
    """Test 2: Verifies sensitive fields like date_of_birth are excluded from public lists."""
    response = client.get("/employees?page=1&size=5")
    assert response.status_code == 200
    items = response.json()["items"]
    for item in items:
        assert "date_of_birth" not in item
        assert "personal_email" not in item
        assert "gender" not in item
        assert "work_email" in item
        assert "employee_id" in item


def test_list_employees_search():
    """Test 3: Search by full name or work email."""
    # Search for CEO 'Vikram'
    response = client.get("/employees?search=Vikram")
    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) >= 1
    assert any("Vikram" in emp["full_name"] for emp in items)

    # Search for specific email domain
    response_email = client.get("/employees?search=zenithnova.com")
    assert response_email.status_code == 200
    assert response_email.json()["total"] == 745


def test_list_employees_department_filter():
    """Test 4: Filter employees by department ID."""
    response = client.get("/employees?department_id=D01&size=100")
    assert response.status_code == 200
    items = response.json()["items"]
    for emp in items:
        assert emp["department_id"] == "D01"


def test_get_employee_success():
    """Test 5: Retrieve a specific employee by ID."""
    response = client.get("/employees/EMP0001")
    assert response.status_code == 200
    data = response.json()
    assert data["employee_id"] == "EMP0001"
    assert data["full_name"] == "Vikram Rajan"
    assert data["department_id"] == "D01"
    assert data["is_active"] is True


def test_get_employee_not_found_404():
    """Test 6: Unknown employee ID returns 404."""
    response = client.get("/employees/EMP999999")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_create_employee_success():
    """Test 7: Create a new employee with valid parameters."""
    payload = {
        "full_name": "Arunachalam Muruganantham",
        "work_email": "arun.murugan@zenithnova.com",
        "phone": "+91-9988776655",
        "department_id": "D01",
        "role_id": "R01",
        "manager_id": "EMP0001",
        "hire_date": "2026-09-01",
        "work_location": "Bengaluru",
        "work_mode": "HYBRID",
        "employment_type": "PERMANENT",
        "city": "Bengaluru",
        "state": "Karnataka",
    }
    response = client.post("/employees", json=payload)
    assert response.status_code == 201
    created = response.json()
    assert created["full_name"] == "Arunachalam Muruganantham"
    assert created["work_email"] == "arun.murugan@zenithnova.com"
    assert created["department_id"] == "D01"
    assert created["employee_id"].startswith("EMP")
    assert created["is_active"] is True


def test_create_employee_validation_errors_422():
    """Test 8: Bad data triggers validation error (422)."""
    # Empty full name
    bad_payload_name = {
        "full_name": "   ",
        "work_email": "badname@zenithnova.com",
        "department_id": "D01",
        "role_id": "R01",
        "hire_date": "2026-09-01",
    }
    r1 = client.post("/employees", json=bad_payload_name)
    assert r1.status_code == 422

    # Invalid email format
    bad_payload_email = {
        "full_name": "Valid Name",
        "work_email": "not-a-valid-email",
        "department_id": "D01",
        "role_id": "R01",
        "hire_date": "2026-09-01",
    }
    r2 = client.post("/employees", json=bad_payload_email)
    assert r2.status_code == 422

    # Non-existent department
    bad_payload_dept = {
        "full_name": "Valid Name",
        "work_email": "dept.bad@zenithnova.com",
        "department_id": "D9999",
        "role_id": "R01",
        "hire_date": "2026-09-01",
    }
    r3 = client.post("/employees", json=bad_payload_dept)
    assert r3.status_code == 422


def test_update_employee_patch():
    """Test 9: Partial update of an employee via PATCH."""
    update_payload = {
        "work_location": "Hyderabad",
        "work_mode": "REMOTE",
        "phone": "+91-1122334455",
    }
    response = client.patch("/employees/EMP0001", json=update_payload)
    assert response.status_code == 200
    updated = response.json()
    assert updated["work_location"] == "Hyderabad"
    assert updated["work_mode"] == "REMOTE"
    assert updated["phone"] == "+91-1122334455"


def test_soft_delete_preserves_history():
    """Test 10: Soft delete sets exit_date and is_active=False without deleting record."""
    # Create employee to delete
    temp_payload = {
        "full_name": "Departing Employee",
        "work_email": "departing.emp@zenithnova.com",
        "department_id": "D02",
        "role_id": "R09",
        "hire_date": "2026-01-01",
    }
    create_res = client.post("/employees", json=temp_payload)
    emp_id = create_res.json()["employee_id"]

    # Delete (soft delete)
    del_res = client.delete(f"/employees/{emp_id}?exit_date=2026-09-30")
    assert del_res.status_code == 200
    deleted_data = del_res.json()
    assert deleted_data["is_active"] is False
    assert deleted_data["exit_date"] == "2026-09-30"

    # Verify employee still exists in database when fetched directly
    fetch_res = client.get(f"/employees/{emp_id}")
    assert fetch_res.status_code == 200
    assert fetch_res.json()["is_active"] is False


def test_get_team_direct_reports():
    """Test 11: Team endpoint returns direct reports for a manager."""
    # CEO EMP0001 has department heads reporting
    response = client.get("/employees/EMP0001/team")
    assert response.status_code == 200
    team = response.json()
    assert isinstance(team, list)
    assert len(team) > 0
    for report in team:
        assert report["manager_id"] == "EMP0001"


def test_get_team_unknown_manager_404():
    """Test 12: Team endpoint returns 404 for unknown manager."""
    response = client.get("/employees/EMP9999/team")
    assert response.status_code == 404
