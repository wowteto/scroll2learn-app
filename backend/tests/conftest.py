import os
import tempfile
from pathlib import Path

import pytest

# Must be set before importing the app so settings bind to the test database.
TEST_DB = os.path.join(tempfile.gettempdir(), "shuaxue_test.db")
if os.path.exists(TEST_DB):
    os.remove(TEST_DB)
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.replace(os.sep, '/')}"
os.environ["JWT_SECRET"] = "test-only-secret"
os.environ["ADMIN_TOKEN"] = "test-admin-token"
os.environ["SEED_POSTS"] = "true"
os.environ["AI_PROVIDER"] = "offline"
os.environ["AI_DAILY_BUDGET_USD"] = "0"

# 测试绝不写真实的 backend/local_config.json
TEST_LOCAL_CONFIG = os.path.join(tempfile.gettempdir(), "shuaxue_local_config_test.json")
if os.path.exists(TEST_LOCAL_CONFIG):
    os.remove(TEST_LOCAL_CONFIG)
os.environ["LOCAL_CONFIG_PATH"] = TEST_LOCAL_CONFIG

from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services.seed import seed_database  # noqa: E402


@pytest.fixture(autouse=True)
def _clean_local_providers(monkeypatch):
    """Every test starts without a user-imported provider on disk."""
    from app import deps, local_settings

    owner = Path(tempfile.gettempdir()) / "shuaxue_owner_token_test.txt"
    if owner.exists():
        owner.unlink()
    monkeypatch.setattr(deps, "OWNER_TOKEN_FILE", owner)
    local_settings.clear_all()
    yield
    local_settings.clear_all()


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_database(db)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def auth(client):
    response = client.post("/api/auth/anonymous")
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {
        "headers": {"Authorization": f"Bearer {token}"},
        "user": response.json()["user"],
        "token": token,
    }


@pytest.fixture()
def second_auth(client):
    response = client.post("/api/auth/anonymous")
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {
        "headers": {"Authorization": f"Bearer {token}"},
        "user": response.json()["user"],
        "token": token,
    }
