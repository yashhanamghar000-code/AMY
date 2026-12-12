"""
Provider-neutral AI errors.

Messages are deliberately generic: they are returned to API clients and
must not reveal which vendor powers AMY, nor echo prompts or credentials.
"""

from app.core.exceptions import ProviderError


class AIProviderError(ProviderError):
    def __init__(
        self,
        message: str = "The AI service request failed.",
        *,
        code: str = "AI_PROVIDER_ERROR",
        status_code: int = 502,
    ) -> None:
        super().__init__(
            code=code,
            message=message,
            status_code=status_code,
        )


class AIConfigurationError(AIProviderError):
    def __init__(
        self,
        message: str = "The AI service is not configured.",
    ) -> None:
        super().__init__(
            message,
            code="AI_NOT_CONFIGURED",
            status_code=503,
        )


class AITimeoutError(AIProviderError):
    def __init__(
        self,
        message: str = "The AI service timed out.",
    ) -> None:
        super().__init__(
            message,
            code="AI_TIMEOUT",
            status_code=504,
        )


class AIRateLimitError(AIProviderError):
    def __init__(
        self,
        message: str = "The AI service is busy. Try again later.",
    ) -> None:
        super().__init__(
            message,
            code="AI_RATE_LIMITED",
            status_code=429,
        )


class AIResponseError(AIProviderError):
    """The provider answered, but the answer is unusable (bad JSON, refusal...)."""

    def __init__(
        self,
        message: str = "The AI service returned an unusable response.",
    ) -> None:
        super().__init__(
            message,
            code="AI_BAD_RESPONSE",
            status_code=502,
        )


class AIBadImageError(AIResponseError):
    """The image model finished, but the picture is noise, black or blank."""

    def __init__(
        self,
        message: str = (
            "The image model returned a broken image (noise or a blank frame) twice. "
            "This usually means the GPU driver or PyTorch on the image machine needs "
            "attention - see the local AI setup guide."
        ),
    ) -> None:
        super().__init__(message)
        self.code = "AI_BAD_IMAGE"


# Errors worth retrying at the manager level.
TRANSIENT_ERRORS = (
    AITimeoutError,
    AIRateLimitError,
)


class AIModelUnavailableError(AIProviderError):
    """A local model service is not running, or the model is not installed."""

    def __init__(
        self,
        message: str = "The AI model is not available right now.",
    ) -> None:
        super().__init__(
            message,
            code="AI_MODEL_UNAVAILABLE",
            status_code=503,
        )


class AIOutOfMemoryError(AIProviderError):
    """The GPU ran out of memory while running a model."""

    def __init__(
        self,
        message: str = "The graphics card ran out of memory. Try a smaller image size.",
    ) -> None:
        super().__init__(
            message,
            code="AI_GPU_MEMORY",
            status_code=503,
        )
