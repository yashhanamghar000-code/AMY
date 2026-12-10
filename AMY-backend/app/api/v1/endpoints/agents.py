from fastapi import APIRouter, Depends

from app.agents.agent_registry import AGENT_DEFINITIONS
from app.api.dependencies import WorkspaceContext, require

router = APIRouter(prefix="/agents", tags=["Agents"])


@router.get("")
async def list_agents(ctx: WorkspaceContext = Depends(require("read"))):
    return {"success": True, "data": AGENT_DEFINITIONS}
