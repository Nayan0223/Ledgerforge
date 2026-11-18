from fastapi.testclient import TestClient
from app.main import app
from scripts.load_all import load_all_data as seed

client = TestClient(app)


def test_health():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "ledgerforge"


def test_departments_after_seed():
    seed()
    response = client.get("/api/v1/departments")
    assert response.status_code == 200
    depts = response.json()["items"]
    assert len(depts) == 11
    first_page = client.get("/api/v1/departments?page=1&size=4").json()
    assert first_page["total"] == 11
    assert first_page["pages"] == 3
    assert len(first_page["items"]) == 4
    d01 = client.get("/api/v1/departments/D01")
    assert d01.status_code == 200
    assert d01.json()["department_id"] == "D01"
    assert d01.json()["department_name"] == "Engineering"
    assert client.get("/api/v1/departments/D99").status_code == 404
