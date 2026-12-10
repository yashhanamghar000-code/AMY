import os
import tempfile
from pathlib import Path

# Tests always run fully offline in mock mode, whatever a local .env says.
os.environ["MOCK_MODE"] = "true"
os.environ["AI_PROVIDER"] = "mock"
os.environ["AI_IMAGE_PROVIDER"] = "mock"
os.environ["APP_ENV"] = "test"
os.environ["QUEUE_BACKEND"] = "inprocess"
os.environ["REDIS_URL"] = ""
os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["SCHEDULER_POLL_SECONDS"] = "3600"
os.environ["STRIPE_SECRET_KEY"] = ""
os.environ["SMTP_HOST"] = ""
os.environ["STORAGE_BACKEND"] = "local"
os.environ["STORAGE_PATH"] = tempfile.mkdtemp(prefix="amy-test-storage-")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import get_settings  # noqa: E402

CLIENT_HEADER = {"X-AMY-Client": "tests"}


def _reset_postgres(url: str) -> None:
    import asyncio

    from sqlalchemy.ext.asyncio import create_async_engine

    import app.db.models  # noqa: F401
    from app.db.base import Base

    async def reset() -> None:
        engine = create_async_engine(url)
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)
            await connection.run_sync(Base.metadata.create_all)
        await engine.dispose()

    asyncio.run(reset())


@pytest.fixture(autouse=True)
def fresh_database(tmp_path: Path, monkeypatch):
    """Every test gets its own empty database.

    SQLite file by default. Set AMY_TEST_DATABASE_URL to a throw-away
    PostgreSQL database to run the suite against PostgreSQL (its tables
    are dropped and recreated before every test).
    """

    postgres_url = os.environ.get("AMY_TEST_DATABASE_URL")
    monkeypatch.setenv(
        "DATABASE_URL", postgres_url or f"sqlite+aiosqlite:///{(tmp_path / 'amy.db').as_posix()}"
    )
    get_settings.cache_clear()
    if postgres_url:
        _reset_postgres(get_settings().database_url)
    from app.core.rate_limit import reset_memory_limits
    from app.storage_backends import reset_storage

    reset_memory_limits()
    reset_storage()
    yield
    get_settings.cache_clear()


@pytest.fixture
def client():
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


class Account:
    """A signed-in user with a workspace, for API tests."""

    def __init__(self, client: TestClient, email: str, workspace: str | None = "Acme Analytics"):
        self.client = client
        self.email = email
        response = client.post(
            "/api/v1/auth/signup",
            json={
                "email": email,
                "password": "correct-horse-1",
                "full_name": email.split("@")[0].title(),
                "workspace_name": workspace,
            },
            headers=CLIENT_HEADER,
        )
        assert response.status_code == 200, response.text
        data = response.json()["data"]
        self.user = data["user"]
        self.workspaces = data["workspaces"]
        self.token = client.cookies.get(get_settings().session_cookie_name)
        client.cookies.clear()  # each Account sends its own token explicitly
        self.workspace_id = self.workspaces[0]["id"] if self.workspaces else None

    def headers(self, workspace_id: str | None = None) -> dict[str, str]:
        headers = {**CLIENT_HEADER, "Authorization": f"Bearer {self.token}"}
        if workspace_id or self.workspace_id:
            headers["X-AMY-Workspace"] = workspace_id or self.workspace_id
        return headers

    def get(self, path: str, **kwargs):
        return self.client.get(path, headers=self.headers(kwargs.pop("workspace_id", None)), **kwargs)

    def post(self, path: str, json=None, **kwargs):
        return self.client.post(
            path, json=json, headers=self.headers(kwargs.pop("workspace_id", None)), **kwargs
        )

    def put(self, path: str, json=None, **kwargs):
        return self.client.put(
            path, json=json, headers=self.headers(kwargs.pop("workspace_id", None)), **kwargs
        )

    def patch(self, path: str, json=None, **kwargs):
        return self.client.patch(
            path, json=json, headers=self.headers(kwargs.pop("workspace_id", None)), **kwargs
        )

    def delete(self, path: str, **kwargs):
        return self.client.delete(path, headers=self.headers(kwargs.pop("workspace_id", None)), **kwargs)


@pytest.fixture
def account(client):
    return Account(client, "owner@acme.test")


@pytest.fixture
def make_account(client):
    def factory(email: str, workspace: str | None = "Workspace"):
        return Account(client, email, workspace)

    return factory


def onboard(account: Account, **overrides) -> None:
    profile = {
        "company_name": "Acme Analytics",
        "industry": "Data analytics software",
        "description": "Acme helps retailers forecast demand.",
        "target_audience": ["Retail CFOs", "Supply chain leads"],
        "brand_voice": "Clear, practical, friendly",
        "content_pillars": ["Forecasting", "Inventory"],
        "preferred_hashtags": ["#Retail", "#Forecasting"],
        **overrides,
    }
    assert account.put("/api/v1/workspaces/current/profile", json=profile).status_code == 200
    assert account.post("/api/v1/workspaces/current/onboarding/complete").status_code == 200
