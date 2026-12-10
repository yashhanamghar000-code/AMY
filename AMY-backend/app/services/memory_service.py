from typing import Any
from uuid import uuid4

from app.repositories import get_store


class MemoryService:
    """
    Workspace memory (past posts, notes) with simple keyword matching.

    Future: embeddings (pgvector) for semantic search.
    """

    async def save(
        self,
        content: str,
        memory_type: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return await get_store().add_memory(
            {
                "id": str(uuid4()),
                "content": content,
                "memory_type": memory_type,
                "metadata": metadata or {},
            }
        )

    async def search(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        query_words = {word.lower() for word in query.split() if len(word) > 2}
        scored: list[tuple[int, dict[str, Any]]] = []
        for memory in await get_store().list_memory():
            content = memory.get("content", "").lower()
            score = sum(1 for word in query_words if word in content)
            if score > 0:
                scored.append((score, memory))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [item[1] for item in scored[:limit]]

    async def delete(self, memory_id: str) -> bool:
        return await get_store().delete_memory(memory_id)

    async def list_all(self) -> list[dict[str, Any]]:
        return await get_store().list_memory()


memory_service = MemoryService()
