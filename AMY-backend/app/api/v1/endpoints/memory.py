from fastapi import APIRouter, Depends

from app.api.dependencies import WorkspaceContext, require
from app.repositories import get_store
from app.services.memory_service import memory_service

router = APIRouter(prefix="/memory", tags=["Memory"])


@router.get("")
async def list_memory(ctx: WorkspaceContext = Depends(require("read"))):
    return {"success": True, "data": await memory_service.list_all()}


@router.get("/search")
async def search_memory(q: str, ctx: WorkspaceContext = Depends(require("read"))):
    return {"success": True, "data": await memory_service.search(q[:500])}


@router.get("/company")
async def company_profile(ctx: WorkspaceContext = Depends(require("read"))):
    return {"success": True, "data": await get_store().get_company_profile()}
