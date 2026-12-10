from fastapi import APIRouter, Depends

from app.api.dependencies import WorkspaceContext, require
from app.repositories import get_store

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("")
async def analytics(ctx: WorkspaceContext = Depends(require("read"))):
    store = get_store()
    return {
        "success": True,
        "data": {
            "posts": {
                status.lower(): await store.count("post", status)
                for status in ("DRAFT", "REVIEW", "APPROVED", "SCHEDULED", "PUBLISHED")
            },
            "tasks": await store.count("task"),
            "research_reports": await store.count("research"),
            "linkedin_metrics_available": False,
            "message": "LinkedIn engagement metrics are planned.",
            "records": await store.list_analytics(),
        },
    }
