"""
Speech-to-text service using Deepgram.
Handles microphone audio capture and transcription with WebSocket event callbacks.
"""
from __future__ import annotations

import math
import threading
import time
from array import array
from typing import Any, Callable, Optional

from app.types import SpeechEventType
from app.utils.logging import get_logger

logger = get_logger(__name__)

SpeechEventCallback = Callable[[SpeechEventType, dict[str, Any]], None]

# Microphone chunks of 100 ms: low latency for Deepgram and a 10 Hz level meter.
CHUNKS_PER_SECOND = 10
# Silence Deepgram waits for before it finalizes an utterance (the frontend shows a countdown
# of the same length: keep `SILENCE_ENDPOINT_MS` in the frontend in step).
ENDPOINTING_MS = 2000
# Level meter range: -60 dBFS (quiet room) maps to 0, 0 dBFS (full scale) to 1.
LEVEL_FLOOR_DB = -60.0


def audio_level(chunk: bytes) -> float:
    """Loudness of a 16-bit little-endian mono PCM chunk, from 0.0 (silence) to 1.0.

    The RMS is converted to dBFS and mapped linearly from `LEVEL_FLOOR_DB` to 0 dBFS, which
    follows how loud speech sounds better than a raw amplitude would.
    """
    samples = array("h")
    samples.frombytes(chunk[: len(chunk) - len(chunk) % 2])
    if not samples:
        return 0.0
    rms = math.sqrt(sum(s * s for s in samples) / len(samples))
    if rms < 1:
        return 0.0
    db = 20 * math.log10(rms / 32768)
    return round(min(1.0, max(0.0, (db - LEVEL_FLOOR_DB) / -LEVEL_FLOOR_DB)), 3)


def result_event(result: Any) -> Optional[tuple[SpeechEventType, dict[str, Any]]]:
    """Map a Deepgram result to an event: interim words while speaking, then the final text."""
    alternatives = result.channel.alternatives
    text = alternatives[0].transcript if alternatives else ""
    if not text:
        return None
    if result.is_final:
        return SpeechEventType.TRANSCRIPTION, {"text": text}
    return SpeechEventType.TRANSCRIPTION_PARTIAL, {"text": text}

try:
    from deepgram import DeepgramClient
    from deepgram.listen import v1 as listen_v1
    import pyaudio

    DEPENDENCIES_AVAILABLE = True
except ImportError as e:
    logger.warning("Error importing STT dependencies: %s", e, exc_info=True)
    DEPENDENCIES_AVAILABLE = False
    IMPORT_ERROR = str(e)


