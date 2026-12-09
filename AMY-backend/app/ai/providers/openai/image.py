import base64
import logging
from pathlib import Path

import httpx

from app.ai.exceptions import (
    AIConfigurationError,
    AIProviderError,
    AIResponseError,
)
from app.ai.interfaces import ImageProvider, ImageResult
from app.core.config import Settings

logger = logging.getLogger(__name__)


class OpenAIImageProvider(ImageProvider):
    name = "openai"

    def __init__(self, settings: Settings) -> None:
        if not settings.openai_api_key:
            raise AIConfigurationError("The image service is not configured.")

        from openai import AsyncOpenAI

        self.settings = settings
        self.client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            timeout=settings.ai_timeout_seconds,
            max_retries=settings.ai_max_retries,
        )

    async def generate_image(self, prompt: str, output_path: Path) -> ImageResult:
        output_path = output_path.with_suffix(".png")
        output_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            response = await self.client.images.generate(
                model=self.settings.openai_image_model,
                prompt=prompt,
                size="1024x1024",
            )

            image_data = response.data[0]

            if getattr(image_data, "b64_json", None):
                output_path.write_bytes(base64.b64decode(image_data.b64_json))

            elif getattr(image_data, "url", None):
                async with httpx.AsyncClient(timeout=120) as client:
                    result = await client.get(image_data.url)
                    result.raise_for_status()
                    output_path.write_bytes(result.content)

            else:
                raise AIResponseError("The image service returned no image.")

        except AIResponseError:
            raise
        except Exception as exc:
            logger.error("Image generation failed (%s).", type(exc).__name__)
            raise AIProviderError("Image generation failed.") from exc

        return ImageResult(
            file_path=str(output_path),
            mime_type="image/png",
        )
