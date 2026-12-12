"""Local speech-to-text for voice commands (H37).

Uses faster-whisper when the package is installed (``pip install faster-whisper``);
the model is downloaded once by faster-whisper itself. Without it the frontend
falls back to the browser's speech recognition. Audio and text are never logged.
"""

from __future__ import annotations

import asyncio
import importlib.util
import logging
from pathlib import Path
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_model: Any = None
_model_key: tuple | None = None
_lock = asyncio.Lock()


class SpeechUnavailable(Exception):
    pass


def installed() -> bool:
    return importlib.util.find_spec("faster_whisper") is not None


def available() -> bool:
    return get_settings().voice_stt != "off" and installed()


def _load():
    global _model, _model_key
    settings = get_settings()
    key = (settings.voice_stt_model, settings.voice_stt_device, settings.voice_stt_compute_type)
    if _model is None or _model_key != key:
        from faster_whisper import WhisperModel  # optional dependency

        _model = WhisperModel(
            settings.voice_stt_model,
            device=settings.voice_stt_device,
            compute_type=settings.voice_stt_compute_type,
        )
        _model_key = key
    return _model


def _run(path: str) -> str:
    settings = get_settings()
    segments, _info = _load().transcribe(
        path, language=settings.voice_language or None, beam_size=1, vad_filter=True
    )
    return " ".join(segment.text.strip() for segment in segments).strip()


async def transcribe(path: Path) -> str:
    """Text spoken in the audio file. Raises SpeechUnavailable when STT is not set up."""

    if not available():
        raise SpeechUnavailable()
    async with _lock:  # one transcription at a time per process
        if get_settings().voice_stt_device == "cuda":
            from app.ai.gpu_manager import get_gpu_manager

            async with get_gpu_manager().use("text"):
                return await asyncio.to_thread(_run, str(path))
        return await asyncio.to_thread(_run, str(path))
