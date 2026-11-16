from fastapi.testclient import TestClient
import pytest

from app.database import SessionLocal
from app.main import app
from app.models import User
from scripts.load_all import load_all_data


client = TestClient(app)


@pytest.fixture(scope="module", autouse=True)
def seeded_users():
    load_all_data()


def login(username="employee@zenithnova.com", password="EmployeePass123!"):
    response = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.mark.parametrize("path", [
    "/api/v1/health", "/api/v1/departments", "/api/v1/employees", "/api/v1/employees/EMP0001", "/api/v1/payroll-runs",
])
def test_missing_token_is_401(path):
    assert client.get(path).status_code == 401


@pytest.mark.parametrize("method,path", [
    ("get", "/api/v1/employees"),
    ("get", "/api/v1/invoices"),
    ("get", "/api/v1/expenses"),
    ("get", "/api/v1/payroll-runs"),
    ("delete", "/api/v1/employees/EMP0001"),
])
def test_employee_wrong_role_is_403(method, path):
    response = getattr(client, method)(path, headers=login())
    assert response.status_code == 403


def test_login_hashes_password_and_token_expires_in_30_minutes():
    with SessionLocal() as db:
        user = db.query(User).filter_by(username="employee@zenithnova.com").one()
        assert user.password_hash != "EmployeePass123!"
        assert user.password_hash.startswith("$2")
    result = client.post("/api/v1/auth/login", json={
        "username": "employee@zenithnova.com", "password": "EmployeePass123!"
    })
    assert result.status_code == 200
    assert result.json()["expires_in"] == 1800


def test_employee_cannot_change_id_to_read_another_payslip_or_employee():
    headers = login()
    assert client.get("/api/v1/employees/EMP0002", headers=headers).status_code == 403
    assert client.get("/api/v1/payslips/EMP0002/run-does-not-matter", headers=headers).status_code == 403


def test_deactivated_user_token_is_rejected_immediately():
    headers = login()
    with SessionLocal() as db:
        user = db.query(User).filter_by(username="employee@zenithnova.com").one()
        user.is_active = False
        db.commit()
    try:
        assert client.get("/api/v1/departments", headers=headers).status_code == 401
    finally:
        with SessionLocal() as db:
            user = db.query(User).filter_by(username="employee@zenithnova.com").one()
            user.is_active = True
            db.commit()
