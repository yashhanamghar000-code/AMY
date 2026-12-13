"""
Real inference check for the two local models (run on the GPU machine).

    python -m scripts.check_local_ai              # text + image + poster
    python -m scripts.check_local_ai --text-only
    python -m scripts.check_local_ai --image-only
    python -m scripts.check_local_ai --topic "Carbon CO2 coming soon"   # the real poster pipeline

Uses the OLLAMA_* / COMFYUI_* settings from .env (MOCK_MODE is ignored here).
Writes the results to storage/model-check/ and prints timings. No data leaves
the machine.
"""

import argparse
import asyncio
import os
import sys
import time
from pathlib import Path

from app.ai.exceptions import AIProviderError
from app.ai.interfaces import AIJSONRequest, ImageOptions
from app.ai.providers.comfyui.provider import ComfyUIImageProvider
from app.ai.providers.ollama.provider import OllamaProvider
from app.core.config import Settings

SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "headline": {"type": "string"},
        "points": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["headline", "points"],
}

OUT = Path("storage/model-check")


def settings() -> Settings:
    return Settings(mock_mode=False, ai_provider="ollama", ai_image_provider="comfyui")


async def check_text(s: Settings) -> dict:
    start = time.perf_counter()
    response = await OllamaProvider(s).generate_json(
        AIJSONRequest(
            instructions="You write short LinkedIn content for a retail analytics company.",
            input_text="Give a poster headline and three short points about weekly demand forecasting.",
            schema_name="check",
            schema=SCHEMA,
            max_output_tokens=600,
        )
    )
    seconds = time.perf_counter() - start
    print(f"  model:   {response.model}")
    print(f"  time:    {seconds:.1f}s  (tokens in/out: {response.input_tokens}/{response.output_tokens})")
    print(f"  output:  {response.data}")
    return response.data or {}


async def check_image(s: Settings, headline: str) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    result = await ComfyUIImageProvider(s).generate_image(
        "modern retail warehouse with neat shelves, soft morning light, professional photography, no text",
        OUT / "background",
        ImageOptions(width=1024, height=1024, negative_prompt="text, letters, watermark, logo", seed=1234),
    )
    seconds = time.perf_counter() - start
    print(f"  image:   {result.file_path} ({result.width}x{result.height}, seed {result.seed})")
    print(f"  time:    {seconds:.1f}s")
    from app.ai.image_quality import assess_file

    report = assess_file(result.file_path)
    # The provider already rejects noise/black/blank images (AIBadImageError).
    print(f"  quality: {'ok' if report.ok else report.reason} "
          f"(neighbour correlation {report.correlation:.2f}, contrast {report.stddev:.0f})")

    from PIL import Image

    from app.services.poster.poster_composer import PosterSpec, render_png, save

    with Image.open(result.file_path) as background:
        poster = render_png(
            background.convert("RGB"),
            PosterSpec(headline=headline, subtitle="Local model check", cta="Learn more", brand_name="AMY"),
        )
    path = save(poster, OUT / "poster.png", "png")
    print(f"  poster:  {path}")
    return path


async def check_topic(topic: str, style: str) -> int:
    """The poster pipeline for one topic: content model brief -> SDXL prompt -> image. Prints each step."""

    os.environ.update(MOCK_MODE="false", AI_PROVIDER="ollama", AI_IMAGE_PROVIDER="comfyui")
    from app.ai.manager import get_ai_manager
    from app.core.config import get_settings
    from app.services import content_service
    from app.services.image_prompt_builder import build_image_prompt

    get_settings.cache_clear()
    get_ai_manager.cache_clear()
    post = {"topic": topic, "title": topic, "hook": "", "body": topic}
    try:
        print(f"Content model ({get_settings().ollama_model}) writes the poster copy ...")
        copy = await content_service.poster_copy(post, {})
        print(f"  headline:    {copy['headline']}")
        print(f"  image brief: {copy['image_brief']}")
        prompt = build_image_prompt(copy["image_brief"], style=style, layout="bottom_band")
        print(f"  SDXL prompt: {prompt.positive}")
        OUT.mkdir(parents=True, exist_ok=True)
        print(f"Image model ({get_settings().comfyui_checkpoint}) paints it ...")
        result = await get_ai_manager().generate_image(
            prompt=prompt.positive,
            output_path=OUT / "topic",
            options=ImageOptions(
                width=1024, height=1024, negative_prompt=prompt.negative, style=prompt.style
            ),
        )
        print(f"  image:       {Path(result.file_path).resolve()} (seed {result.seed})")
        return 0
    except AIProviderError as exc:
        print(f"  FAILED: {exc.message}")
        return 1


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--text-only", action="store_true")
    parser.add_argument("--image-only", action="store_true")
    parser.add_argument("--topic", help="run the real poster pipeline for this topic and print each step")
    parser.add_argument("--style", default="corporate", help="image style for --topic (default: corporate)")
    args = parser.parse_args()
    if args.topic:
        return await check_topic(args.topic, args.style)
    s = settings()
    ok = True
    headline = "Forecast weekly, not quarterly"

    if not args.image_only:
        print(f"Content model ({s.ollama_model}) ...")
        try:
            data = await check_text(s)
            headline = str(data.get("headline") or headline)
            print("  OK")
        except AIProviderError as exc:
            ok = False
            print(f"  FAILED: {exc.message}")

    if not args.text_only:
        print(f"Image model ({s.comfyui_checkpoint}, workflow {s.comfyui_workflow}) ...")
        try:
            await check_image(s, headline)
            print("  OK")
        except AIProviderError as exc:
            ok = False
            print(f"  FAILED: {exc.message}")

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
