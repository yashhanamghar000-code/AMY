from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Source:
    url: str
    title: str = ""
    domain: str = ""
    snippet: str = ""
    content: str = ""
    published_at: str | None = None
    source_type: str = "web"  # web | company_site | competitor_site | mock
    fetched: bool = False

    def public(self) -> dict[str, Any]:
        data = asdict(self)
        data.pop("content", None)
        return data


@dataclass
class ResearchBundle:
    topic: str
    queries: list[str] = field(default_factory=list)
    sources: list[Source] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def urls(self) -> set[str]:
        return {source.url for source in self.sources}

    def as_context(self, max_chars: int = 14000) -> str:
        """Numbered source list for the model prompt (cite as [1], [2], ...)."""

        blocks: list[str] = []
        used = 0
        for number, source in enumerate(self.sources, start=1):
            body = source.content or source.snippet
            block = (
                f"[{number}] {source.title or source.domain}\n"
                f"URL: {source.url}\n"
                f"Published: {source.published_at or 'unknown'}\n"
                f"{body}".strip()
            )
            if used + len(block) > max_chars:
                block = block[: max(0, max_chars - used)]
            if not block:
                break
            blocks.append(block)
            used += len(block)
        if not blocks:
            return "No web sources could be retrieved. Say so; do not invent facts or sources."
        return "\n\n".join(blocks)
