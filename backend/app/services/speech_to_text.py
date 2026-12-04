"""
Speech-to-text lifecycle and event broadcasting.

Manages start/stop of the STT service and broadcasts its events (speech_started, interim and
final transcriptions, audio level, capture paused/resumed, error) to WebSocket clients via a
SpeechEventBroadcaster.
"""
from __future__ import annotations

import asyncio
from typing import Any, Optional, Protocol

from app.schemas import MessageResponse, SpeechToTextStatusResponse
from app.types import SpeechEventType
from app.utils.exceptions import SpeechToTextOperationError, SpeechToTextUnavailableError
from app.utils.logging import get_logger

logger = get_logger()

from app.services.stt import SpeechEventCallback, SpeechToTextService

_speech_to_text_service: Optional[SpeechToTextService] = None

# Frequent events, logged at debug level only.
_STREAM_EVENTS = (SpeechEventType.AUDIO_LEVEL, SpeechEventType.TRANSCRIPTION_PARTIAL)


class SpeechEventBroadcaster(Protocol):
    @property
    def connections_count(self) -> int:
        """Return active connection count."""

    async def broadcast(
        self, event_type: SpeechEventType | str, data: dict
    ) -> None:
        """Broadcast speech events."""


def create_speech_event_callback(
    broadcaster: SpeechEventBroadcaster,
    loop: asyncio.AbstractEventLoop,
) -> SpeechEventCallback:
    """Return the callback the audio threads call for each speech event.

    Args:
        broadcaster: Delivers events to the WebSocket clients.
        loop: The server's event loop, which owns the WebSocket connections. Events are
            scheduled on it from any thread and never wait for delivery.
    """

    def on_event(event_type: SpeechEventType, data: dict[str, Any]) -> None:
        if event_type == SpeechEventType.ERROR:
            logger.warning("Speech-to-text error: %s", data.get("error"))
        elif event_type not in _STREAM_EVENTS:
            logger.info("Speech event", extra={"event_type": str(event_type)})
        if loop.is_closed():
            logger.debug("Speech event dropped, event loop closed: %s", event_type)
            return
        try:
            asyncio.run_coroutine_threadsafe(broadcaster.broadcast(event_type, data), loop)
        except RuntimeError:
            logger.exception("Could not schedule speech event %s", event_type)

    return on_event


def get_current_speech_to_text_service() -> Optional[SpeechToTextService]:
    """Return the active speech-to-text service if available."""
    return _speech_to_text_service


class SpeechToTextManager:
    """Service for speech-to-text lifecycle management."""

    def __init__(
        self,
        broadcaster: SpeechEventBroadcaster,
        loop: asyncio.AbstractEventLoop,
    ) -> None:
        self._broadcaster = broadcaster
        self._loop = loop

    def start(self) -> MessageResponse:
        global _speech_to_text_service
        if SpeechToTextService is None:
            raise SpeechToTextUnavailableError(
                "Speech-to-text service is not available. Please install required "
                "dependencies: python-dotenv, deepgram-sdk, pyaudio"
            )
        if _speech_to_text_service and _speech_to_text_service.is_active:
            return MessageResponse(success=True, message="Speech-to-text is already active")
        try:
            logger.info("Creating SpeechToTextService")
            _speech_to_text_service = SpeechToTextService(
                on_event=create_speech_event_callback(self._broadcaster, self._loop),
            )
            logger.info("Starting speech-to-text service")
            _speech_to_text_service.start(language="fr", model="nova-2")
            logger.info(
                "Speech-to-text started",
                extra={"is_active": _speech_to_text_service.is_active},
            )
            return MessageResponse(success=True, message="Speech-to-text started")
        except Exception as exc:
            logger.exception("Failed to start speech-to-text")
            raise SpeechToTextOperationError(
                f"Failed to start speech-to-text: {exc}"
            ) from exc

    def stop(self) -> MessageResponse:
        global _speech_to_text_service
        if not _speech_to_text_service or not _speech_to_text_service.is_active:
            return MessageResponse(success=True, message="Speech-to-text is not active")
        try:
            _speech_to_text_service.stop()
            return MessageResponse(success=True, message="Speech-to-text stopped")
        except Exception as exc:
            logger.exception("Failed to stop speech-to-text")
            raise SpeechToTextOperationError(
                f"Failed to stop speech-to-text: {exc}"
            ) from exc

    def status(self) -> SpeechToTextStatusResponse:
        global _speech_to_text_service
        is_active = _speech_to_text_service is not None and _speech_to_text_service.is_active
        return SpeechToTextStatusResponse(
            is_active=is_active,
            websocket_connections=self._broadcaster.connections_count,
        )
