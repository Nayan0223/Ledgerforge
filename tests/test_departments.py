"""Tests for health check and department endpoints."""

from fastapi.testclient import TestClient
from app.main import app
from scripts.seed_example import main as seed

client = TestClient(app)


def test_health():
    """Verifies that the /health endpoint is operational."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "ledgerforge"


def test_departments_after_seed():
    """Verifies that all 11 departments are loaded and returned by /departments."""
    seed()
    response = client.get("/departments")
    assert response.status_code == 200
    depts = response.json()
    assert len(depts) == 11
    # Check that D01 exists
    d01 = client.get("/departments/D01")
    assert d01.status_code == 200
    assert d01.json()["department_id"] == "D01"
    assert d01.json()["department_name"] == "Engineering"
    # Unknown department returns 404
    assert client.get("/departments/D99").status_code == 404
