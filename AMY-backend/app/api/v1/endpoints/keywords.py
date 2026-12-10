from fastapi import APIRouter, Depends

from app.api.dependencies import WorkspaceContext, require
from app.repositories import get_store

router = APIRouter(prefix="/keywords", tags=["Keywords"])


@router.get("")
async def list_keywords(ctx: WorkspaceContext = Depends(require("read"))):
    return {"success": True, "data": await get_store().list_keywords()}