class SpeechToTextService:
    """Service for handling speech-to-text transcription using Deepgram."""

    def __init__(self, on_event: SpeechEventCallback) -> None:
        """
        Initialize the speech-to-text service.

        Args:
            on_event: Called from the audio threads with each event and its data:
                speech_started, transcription_partial / transcription ({"text"}),
                audio_level ({"level"}), capture_paused / capture_resumed, error ({"error"}).
        """
        if not DEPENDENCIES_AVAILABLE:
            raise ImportError(f"Required dependencies not available: {IMPORT_ERROR}")

        from app.settings import get_settings

        settings = get_settings()
        self.api_key = settings.deepgram_api_key
        if not self.api_key:
            raise ValueError(
                "DEEPGRAM_API_KEY not found. Set it in .env or environment."
            )

        self._emit = on_event

        self.deepgram = None
        self.dg_connection = None
        self.audio = None
        self.stream = None
        self.receive_thread = None
        self.stream_thread = None
        self.running = False
        self.is_active = False

        self.tts_playing = False
        self._tts_lock = threading.Lock()

        self.CHUNK = 16000 // CHUNKS_PER_SECOND
        self.FORMAT = pyaudio.paInt16
        self.CHANNELS = 1
        self.RATE = 16000

    def start(self, language: str = "fr", model: str = "nova-2"):
        """
        Start speech-to-text transcription.

        Args:
            language: Language code (default: "fr" for French)
            model: Deepgram model to use (default: "nova-2")
        """
        if self.is_active:
            return

        try:
            self.deepgram = DeepgramClient(api_key=self.api_key)
            self.audio = pyaudio.PyAudio()

            input_devices = []
            for i in range(self.audio.get_device_count()):
                device_info = self.audio.get_device_info_by_index(i)
                if device_info["maxInputChannels"] > 0:
                    input_devices.append((i, device_info))

            if not input_devices:
                raise Exception("No input devices found")

            self.stream = None
            for device_index, device_info in input_devices:
                try:
                    for sample_rate in [
                        int(device_info["defaultSampleRate"]),
                        16000,
                        44100,
                        48000,
                    ]:
                        try:
                            chunk = sample_rate // CHUNKS_PER_SECOND
                            self.stream = self.audio.open(
                                format=self.FORMAT,
                                channels=self.CHANNELS,
                                rate=sample_rate,
                                input=True,
                                input_device_index=device_index,
                                frames_per_buffer=chunk,
                            )
                            self.RATE = sample_rate
                            self.CHUNK = chunk
                            break
                        except Exception as e:
                            logger.debug(
                                "Audio device open failed for rate %s: %s",
                                sample_rate,
                                e,
                            )
                            if sample_rate == 48000:
                                raise
                            continue

                    if self.stream:
                        break
                except Exception as e:
                    logger.debug("Audio device open failed for device: %s", e)
                    continue

            if self.stream is None:
                raise Exception("Could not open any audio input device")

            from app.utils.retry import sync_with_retry_and_timing

            def _connect_deepgram() -> None:
                self.dg_connection = self.deepgram.listen.v1.connect(
                    model=model,
                    language=language,
                    punctuate="true",
                    encoding="linear16",
                    channels="1",
                    sample_rate=str(self.RATE),
                    interim_results="true",
                    endpointing=str(ENDPOINTING_MS),
                    vad_events="true",
                )
                self.dg_connection_context = self.dg_connection.__enter__()
                self.dg_connection_context.on(
                    listen_v1.ListenV1Results, self._on_message
                )
                self.dg_connection_context.on(
                    listen_v1.ListenV1Metadata, self._on_metadata
                )
                self.dg_connection_context.on(
                    listen_v1.ListenV1SpeechStarted, self._on_speech_started
                )
                self.dg_connection_context.on(
                    listen_v1.ListenV1UtteranceEnd, self._on_utterance_end
                )

            sync_with_retry_and_timing(
                logger,
                "Deepgram STT connect",
                (ConnectionError, TimeoutError, OSError),
                _connect_deepgram,
            )

            self.running = True
            self.is_active = True

            self.receive_thread = threading.Thread(target=self._receive_messages, daemon=True)
            self.receive_thread.start()

            time.sleep(0.1)

            self.stream_thread = threading.Thread(target=self._stream_audio, daemon=True)
            self.stream_thread.start()

        except Exception as e:
            self.is_active = False
            self._error(str(e))
            raise

    def stop(self):
        """Stop speech-to-text transcription."""
        if not self.is_active:
            return

        self.running = False
        self.is_active = False

        if self.stream:
            try:
                self.stream.stop_stream()
                self.stream.close()
            except Exception as e:
                logger.debug("Error closing STT stream: %s", e)

        if hasattr(self, "dg_connection_context") and self.dg_connection_context:
            try:
                self.dg_connection_context.finish()
            except Exception as e:
                logger.debug("Error finishing Deepgram context: %s", e)

        if hasattr(self, "dg_connection") and self.dg_connection:
            try:
                self.dg_connection.__exit__(None, None, None)
            except Exception as e:
                logger.debug("Error closing Deepgram connection: %s", e)

        if self.audio:
            try:
                self.audio.terminate()
            except Exception as e:
                logger.debug("Error terminating PyAudio: %s", e)

        if self.receive_thread and self.receive_thread.is_alive():
            self.receive_thread.join(timeout=1.0)
        if self.stream_thread and self.stream_thread.is_alive():
            self.stream_thread.join(timeout=1.0)

        logger.info("STT stopped successfully")

    def _error(self, message: str) -> None:
        self._emit(SpeechEventType.ERROR, {"error": message})

    def _on_message(self, result, **kwargs):
        """Handle interim and final transcription results."""
        try:
            event = result_event(result)
            if event is None:
                return
            event_type, data = event
            if event_type == SpeechEventType.TRANSCRIPTION:
                # Length only: the transcript is what the caregiver said (personal data).
                logger.info("Transcription received", extra={"text_length": len(data["text"])})
            self._emit(event_type, data)
        except Exception as e:
            self._error(f"Error in on_message: {e}")

    def _on_metadata(self, metadata, **kwargs):
        """Handle metadata."""
        return None

    def _on_speech_started(self, speech_started, **kwargs):
        """Handle speech started event."""
        logger.info("Speech started")
        self._emit(SpeechEventType.SPEECH_STARTED, {})

    def _on_utterance_end(self, utterance_end, **kwargs):
        """Handle utterance end event."""
        return None

    def _on_error(self, error, **kwargs):
        """Handle errors."""
        self._error(f"Deepgram error: {error}")

    def _receive_messages(self):
        """Receive messages from Deepgram in a separate thread."""
        while self.running:
            try:
                if not hasattr(self, "dg_connection_context") or not self.dg_connection_context:
                    break
                message = self.dg_connection_context.recv()
                if isinstance(message, listen_v1.ListenV1Results):
                    self._on_message(message)
                elif isinstance(message, listen_v1.ListenV1Metadata):
                    self._on_metadata(message)
                elif isinstance(message, listen_v1.ListenV1SpeechStarted):
                    self._on_speech_started(message)
                elif isinstance(message, listen_v1.ListenV1UtteranceEnd):
                    self._on_utterance_end(message)
                else:
                    if hasattr(message, "error") or isinstance(message, Exception):
                        self._on_error(message)
            except Exception as e:
                if self.running:
                    self._error(f"Error receiving message: {e}")
                break

    def _stream_audio(self):
        """Stream audio to Deepgram in a separate thread."""
        try:
            while self.running and self.stream:
                try:
                    if not hasattr(self, "dg_connection_context") or not self.dg_connection_context:
                        break
                    data = self.stream.read(self.CHUNK, exception_on_overflow=False)
                    with self._tts_lock:
                        tts_is_playing = self.tts_playing
                    if not tts_is_playing and self.dg_connection_context and self.running:
                        self.dg_connection_context.send_media(data)
                        # Proof for the caregiver that the microphone hears them.
                        self._emit(SpeechEventType.AUDIO_LEVEL, {"level": audio_level(data)})
                except Exception as e:
                    if self.running:
                        self._error(f"Error streaming audio: {e}")
                    break
        except Exception as e:
            self._error(f"Error in audio stream: {e}")

    def pause_for_tts(self):
        """Pause sending audio frames to Deepgram during TTS playback."""
        with self._tts_lock:
            self.tts_playing = True
        logger.debug("STT paused audio frame transmission for TTS playback")
        self._emit(SpeechEventType.CAPTURE_PAUSED, {})

    def resume_after_tts(self):
        """Resume sending audio frames to Deepgram after TTS playback."""
        with self._tts_lock:
            self.tts_playing = False
        logger.debug("STT resumed audio frame transmission after TTS playback")
        self._emit(SpeechEventType.CAPTURE_RESUMED, {})


__all__ = ["SpeechToTextService", "SpeechEventCallback", "audio_level", "result_event"]
