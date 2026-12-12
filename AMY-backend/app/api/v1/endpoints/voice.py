"""Voice commands (H37): optional local speech-to-text; the browser API is the fallback."""

import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, UploadFile

from app.api.dependencies import WorkspaceContext, limit_commands, require
from app.core.exceptions import bad_request
from app.integrations.voice import stt
from app.services import audit_service

router = APIRouter(prefix="/voice", tags=["Voice"])

MAX_AUDIO_BYTES = 5 * 1024 * 1024  # ~ a minute of compressed speech
AUDIO_TYPES = {
    "audio/webm": ".webm",
    "audio/ogg": ".ogg",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
    "audio/mpeg": ".mp3",
    "audio/mp4": ".m4a",
}


@router.get("/status")
async def voice_status(ctx: WorkspaceContext = Depends(require("read"))):
    """Where speech is turned into text: on this server, or in the browser. No model details."""

    server = stt.available()
    return {
        "success": True,
        "data": {"enabled": True, "method": "server" if server else "browser", "max_seconds": 30},
    }


@router.post("/transcribe", dependencies=[Depends(limit_commands)])
async def transcribe(file: UploadFile = File(...), ctx: WorkspaceContext = Depends(require("run_agents"))):
    if not stt.available():
        raise bad_request(
            "Speech recognition is not set up on the server; your browser's is used instead.",
            "VOICE_UNAVAILABLE",
        )
    content_type = (file.content_type or "").split(";")[0].strip().lower()
    suffix = AUDIO_TYPES.get(content_type)
    if suffix is None:
        raise bad_request("Unsupported audio format.", "BAD_AUDIO")
    data = await file.read(MAX_AUDIO_BYTES + 1)
    if not data:
        raise bad_request("No audio was recorded.", "BAD_AUDIO")
    if len(data) > MAX_AUDIO_BYTES:
        raise bad_request(
            "The recording is too long. Keep voice commands under 30 seconds.", "AUDIO_TOO_LARGE"
        )
    with tempfile.TemporaryDirectory(prefix="amy-voice-") as folder:
        path = Path(folder) / f"speech{suffix}"
        path.write_bytes(data)
        try:
            text = await stt.transcribe(path)
        except stt.SpeechUnavailable:
            raise bad_request("Speech recognition is not set up on the server.", "VOICE_UNAVAILABLE")
        except Exception as exc:
            stt.logger.warning("Speech-to-text failed (%s).", type(exc).__name__)
            raise bad_request(
                "The recording could not be understood. Try again or type the command.", "VOICE_FAILED"
            ) from exc
    await audit_service.record("voice.transcribed", details={"chars": len(text)})
    return {"success": True, "data": {"text": text[:500]}}
