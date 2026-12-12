"""
Deterministic offline provider.

Used for tests and for AI_PROVIDER=mock. It produces schema-valid data so
code paths that need structured output can run without any API key.
"""

import hashlib
import random
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.ai.interfaces import (
    AIJSONRequest,
    AIProvider,
    AIRequest,
    AIResponse,
    ImageOptions,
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


class MockImageProvider(ImageProvider):
    """Draws a deterministic abstract background (PNG) instead of calling a model.

    Lets the whole poster pipeline (composition, storage, preview) run
    offline in tests and in MOCK_MODE.
    """

    name = "mock"

    async def generate_image(
        self,
        prompt: str,
        output_path: Path,
        options: ImageOptions | None = None,
    ) -> ImageResult:
        options = options or ImageOptions()
        output_path = output_path.with_suffix(".png")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        seed = options.seed if options.seed is not None else _seed_from(prompt)
        if options.progress:  # same "step x of y" events as the real model
            for step in range(1, 5):
                await options.progress(step, 4)
        if options.source_image:  # "edit": shift the colours of the source a little
            from PIL import Image, ImageEnhance, ImageOps

            with Image.open(options.source_image) as source:
                picture = ImageOps.fit(source.convert("RGB"), (options.width, options.height))
            picture = ImageEnhance.Color(picture).enhance(1.0 + (options.denoise or 0.6))
            picture.save(output_path, "PNG")
        else:
            draw_abstract_background(output_path, options.width, options.height, seed)
        return ImageResult(
            file_path=str(output_path),
            mime_type="image/png",
            width=options.width,
            height=options.height,
            seed=seed,
        )


def _seed_from(text: str) -> int:
    return int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:8], 16)


def draw_abstract_background(path: Path, width: int, height: int, seed: int) -> None:
    """Soft two-colour gradient with a few translucent circles."""

    from PIL import Image, ImageDraw, ImageFilter

    rng = random.Random(seed)
    palettes = [
        ((15, 23, 42), (37, 99, 235)),
        ((17, 24, 39), (13, 148, 136)),
        ((30, 27, 75), (147, 51, 234)),
        ((12, 74, 110), (56, 189, 248)),
        ((67, 20, 7), (234, 88, 12)),
    ]
    top, bottom = palettes[seed % len(palettes)]
    small = Image.new("RGB", (64, 64))
    for y in range(64):
        t = y / 63
        row = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        for x in range(64):
            small.putpixel((x, y), row)
    image = small.resize((width, height), Image.BICUBIC).convert("RGBA")

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for _ in range(6):
        r = rng.randint(min(width, height) // 8, min(width, height) // 2)
        cx, cy = rng.randint(0, width), rng.randint(0, height)
        draw.ellipse(
            (cx - r, cy - r, cx + r, cy + r),
            fill=(255, 255, 255, rng.randint(14, 40)),
        )
    overlay = overlay.filter(ImageFilter.GaussianBlur(radius=max(4, width // 60)))
    Image.alpha_composite(image, overlay).convert("RGB").save(path, "PNG")
