from fastapi import APIRouter, Depends

from app.api.dependencies import WorkspaceContext, require
from app.core.exceptions import not_found
from app.repositories import get_store

router = APIRouter(prefix="/research", tags=["Research"])


@router.get("")
async def list_research(ctx: WorkspaceContext = Depends(require("read"))):
    return {"success": True, "data": await get_store().list_research()}


@router.get("/{research_id}")
async def get_research(research_id: str, ctx: WorkspaceContext = Depends(require("read"))):
    research = await get_store().get_research(research_id)
    if research is None:
        raise not_found("Research report")
    return {"success": True, "data": research}
