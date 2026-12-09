from app.ai.interfaces import AIJSONRequest
from app.ai.providers.mock import MockAIProvider, fake_from_schema

SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "score": {"type": "integer"},
        "tags": {"type": "array", "items": {"type": "string"}},
        "tone": {"type": "string", "enum": ["formal", "casual"]},
        "nested": {
            "type": "object",
            "properties": {"ok": {"type": "boolean"}},
            "required": ["ok"],
            "additionalProperties": False,
        },
    },
    "required": ["title", "score", "tags", "tone", "nested"],
    "additionalProperties": False,
}


def test_fake_from_schema_satisfies_required_fields():
    data = fake_from_schema(SCHEMA)

    assert set(data) == set(SCHEMA["required"])
    assert isinstance(data["title"], str)
    assert isinstance(data["score"], int)
    assert data["tags"] and isinstance(data["tags"][0], str)
    assert data["tone"] == "formal"
    assert data["nested"] == {"ok": True}


async def test_mock_provider_returns_normalized_response():
    provider = MockAIProvider()

    response = await provider.generate_json(
        AIJSONRequest(
            instructions="x",
            input_text="y",
            schema_name="thing",
            schema=SCHEMA,
        )
    )

    assert response.data["title"] == "mock title"
    # legacy dict-style access used by older call sites
    assert response["data"] is response.data
