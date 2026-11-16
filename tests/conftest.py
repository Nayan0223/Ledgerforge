import pytest

from app.config import settings
from app.main import app
from scripts.load_all import load_all_data
from fastapi.testclient import TestClient

_admin_headers = None


@pytest.fixture(scope="session", autouse=True)
def seeded_demo_accounts():
    settings.secret_key = "test-secret-key-for-ledgerforge-tests"
    load_all_data()


@pytest.fixture(autouse=True)
def authorize_legacy_api_tests(request):
    """Give pre-auth API tests an admin session while keeping auth tests explicit."""
    if request.module.__name__.endswith("test_auth"):
        return
    if request.node.name == "test_missing_token_is_refused":
        client = getattr(request.module, "client", None)
        if isinstance(client, TestClient):
            client.headers.pop("Authorization", None)
        return
    client = getattr(request.module, "client", None)
    if client is None:
        return
    if not isinstance(client, TestClient):
        return
    global _admin_headers
    if _admin_headers is None:
        response = client.post("/api/v1/auth/login", json={
            "username": "admin@zenithnova.com",
            "password": "AdminPass123!",
        })
        assert response.status_code == 200, response.text
        _admin_headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    client.headers.update(_admin_headers)
