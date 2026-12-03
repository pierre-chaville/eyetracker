from __future__ import annotations

from pydantic import BaseModel, Field


class TTSModelRead(BaseModel):
    """An OpenRouter speech model and the voices it accepts."""

    id: str
    name: str
    voices: list[str]


class TTSPreviewRequest(BaseModel):
    """Speak a sample with the given settings (unsaved values from the Setup page)."""

    text: str = Field(..., min_length=1, max_length=500)
    model: str | None = None
    voice: str | None = None
    speed: float | None = Field(None, ge=0.25, le=4.0)
    provider: str | None = None


class TTSPreviewResponse(BaseModel):
    audio_base64: str | None
