"""Ollama client + provider against a fake HTTP server (no Ollama needed)."""

import json

import httpx
import pytest

from app.ai.exceptions import AIModelUnavailableError, AIOutOfMemoryError, AIResponseError
from app.ai.interfaces import AIJSONRequest, AIRequest
from app.ai.providers.ollama.ollama_client import OllamaClient
from app.ai.providers.ollama.provider import OllamaProvider
from app.core.config import Settings

SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {"title": {"type": "string"}, "tags": {"type": "array", "items": {"type": "string"}}},
    "required": ["title", "tags"],
}


class FakeOllama:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.requests: list[dict] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content or b"{}")
        self.requests.append({"path": request.url.path, **body})
        reply = self.replies.pop(0)
        if isinstance(reply, httpx.Response):
            return reply
        return httpx.Response(200, json=reply)


def chat(content, **extra):
    return {"model": "qwen3:8b", "message": {"role": "assistant", "content": content}, "done": True, **extra}


def provider(fake, **settings):
    s = Settings(ai_provider="ollama", mock_mode=False, ollama_json_repairs=1, **settings)
    return OllamaProvider(s, OllamaClient(s.ollama_base_url, transport=httpx.MockTransport(fake)))


async def test_json_answer_is_validated_and_sent_with_schema():
    fake = FakeOllama(chat('{"title": "Hi", "tags": ["a"]}', prompt_eval_count=12, eval_count=7))
    resp = await provider(fake).generate_json(
        AIJSONRequest(instructions="x", input_text="y", schema=SCHEMA, schema_name="t")
    )
    assert resp.data == {"title": "Hi", "tags": ["a"]}
    assert (resp.input_tokens, resp.output_tokens) == (12, 7)
    sent = fake.requests[0]
    assert sent["path"] == "/api/chat" and sent["format"] == SCHEMA and sent["stream"] is False
    assert sent["think"] is False and sent["options"]["num_ctx"] == 8192


async def test_invalid_json_gets_one_repair_round():
    fake = FakeOllama(chat('{"title": 3}'), chat('```json\n{"title": "Ok", "tags": []}\n```'))
    resp = await provider(fake).generate_json(AIJSONRequest(instructions="x", input_text="y", schema=SCHEMA))
    assert resp.data == {"title": "Ok", "tags": []}
    assert len(fake.requests) == 2
    assert fake.requests[1]["messages"][-1]["role"] == "user"


async def test_gives_up_after_repairs():
    fake = FakeOllama(chat("nope"), chat("still nope"))
    with pytest.raises(AIResponseError):
        await provider(fake).generate_json(AIJSONRequest(instructions="x", input_text="y", schema=SCHEMA))


async def test_cut_off_answer_is_an_error():
    fake = FakeOllama(chat("partial", done_reason="length"))
    with pytest.raises(AIResponseError):
        await provider(fake).generate_text(AIRequest(instructions="x", input_text="y"))


async def test_text_answer():
    fake = FakeOllama(chat("Hello world"))
    resp = await provider(fake).generate_text(AIRequest(instructions="x", input_text="y"))
    assert resp.text == "Hello world"


async def test_model_not_installed():
    fake = FakeOllama(httpx.Response(404, json={"error": "model 'qwen3:8b' not found"}))
    with pytest.raises(AIModelUnavailableError):
        await provider(fake).generate_text(AIRequest(instructions="x", input_text="y"))


async def test_out_of_memory():
    fake = FakeOllama(httpx.Response(500, json={"error": "CUDA error: out of memory"}))
    with pytest.raises(AIOutOfMemoryError):
        await provider(fake).generate_text(AIRequest(instructions="x", input_text="y"))


async def test_not_running():
    def refuse(request):
        raise httpx.ConnectError("refused")

    s = Settings(ai_provider="ollama", mock_mode=False)
    p = OllamaProvider(s, OllamaClient(s.ollama_base_url, transport=httpx.MockTransport(refuse)))
    with pytest.raises(AIModelUnavailableError):
        await p.generate_text(AIRequest(instructions="x", input_text="y"))


async def test_think_flag_is_dropped_when_model_rejects_it():
    fake = FakeOllama(
        httpx.Response(400, json={"error": "model does not support thinking (think)"}), chat("ok")
    )
    resp = await provider(fake).generate_text(AIRequest(instructions="x", input_text="y"))
    assert resp.text == "ok"
    assert "think" in fake.requests[0] and "think" not in fake.requests[1]
