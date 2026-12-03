"""
Shared TTS: generate speech for given text, play it, and return base64 audio.

Used by communication (select choice), keyboard (speak word/letter) and the Setup voice test.
"""
from __future__ import annotations

import base64
from typing import Optional

from app.config import load_config
from app.services.speech_to_text import get_current_speech_to_text_service
from app.services.tts import AUDIO_FORMAT, SpeechOptions, get_tts_service
from app.utils.exceptions import TTSConfigurationError, TTSProviderError
from app.utils.logging import get_logger

logger = get_logger(__name__)


def options_from_config(
    model: Optional[str] = None,
    voice: Optional[str] = None,
    speed: Optional[float] = None,
    provider: Optional[str] = None,
) -> SpeechOptions:
    """Build synthesis options: explicit values first, then the saved configuration."""
    config = load_config()
    return SpeechOptions(
        model=(model if model is not None else config.tts_model).strip(),
        voice=(voice if voice is not None else config.tts_voice_name).strip(),
        speed=speed if speed is not None else config.tts_speaking_rate,
        provider=(provider if provider is not None else config.tts_provider).strip(),
    )


async def synthesize_and_play(text: str, options: SpeechOptions) -> Optional[str]:
    """Synthesize text, play it on the backend (pausing STT), and return base64 audio.

    Raises:
        TTSConfigurationError: TTS is not configured.
        TTSProviderError: OpenRouter failed.
    """
    tts_service = get_tts_service()
    audio_data = await tts_service.generate_speech(text, options)
    if not audio_data:
        return None
    logger.info(
        "TTS generated and playing",
        extra={"model": options.model, "voice": options.voice, "bytes": len(audio_data)},
    )
    tts_service.play_audio_async(
        audio_data,
        AUDIO_FORMAT,
        stt_service=get_current_speech_to_text_service(),
    )
    return base64.b64encode(audio_data).decode("utf-8")


async def speak_text(text: str) -> Optional[str]:
    """Speak text with the configured voice; never raises (returns None on failure).

    Args:
        text: Text to speak.

    Returns:
        Base64-encoded MP3 audio, or None if nothing could be generated.
    """
    if not text or not text.strip():
        return None
    try:
        return await synthesize_and_play(text.strip(), options_from_config())
    except (TTSConfigurationError, TTSProviderError) as exc:
        logger.warning("TTS unavailable: %s", exc.detail)
        return None
