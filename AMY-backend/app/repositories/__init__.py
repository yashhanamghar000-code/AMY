"""
Data-access layer.

Today the only implementation is the process-memory ``InMemoryStore``.
Routers, services and agents should obtain it through ``get_store()`` so
it can later be swapped for a PostgreSQL-backed repository
(see AMY-A&D/architecture/LLD) without touching business code.
"""

from app.repositories.in_memory_store import InMemoryStore, store


def get_store() -> InMemoryStore:
    return store


__all__ = ["InMemoryStore", "get_store", "store"]
