from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from app.schemas.tts import TTSModelRead, TTSPreviewRequest, TTSPreviewResponse
from app.services.speak import options_from_config, synthesize_and_play
from app.services.tts import get_tts_service
from app.utils.exceptions import TTSConfigurationError, TTSProviderError

router = APIRouter(tags=["tts"])


@router.get("/tts/models", response_model=list[TTSModelRead])
async def list_tts_models() -> list[TTSModelRead]:
    """List OpenRouter text-to-speech models with their voices."""
    try:
        models = await get_tts_service().list_models()
    except TTSProviderError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=exc.detail) from exc
    return [TTSModelRead(id=m.id, name=m.name, voices=m.voices) for m in models]


@router.post("/tts/preview", response_model=TTSPreviewResponse)
async def preview_tts(request: TTSPreviewRequest) -> TTSPreviewResponse:
    """Speak a sample sentence with the given (possibly unsaved) TTS settings."""
    options = options_from_config(
        model=request.model,
        voice=request.voice,
        speed=request.speed,
        provider=request.provider,
    )
    try:
        audio = await synthesize_and_play(request.text, options)
    except TTSConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=exc.detail) from exc
    except TTSProviderError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=exc.detail) from exc
    return TTSPreviewResponse(audio_base64=audio)
