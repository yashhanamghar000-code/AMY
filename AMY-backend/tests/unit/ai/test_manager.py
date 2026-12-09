import asyncio

import pytest

from app.ai.exceptions import AIProviderError, AIRateLimitError, AITimeoutError
from app.ai.interfaces import AIProvider, AIResponse
from app.ai.manager import AIManager
from app.core.config import Settings


class FlakyProvider(AIProvider):
    name = "flaky"

    def __init__(self, failures, error):
        self.failures = failures
        self.error = error
        self.calls = 0

    async def generate_text(self, request):
        self.calls += 1
        if self.calls <= self.failures:
            raise self.error
        return AIResponse(text="ok")

    async def generate_json(self, request):
        return AIResponse(data={"ok": True})


class SlowProvider(AIProvider):
    async def generate_text(self, request):
        await asyncio.sleep(5)

    async def generate_json(self, request):  # pragma: no cover
        await asyncio.sleep(5)


@pytest.fixture(autouse=True)
def no_backoff(monkeypatch):
    async def instant(_seconds):
        return None

    monkeypatch.setattr("app.ai.manager._backoff", instant)


def settings(**kw):
    return Settings(_env_file=None, **kw)


async def test_transient_error_is_retried():
    provider = FlakyProvider(failures=1, error=AIRateLimitError())
    manager = AIManager(settings(), provider=provider)

    response = await manager.generate_text(instructions="i", input_text="t")

    assert response.text == "ok"
    assert provider.calls == 2


async def test_non_transient_error_is_not_retried():
    provider = FlakyProvider(failures=1, error=AIProviderError())
    manager = AIManager(settings(), provider=provider)

    with pytest.raises(AIProviderError):
        await manager.generate_text(instructions="i", input_text="t")

    assert provider.calls == 1


async def test_outer_timeout():
    manager = AIManager(
        settings(ai_timeout_seconds=0.01, ai_max_retries=0),
        provider=SlowProvider(),
    )

    with pytest.raises(AITimeoutError):
        await manager.generate_text(instructions="i", input_text="t")


async def test_generate_json_passes_schema():
    provider = FlakyProvider(failures=0, error=None)
    manager = AIManager(settings(), provider=provider)

    response = await manager.generate_json(
        instructions="i",
        input_text="t",
        schema_name="s",
        schema={"type": "object"},
    )

    assert response.data == {"ok": True}
