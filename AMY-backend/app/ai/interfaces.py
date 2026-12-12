"""
Contracts every AI provider implements.

Business code (agents, services) depends only on these types and on
``app.ai.manager.AIManager`` - never on a vendor SDK.
"""

from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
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
    width: int | None = None
    height: int | None = None
    seed: int | None = None


ImageProgress = Callable[[int, int], Awaitable[None]]


@dataclass(frozen=True)
class ImageOptions:
    """Generation parameters. Providers ignore what they cannot use."""

    width: int = 1024
    height: int = 1024
    negative_prompt: str = ""
    seed: int | None = None
    steps: int | None = None
    cfg: float | None = None
    style: str | None = None
    #: "fast" (default workflow) | "high" (COMFYUI_QUALITY_WORKFLOW, slower)
    quality: str | None = None
    #: image-to-image: start from this picture ("change X"), keep ``1 - denoise`` of it
    source_image: Path | None = None
    denoise: float | None = None
    #: optional ``await progress(step, total)`` while the image is painted
    progress: "ImageProgress | None" = field(default=None, compare=False, repr=False)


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
        options: ImageOptions | None = None,
    ) -> ImageResult:
        raise NotImplementedError
