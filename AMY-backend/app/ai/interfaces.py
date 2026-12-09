"""
Contracts every AI provider implements.

Business code (agents, services) depends only on these types and on
``app.ai.manager.AIManager`` - never on a vendor SDK.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class AIRequest:
    instructions: str
    input_text: str
    use_web_search: bool = False
    model: str | None = None
    max_output_tokens: int | None = None


@dataclass(frozen=True)
class AIJSONRequest(AIRequest):
    schema_name: str = "result"
    schema: dict[str, Any] = field(default_factory=dict)


@dataclass
class AIResponse:
    """Normalized response returned by every provider."""

    text: str = ""
    data: dict[str, Any] | None = None
    response_id: str | None = None
    model: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None

    # Backwards compatibility with the old ``response["data"]`` access style.
    def __getitem__(self, key: str) -> Any:
        return getattr(self, key)


@dataclass
class ImageResult:
    file_path: str
    mime_type: str


class AIProvider(ABC):
    """Text / structured-output provider."""

    #: internal identifier, never shown to end users
    name: str = "abstract"

    supports_web_search: bool = False

    @abstractmethod
    async def generate_text(self, request: AIRequest) -> AIResponse:
        raise NotImplementedError

    @abstractmethod
    async def generate_json(self, request: AIJSONRequest) -> AIResponse:
        raise NotImplementedError


class ImageProvider(ABC):
    name: str = "abstract"

    @abstractmethod
    async def generate_image(
        self,
        prompt: str,
        output_path: Path,
    ) -> ImageResult:
        raise NotImplementedError
