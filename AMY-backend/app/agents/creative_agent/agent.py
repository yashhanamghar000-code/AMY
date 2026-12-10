import html
import logging
import tempfile
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.agents.base_agent import BaseAgent
from app.agents.brand import company_name, load_profile, render
from app.agents.creative_agent.prompts import SYSTEM_PROMPT
from app.agents.creative_agent.schemas import CreativeResult
from app.ai.manager import get_ai_manager
from app.core.config import get_settings
from app.core.tenancy import current_workspace_id
from app.repositories import get_store
from app.storage_backends import get_storage

logger = logging.getLogger(__name__)


CREATIVE_SCHEMA = {
    "type": "object",
    "properties": {
        "concept": {
            "type": "string",
        },
        "image_prompt": {
            "type": "string",
        },
        "aspect_ratio": {
            "type": "string",
        },
    },
    "required": [
        "concept",
        "image_prompt",
        "aspect_ratio",
    ],
    "additionalProperties": False,
}


class CreativeAgent(BaseAgent):

    name = "creative"

    display_name = "Creative Agent"

    version = "3.0.0"

    capabilities = [
        "IMAGE_GENERATION",
        "ASSET_WRITE",
    ]

    async def run(
        self,
        task_id: str,
        input_data: dict[str, Any],
    ) -> dict[str, Any]:

        self.status = "RUNNING"

        start = time.perf_counter()

        post_id = str(input_data.get("post_id", "")).strip()

        if not post_id:
            self.status = "FAILED"
            raise ValueError("post_id is required.")

        store = get_store()

        post = await store.get_post(post_id)

        if post is None:
            self.status = "FAILED"
            raise ValueError("Post not found.")

        try:

            settings = get_settings()
            profile = await load_profile()
            style = profile.get("visual_style") or "Modern, professional, clean composition"

            post_text = (
                f"Title: {post.get('title', '')}\n"
                f"Hook: {post.get('hook', '')}\n"
                f"Body: {post.get('body', '')}\n"
                f"CTA: {post.get('cta', '')}\n"
            )

            asset_id = str(uuid4())
            tmp_dir = Path(tempfile.mkdtemp(prefix="amy-img-"))

            if settings.mock_mode:

                concept = post.get("visual_concept") or f"A visual for: {post.get('title', '')}"
                image_prompt = f"{concept} Style: {style}. No unnecessary text."
                local_path = tmp_dir / f"{asset_id}.svg"
                local_path.write_text(
                    _mock_svg(company_name(profile), post.get("title", "")), encoding="utf-8"
                )
                mime_type = "image/svg+xml"
                provider = "mock"

            else:

                ai = get_ai_manager()

                prompt = f"""
Create a professional LinkedIn visual concept for {company_name(profile)}.

POST:
{post_text}

VISUAL STYLE:
{style}

Do not create a generic stock photo.

Return:

concept
image_prompt
aspect_ratio
"""

                response = await ai.generate_json(
                    instructions=render(SYSTEM_PROMPT, profile),
                    input_text=prompt,
                    schema_name="creative_concept",
                    schema=CREATIVE_SCHEMA,
                    use_web_search=False,
                )

                concept_data = response["data"]
                concept = concept_data["concept"]
                image_prompt = concept_data["image_prompt"]

                # Image backend is chosen by AI_IMAGE_PROVIDER.
                generated = await ai.generate_image(
                    prompt=image_prompt,
                    output_path=tmp_dir / f"{asset_id}.png",
                )
                local_path = Path(generated.file_path)
                mime_type = generated.mime_type
                provider = "ai"

            extension = local_path.suffix or ".png"
            key = f"workspaces/{current_workspace_id()}/images/{asset_id}{extension}"
            await get_storage().save(local_path, key, mime_type)

            asset = await store.add_asset(
                {
                    "id": asset_id,
                    "post_id": post_id,
                    "asset_type": "image",
                    "storage_key": key,
                    "mime_type": mime_type,
                    "provider": provider,
                    "concept": concept,
                    "created_at": time.time(),
                }
            )

            await store.update_post(post_id, image_asset_id=asset_id)

            duration_ms = int((time.perf_counter() - start) * 1000)

            self.status = "COMPLETED"

            result = CreativeResult(
                post_id=post_id,
                concept=concept,
                image_prompt=image_prompt,
                aspect_ratio="1:1",
                asset_id=asset["id"],
                asset_path=f"/api/v1/assets/{asset_id}/file",
            )

            return {
                "agent": self.name,
                "task_id": task_id,
                "status": "COMPLETED",
                "duration_ms": duration_ms,
                "result": result.model_dump(),
            }

        except Exception:

            self.status = "FAILED"

            logger.exception("Creative agent failed.")

            raise


def _mock_svg(company: str, title: str) -> str:
    """Placeholder image used in mock mode (text is HTML-escaped)."""

    company = html.escape(company[:40])
    lines = [html.escape(title[i : i + 34]) for i in range(0, min(len(title), 102), 34)] or [""]
    text = "".join(
        f'<text x="512" y="{430 + n * 56}" text-anchor="middle" fill="#ffffff" '
        f'font-family="Arial, sans-serif" font-size="40" font-weight="bold">{line}</text>'
        for n, line in enumerate(lines)
    )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024">'
        '<rect width="1024" height="1024" fill="#0b1020"/>'
        '<circle cx="512" cy="300" r="120" fill="none" stroke="#5eead4" stroke-width="5"/>'
        '<circle cx="512" cy="300" r="75" fill="none" stroke="#60a5fa" stroke-width="4"/>'
        f"{text}"
        f'<text x="512" y="900" text-anchor="middle" fill="#94a3b8" '
        f'font-family="Arial, sans-serif" font-size="28">{company}</text>'
        "</svg>"
    )
