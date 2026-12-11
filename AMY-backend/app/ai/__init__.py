"""Provider-independent AI layer. Business code imports from here only."""

from app.ai.interfaces import AIResponse, ImageOptions, ImageResult
from app.ai.manager import AIManager, get_ai_manager

__all__ = [
    "AIManager",
    "AIResponse",
    "ImageOptions",
    "ImageResult",
    "get_ai_manager",
]
