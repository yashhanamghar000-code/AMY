"""
Request / job tenant context.

The active workspace (and user) are kept in context variables. The API
sets them after authenticating the request; background jobs set them
from the job payload. ``asyncio.create_task`` copies the context, so
work started from a request stays bound to the same workspace.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from app.core.exceptions import AMYException

_workspace_id: ContextVar[str | None] = ContextVar("amy_workspace_id", default=None)
_user_id: ContextVar[str | None] = ContextVar("amy_user_id", default=None)
# Optional brand inside the workspace (agencies: several brands per company).
_brand_id: ContextVar[str | None] = ContextVar("amy_brand_id", default=None)


class NoWorkspaceError(AMYException):
    def __init__(self) -> None:
        super().__init__(
            message="No workspace selected.",
            code="WORKSPACE_REQUIRED",
            status_code=400,
        )


def set_tenant(workspace_id: str | None, user_id: str | None = None) -> None:
    _workspace_id.set(workspace_id)
    _user_id.set(user_id)


def current_workspace_id() -> str:
    workspace_id = _workspace_id.get()
    if not workspace_id:
        raise NoWorkspaceError()
    return workspace_id


def current_workspace_id_or_none() -> str | None:
    return _workspace_id.get()


def current_user_id() -> str | None:
    return _user_id.get()


def current_brand_id() -> str | None:
    return _brand_id.get()


def set_brand(brand_id: str | None) -> None:
    _brand_id.set(brand_id or None)


@contextmanager
def tenant(workspace_id: str, user_id: str | None = None, brand_id: str | None = None) -> Iterator[None]:
    ws_token = _workspace_id.set(workspace_id)
    user_token = _user_id.set(user_id)
    brand_token = _brand_id.set(brand_id or None)
    try:
        yield
    finally:
        _workspace_id.reset(ws_token)
        _user_id.reset(user_token)
        _brand_id.reset(brand_token)
