"""
Data-access layer.

``get_store()`` returns the store of the workspace bound to the current
request or job (see app.core.tenancy). Business code never builds
queries itself and never sees another workspace's data.
"""

from app.core.tenancy import current_workspace_id
from app.repositories.workspace_store import WorkspaceStore


def get_store() -> WorkspaceStore:
    return WorkspaceStore(current_workspace_id())


__all__ = ["WorkspaceStore", "get_store"]
