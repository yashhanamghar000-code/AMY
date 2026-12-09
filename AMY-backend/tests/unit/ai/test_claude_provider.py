"""ClaudeProvider tests with a fake SDK client (no network, no real key)."""

import json
from types import SimpleNamespace

import pytest

from app.ai.exceptions import AIResponseError
from app.ai.interfaces import AIJSONRequest, AIRequest
from app.ai.providers.claude import ClaudeProvider
from app.core.config import Settings


def message(stop_reason, *texts):
    return SimpleNamespace(
        id="msg_test",
        model="test-model",
        stop_reason=stop_reason,
        content=[SimpleNamespace(type="text", text=t) for t in texts],
        usage=SimpleNamespace(input_tokens=10, output_tokens=5),
    )


class FakeStream:
    def __init__(self, result):
        self.result = result

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def get_final_message(self):
        return self.result


class FakeMessages:
    def __init__(self, results):
        self.results = list(results)
        self.calls = []

    def stream(self, **params):
        self.calls.append(params)
        return FakeStream(self.results.pop(0))


def make_provider(results, fallback=True):
    provider = ClaudeProvider(
        Settings(
            _env_file=None,
            anthropic_api_key="test-placeholder",
            claude_refusal_fallback=fallback,
        )
    )
    messages = FakeMessages(results)
    provider.client = SimpleNamespace(
        messages=messages,
        beta=SimpleNamespace(messages=messages),
    )
    return provider, messages


SCHEMA = {
    "type": "object",
    "properties": {"a": {"type": "string"}},
    "required": ["a"],
    "additionalProperties": False,
}


async def test_generate_json_uses_output_config_and_parses():
    provider, messages = make_provider([message("end_turn", json.dumps({"a": "b"}))])

    response = await provider.generate_json(
        AIJSONRequest(
            instructions="sys",
            input_text="hi",
            schema_name="x",
            schema=SCHEMA,
            use_web_search=True,
        )
    )

    assert response.data == {"a": "b"}
    params = messages.calls[0]
    assert params["model"] == "claude-opus-5-5"
    expected_format = {"type": "json_schema", "schema": SCHEMA}
    assert params["output_config"]["format"] == expected_format
    assert params["tools"][0]["type"] == "web_search_20260318"
    assert params["fallbacks"] == "default"
    assert "thinking" not in params  # adaptive by default on this model


async def test_pause_turn_is_continued():
    provider, messages = make_provider(
        [message("pause_turn", "partial"), message("end_turn", "done")],
        fallback=False,
    )

    response = await provider.generate_text(AIRequest(instructions="s", input_text="q"))

    assert response.text == "done"
    assert len(messages.calls) == 2
    assert messages.calls[1]["messages"][-1]["role"] == "assistant"
    assert "fallbacks" not in messages.calls[0]


@pytest.mark.parametrize("reason", ["refusal", "max_tokens"])
async def test_unusable_stop_reasons_raise(reason):
    provider, _ = make_provider([message(reason, "")])

    with pytest.raises(AIResponseError):
        await provider.generate_text(AIRequest(instructions="s", input_text="q"))


async def test_invalid_json_raises():
    provider, _ = make_provider([message("end_turn", "not json")])

    with pytest.raises(AIResponseError):
        await provider.generate_json(
            AIJSONRequest(instructions="s", input_text="q", schema=SCHEMA)
        )
