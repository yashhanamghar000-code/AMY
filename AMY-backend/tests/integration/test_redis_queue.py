"""QUEUE_BACKEND=redis: the API enqueues, a worker consumes (fakeredis)."""

import asyncio

import pytest
from fastapi.testclient import TestClient

from tests.conftest import Account, onboard
from tests.helpers import wait_for_task

fakeredis = pytest.importorskip("fakeredis")


@pytest.fixture
def redis_client(monkeypatch):
    from app.core import redis as redis_module
    from app.core.config import get_settings

    monkeypatch.setenv("QUEUE_BACKEND", "redis")
    monkeypatch.setenv("REDIS_URL", "redis://fake")
    get_settings.cache_clear()
    redis_module.set_redis(fakeredis.FakeAsyncRedis(decode_responses=True))
    from app.main import app

    with TestClient(app) as client:
        yield client
    redis_module.set_redis(None)


def test_command_runs_on_worker(redis_client):
    from app.core.redis import get_redis
    from app.jobs import QUEUE_KEY
    from app.jobs.worker import consume

    account = Account(redis_client, "q@acme.test")
    onboard(account)
    task_id = account.post("/api/v1/amy/command", json={"message": "Research AI agent trends"}).json()[
        "data"
    ]["task_id"]
    assert account.get(f"/api/v1/tasks/{task_id}").json()["data"]["status"] == "QUEUED"
    assert redis_client.portal.call(get_redis().llen, QUEUE_KEY) == 1

    async def run_worker_briefly():
        stop = asyncio.Event()
        worker = asyncio.create_task(consume(stop))
        await asyncio.sleep(1.5)
        stop.set()
        await worker

    redis_client.portal.call(run_worker_briefly)
    assert wait_for_task(account, task_id)["status"] == "COMPLETED"
