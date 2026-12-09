"""
Deterministic offline provider.

Used for tests and for AI_PROVIDER=mock. It produces schema-valid data so
code paths that need structured output can run without any API key.
"""

from pathlib import Path
from typing import Any
from uuid import uuid4

from app.ai.interfaces import (
    AIJSONRequest,
    AIProvider,
    AIRequest,
    AIResponse,
    ImageProvider,
    ImageResult,
)


def fake_from_schema(schema: dict[str, Any], hint: str = "value") -> Any:
    """Build a minimal value that satisfies a (strict) JSON schema."""

    if "enum" in schema and schema["enum"]:
        return schema["enum"][0]

    schema_type = schema.get("type")

    if isinstance(schema_type, list):
        schema_type = next(
            (item for item in schema_type if item != "null"),
            "null",
        )

    if schema_type == "object":
        return {
            key: fake_from_schema(value, key)
            for key, value in schema.get("properties", {}).items()
        }
    if schema_type == "array":
        return [fake_from_schema(schema.get("items", {}), hint)]
    if schema_type == "string":
        return f"mock {hint}"
    if schema_type == "integer":
        return 1
    if schema_type == "number":
        return 1.0
    if schema_type == "boolean":
        return True
    return None


class MockAIProvider(AIProvider):
    name = "mock"
    supports_web_search = True

    async def generate_text(self, request: AIRequest) -> AIResponse:
        return AIResponse(
            text=f"Mock response for: {request.input_text[:200]}",
            response_id=f"mock-{uuid4()}",
            model="mock",
        )

    async def generate_json(self, request: AIJSONRequest) -> AIResponse:
        return AIResponse(
            data=fake_from_schema(request.schema, request.schema_name),
            response_id=f"mock-{uuid4()}",
            model="mock",
        )


_SVG_TEMPLATE = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="1200"'
    ' viewBox="0 0 1200 1200">\n'
    '  <rect width="1200" height="1200" fill="#0f172a"/>\n'
    '  <text x="600" y="560" text-anchor="middle" font-family="Arial"'
    ' font-size="56" fill="#f8fafc">AMY visual concept</text>\n'
    '  <text x="600" y="640" text-anchor="middle" font-family="Arial"'
    ' font-size="28" fill="#94a3b8">{caption}</text>\n'
    "</svg>\n"
)


class MockImageProvider(ImageProvider):
    """Writes an SVG placeholder instead of calling an image model."""

    name = "mock"

    async def generate_image(self, prompt: str, output_path: Path) -> ImageResult:
        output_path = output_path.with_suffix(".svg")
        output_path.parent.mkdir(parents=True, exist_ok=True)

        caption = (
            prompt[:60]
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )
        output_path.write_text(
            _SVG_TEMPLATE.format(caption=caption),
            encoding="utf-8",
        )

        return ImageResult(
            file_path=str(output_path),
            mime_type="image/svg+xml",
        )
