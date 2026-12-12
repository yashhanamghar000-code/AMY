"""
Creative agent: turns a post into a finished LinkedIn poster.

Pipeline (``app.services.image_service``):
copy (content model) -> image prompt -> background (image model, GPU)
-> poster composition (real fonts, brand colours, logo) -> PNG/JPEG/SVG.

Input: ``post_id`` and optional ``aspect_ratio``, ``layout``, ``style``,
``headline``, ``subtitle``, ``cta``, ``image_brief``, ``negative_prompt``, ``seed``.
"""

import logging
import time
from typing import Any

from app import events
from app.agents.base_agent import BaseAgent
from app.agents.brand import load_profile
from app.agents.creative_agent.schemas import CreativeResult
from app.repositories import get_store
from app.services.image_service import PosterOptions, create_poster, edit_poster

logger = logging.getLogger(__name__)


def _int_or_none(value: Any) -> int | None:
    try:
        return int(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


class CreativeAgent(BaseAgent):

    name = "creative"

    display_name = "Image Agent"

    version = "4.0.0"

    capabilities = [
        "IMAGE_GENERATION",
        "POSTER_COMPOSITION",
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

        post = await get_store().get_post(post_id)

        if post is None:
            self.status = "FAILED"
            raise ValueError("Post not found.")

        async def progress(message: str, percent: int) -> None:
            await events.publish(
                {
                    "type": "agent.progress",
                    "task_id": task_id,
                    "agent": self.name,
                    "progress": percent,
                    "message": message,
                }
            )

        options = PosterOptions(
            ratio=str(input_data.get("aspect_ratio") or input_data.get("ratio") or ""),
            layout=str(input_data.get("layout") or ""),
            style=str(input_data.get("style") or ""),
            headline=input_data.get("headline"),
            subtitle=input_data.get("subtitle"),
            cta=input_data.get("cta"),
            image_brief=input_data.get("image_brief"),
            negative_prompt=str(input_data.get("negative_prompt") or "")[:300],
            seed=_int_or_none(input_data.get("seed")),
            template=input_data.get("template") or None,
            badge=input_data.get("badge"),
            source=input_data.get("source"),
            chart=input_data.get("chart") or None,
            chart_unit=input_data.get("chart_unit"),
            background=input_data.get("background") or None,
            background_asset_id=input_data.get("background_asset_id") or None,
            quality=input_data.get("quality") or None,
        )

        try:
            profile = await load_profile()
            if input_data.get("edit_asset_id"):
                # "Change the picture" (image-to-image) on an existing poster.
                poster = await get_store().get_asset(str(input_data["edit_asset_id"]))
                if poster is None or poster.get("asset_type") != "poster":
                    raise ValueError("Poster not found.")
                asset = await edit_poster(
                    poster, profile, str(input_data.get("instruction") or ""),
                    float(input_data.get("strength") or 0.55), progress,
                )
            else:
                asset = await create_poster(post, profile, options, progress)

            self.status = "COMPLETED"
            poster = asset.get("poster") or {}

            result = CreativeResult(
                post_id=post_id,
                concept=asset.get("concept") or "",
                image_prompt=asset.get("image_prompt") or "",
                aspect_ratio=poster.get("ratio", options.ratio),
                asset_id=asset["id"],
                asset_path=f"/api/v1/assets/{asset['id']}/file",
                layout=poster.get("layout", options.layout),
                headline=poster.get("headline", ""),
                subtitle=poster.get("subtitle", ""),
                cta=poster.get("cta", ""),
                formats={
                    ext: f"/api/v1/assets/{asset['id']}/file?format={ext}"
                    for ext in asset.get("formats", {})
                },
            )

            return {
                "agent": self.name,
                "task_id": task_id,
                "status": "COMPLETED",
                "duration_ms": int((time.perf_counter() - start) * 1000),
                "result": result.model_dump(),
            }

        except Exception:

            self.status = "FAILED"

            logger.exception("Creative agent failed.")

            raise
