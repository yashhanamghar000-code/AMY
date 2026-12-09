"""
Request-level security helpers.

AMY is a single-user local tool with no login yet. Until authentication is
added (see AMY-A&D/security) two cheap defences block the cross-site attacks
found in the audit:

1. State-changing HTTP requests must carry the ``X-AMY-Client`` header.
   Browsers cannot add custom headers to cross-site form/simple requests
   without a CORS preflight, and the preflight only succeeds for the
   allowed origins.
2. WebSocket connections are accepted only from allowed origins.
"""

from fastapi import Request, WebSocket
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings

CLIENT_HEADER = "X-AMY-Client"

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


class ClientHeaderMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        settings = get_settings()

        if (
            settings.require_client_header
            and request.method not in SAFE_METHODS
            and request.url.path.startswith("/api")
            and not request.headers.get(CLIENT_HEADER)
        ):
            return JSONResponse(
                status_code=403,
                content={
                    "success": False,
                    "error": {
                        "code": "CLIENT_HEADER_REQUIRED",
                        "message": f"Missing {CLIENT_HEADER} header.",
                        "details": {},
                    },
                },
            )

        return await call_next(request)


def is_allowed_websocket_origin(websocket: WebSocket) -> bool:
    origin = websocket.headers.get("origin")

    # Non-browser clients (CLI tools, tests) send no Origin header.
    if origin is None:
        return True

    return origin in get_settings().cors_origin_list
