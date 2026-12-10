import logging
import time
from typing import Any

from app.agents.base_agent import BaseAgent
from app.integrations.linkedin.factory import (
    get_linkedin_provider,
)
from app.repositories import get_store

logger = logging.getLogger(__name__)


class LinkedInAgent(BaseAgent):

    name = "linkedin"

    display_name = "LinkedIn Agent"

    version = "4.0.0"

    capabilities = [
        "LINKEDIN_READ",
        "LINKEDIN_PUBLISH",
    ]

    async def run(
        self,
        task_id: str,
        input_data: dict[str, Any],
    ) -> dict[str, Any]:

        self.status = "RUNNING"

        post_id = str(input_data.get("post_id", "")).strip()

        if not post_id:
            self.status = "FAILED"
            raise ValueError("post_id is required.")

        store = get_store()

        post = await store.get_post(post_id)

        if post is None:
            self.status = "FAILED"
            raise ValueError("Post not found.")

        # Duplicate protection
        if post.get("linkedin_post_id"):
            self.status = "COMPLETED"
            return {
                "agent": self.name,
                "task_id": task_id,
                "status": "ALREADY_PUBLISHED",
                "post_id": post_id,
                "linkedin_post_id": post["linkedin_post_id"],
            }

        # Approval protection
        if post.get("status") != "APPROVED":
            self.status = "FAILED"
            raise ValueError("Only APPROVED posts can be published.")

        # Claim the post so two publish requests cannot both post it.
        claimed = await store.update_post_if(post_id, {"APPROVED"}, status="PUBLISHING")
        if claimed is None:
            self.status = "FAILED"
            raise ValueError("This post is already being published.")

        start = time.perf_counter()

        try:
            provider, author = await get_linkedin_provider()

            linkedin_status = await provider.get_status()

            if not linkedin_status.connected:
                raise RuntimeError("LinkedIn account is not connected.")

            commentary = (
                f"{post.get('hook', '')}\n\n"
                f"{post.get('body', '')}\n\n"
                f"{post.get('cta', '')}\n\n"
                f"{' '.join(post.get('hashtags', []))}"
            ).strip()

            result = await provider.publish_text(author=author, commentary=commentary)

            await store.update_post(
                post_id,
                status="PUBLISHED",
                linkedin_post_id=result.post_id,
                linkedin_url=result.url,
                published_at=time.time(),
                publish_error=None,
                scheduled_id=None,
            )

            duration_ms = int((time.perf_counter() - start) * 1000)

            await store.add_publish_attempt(
                {
                    "task_id": task_id,
                    "post_id": post_id,
                    "linkedin_post_id": result.post_id,
                    "status": "SUCCESS",
                    "provider": result.provider,
                    "created_at": time.time(),
                }
            )

            self.status = "COMPLETED"

            return {
                "agent": self.name,
                "task_id": task_id,
                "status": "PUBLISHED",
                "post_id": post_id,
                "linkedin_post_id": result.post_id,
                "linkedin_url": result.url,
                "duration_ms": duration_ms,
            }

        except Exception as exc:

            self.status = "FAILED"

            # Back to APPROVED so the user can retry.
            await store.update_post(post_id, status="APPROVED", publish_error=str(exc))

            await store.add_publish_attempt(
                {
                    "task_id": task_id,
                    "post_id": post_id,
                    "status": "FAILED",
                    "error": str(exc),
                    "created_at": time.time(),
                }
            )

            logger.warning("LinkedIn publication failed: %s", exc)

            raise
