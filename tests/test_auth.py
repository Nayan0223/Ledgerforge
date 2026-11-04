from fastapi.testclient import TestClient
import pytest

from app.config import settings
from app.database import SessionLocal
from app.main import app
from app.models import User
from scripts.load_all import load_all_data


client = TestClient(app)


@pytest.fixture(scope="module", autouse=True)
def seeded_users(monkeypatch_module):
    settings.secret_key = "test-secret-key-that-is-long-enough-for-hmac"
    load_all_data()


@pytest.fixture(scope="module")
def monkeypatch_module():
    # Module-scoped fixture counterpart because pytest's built-in monkeypatch is function scoped.
    original = settings.secret_key
    yield
    settings.secret_key = original


def login(username="employee@zenithnova.com", password="EmployeePass123!"):
    response = client.post("/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.mark.parametrize("path", [
    "/health", "/departments", "/employees", "/employees/EMP0001", "/payroll-runs",
])
def test_missing_token_is_401(path):
    assert client.get(path).status_code == 401


@pytest.mark.parametrize("method,path", [
    ("get", "/employees"),
    ("get", "/invoices"),
    ("get", "/expenses"),
    ("get", "/payroll-runs"),
    ("delete", "/employees/EMP0001"),
])
def test_employee_wrong_role_is_403(method, path):
    response = getattr(client, method)(path, headers=login())
    assert response.status_code == 403


def test_login_hashes_password_and_token_expires_in_30_minutes():
    with SessionLocal() as db:
        user = db.query(User).filter_by(username="employee@zenithnova.com").one()
        assert user.password_hash != "EmployeePass123!"
        assert user.password_hash.startswith("$2")
    result = client.post("/auth/login", json={
        "username": "employee@zenithnova.com", "password": "EmployeePass123!"
    })
    assert result.status_code == 200
    assert result.json()["expires_in"] == 1800


def test_employee_cannot_change_id_to_read_another_payslip_or_employee():
    headers = login()
    assert client.get("/employees/EMP0002", headers=headers).status_code == 403
    assert client.get("/payslips/EMP0002/run-does-not-matter", headers=headers).status_code == 403


def test_deactivated_user_token_is_rejected_immediately():
    headers = login()
    with SessionLocal() as db:
        user = db.query(User).filter_by(username="employee@zenithnova.com").one()
        user.is_active = False
        db.commit()
    try:
        assert client.get("/departments", headers=headers).status_code == 401
    finally:
        with SessionLocal() as db:
            user = db.query(User).filter_by(username="employee@zenithnova.com").one()
            user.is_active = True
            db.commit()
