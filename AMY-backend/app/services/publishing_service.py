"""Publish an approved post to the workspace's LinkedIn account."""

from typing import Any

from app import events
from app.agents.linkedin_agent import LinkedInAgent
from app.repositories import get_store


async def publish_post(post_id: str, task_id: str | None = None) -> dict[str, Any]:
    store = get_store()
    post = await store.get_post(post_id)
    if post is None:
        raise ValueError("Post not found.")
    if post.get("linkedin_post_id"):
        return {
            "status": "ALREADY_PUBLISHED",
            "post_id": post_id,
            "linkedin_post_id": post["linkedin_post_id"],
            "linkedin_url": post.get("linkedin_url"),
        }
    result = await LinkedInAgent().run(
        task_id=task_id or f"publish-{post_id}", input_data={"post_id": post_id}
    )
    await events.publish({"type": "post.published", "post_id": post_id})
    return result
