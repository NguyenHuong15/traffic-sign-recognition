from pathlib import Path
import os
from secrets import token_hex
from tempfile import TemporaryDirectory

import pytest


@pytest.fixture(scope="session")
def client():
    with TemporaryDirectory() as directory, pytest.MonkeyPatch.context() as env:
        root = Path(directory)
        env.setenv("BACKEND_DATABASE_URL", os.getenv("TRAFFIC_TEST_DATABASE_URL", f"sqlite:///{root/'test.db'}"))
        env.setenv("BACKEND_DATA_DIR", str(root))
        env.setenv("BACKEND_DETECTION_MODE", "mock")
        env.setenv("BACKEND_MAX_UPLOAD_BYTES", "1048576")
        env.setenv("BACKEND_ADMIN_EMAIL", "test-suite-admin@example.com")
        env.setenv("BACKEND_ADMIN_PASSWORD", "test-fixture-only-2917")
        from fastapi.testclient import TestClient
        from backend.main import app

        with TestClient(app) as fixture:
            yield fixture
        from backend.database import engine

        engine.dispose()


@pytest.fixture
def account(client):
    email = f"test-{token_hex(5)}@example.com"
    credentials = {"email": email, "password": "test-fixture-only-5785"}
    response = client.post("/api/auth/register", json={**credentials, "name": "Tester"})
    assert response.status_code == 201, response.text
    result = client.post("/api/auth/login", json=credentials).json()
    return result["user"], {"Authorization": "Bearer " + result["access_token"]}, credentials
