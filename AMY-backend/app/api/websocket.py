"""
/ws - live task events for one workspace.

The browser connects with ``?workspace=<id>``; the session cookie (or a
``token`` query parameter for non-browser clients) identifies the user,
and only members of that workspace are accepted.
"""

from collections import defaultdict
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status

from app.api.dependencies import session_token_from, user_from_token
from app.auth.service import get_membership
from app.core.security import is_allowed_websocket_origin

router = APIRouter(tags=["WebSocket"])


class ConnectionManager:
    def __init__(self) -> None:
        self.by_workspace: dict[str, set[WebSocket]] = defaultdict(set)

    async def connect(self, websocket: WebSocket, workspace_id: str) -> None:
        await websocket.accept()
        self.by_workspace[workspace_id].add(websocket)

    def disconnect(self, websocket: WebSocket, workspace_id: str) -> None:
        sockets = self.by_workspace.get(workspace_id)
        if sockets is not None:
            sockets.discard(websocket)
            if not sockets:
                self.by_workspace.pop(workspace_id, None)

    async def send_to_workspace(self, workspace_id: str, event: dict[str, Any]) -> None:
        dead = []
        for websocket in list(self.by_workspace.get(workspace_id, ())):
            try:
                await websocket.send_json(event)
            except Exception:
                dead.append(websocket)
        for websocket in dead:
            self.disconnect(websocket, workspace_id)

    @property
    def connection_count(self) -> int:
        return sum(len(sockets) for sockets in self.by_workspace.values())


manager = ConnectionManager()


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    if not is_allowed_websocket_origin(websocket):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    headers = dict(websocket.headers)
    token = websocket.query_params.get("token") or session_token_from(websocket.cookies, headers)
    user = await user_from_token(token)
    workspace_id = websocket.query_params.get("workspace") or ""
    if user is None or not workspace_id or await get_membership(workspace_id, user.id) is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await manager.connect(websocket, workspace_id)
    try:
        await websocket.send_json({"type": "connection.ready", "message": "AMY WebSocket connected."})
        while True:
            message = await websocket.receive_json()
            if message.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(websocket, workspace_id)
