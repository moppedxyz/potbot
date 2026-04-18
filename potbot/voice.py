import logging
import os
from functools import lru_cache
from pathlib import Path

from elevenlabs.client import ElevenLabs

log = logging.getLogger("potbot.voice")


@lru_cache(maxsize=1)
def _client() -> ElevenLabs | None:
    api_key = os.getenv("ELEVEN_LABS_API_KEY")
    if not api_key:
        log.warning("ELEVEN_LABS_API_KEY not set; voice transcription disabled")
        return None
    return ElevenLabs(api_key=api_key)


def transcribe(path: Path) -> str:
    client = _client()
    if client is None:
        return ""

    model_id = os.getenv("POTBOT_STT_MODEL", "scribe_v2")
    log.info("transcribing %s (%d bytes) with %s", path.name, path.stat().st_size, model_id)

    try:
        with path.open("rb") as f:
            response = client.speech_to_text.convert(model_id=model_id, file=f)
    except Exception:
        log.exception("ElevenLabs STT failed for %s", path.name)
        return ""

    return (response.text or "").strip()
