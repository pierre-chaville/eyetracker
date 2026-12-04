"""Speech events from the audio threads: microphone level, interim/final transcripts, and
delivery to the server loop. No microphone or Deepgram connection."""
from __future__ import annotations

import asyncio
import math
import struct
import threading
from types import SimpleNamespace
from typing import Any

from app.services.speech_to_text import create_speech_event_callback
from app.services.stt import audio_level, result_event
from app.types import SpeechEventType


def pcm(amplitude: float, samples: int = 1600) -> bytes:
    """16-bit mono PCM: a square wave whose RMS equals `amplitude` (fraction of full scale)."""
    value = round(amplitude * 32767)
    return struct.pack(f"<{samples}h", *(value if i % 2 else -value for i in range(samples)))


# --- audio_level ------------------------------------------------------------------------------


def test_silence_is_zero() -> None:
    assert audio_level(pcm(0)) == 0.0
    assert audio_level(b"") == 0.0


def test_full_scale_is_one() -> None:
    assert audio_level(pcm(1.0)) == 1.0


def test_level_follows_decibels() -> None:
    # -20 dBFS sits two thirds of the way up a -60..0 dB scale, -40 dBFS one third.
    assert math.isclose(audio_level(pcm(0.1)), 2 / 3, abs_tol=0.01)
    assert math.isclose(audio_level(pcm(0.01)), 1 / 3, abs_tol=0.01)


def test_below_the_floor_is_zero() -> None:
    assert audio_level(pcm(0.0005)) == 0.0  # about -66 dBFS


def test_odd_byte_count_is_tolerated() -> None:
    assert audio_level(pcm(0.1) + b"\x01") == audio_level(pcm(0.1))


# --- result_event -----------------------------------------------------------------------------


def result(text: str, is_final: bool) -> SimpleNamespace:
    alternative = SimpleNamespace(transcript=text)
    return SimpleNamespace(is_final=is_final, channel=SimpleNamespace(alternatives=[alternative]))


def test_interim_result_is_a_partial_transcription() -> None:
    assert result_event(result("bonjour com", is_final=False)) == (
        SpeechEventType.TRANSCRIPTION_PARTIAL,
        {"text": "bonjour com"},
    )


def test_final_result_is_a_transcription() -> None:
    assert result_event(result("Bonjour, comment vas-tu ?", is_final=True)) == (
        SpeechEventType.TRANSCRIPTION,
        {"text": "Bonjour, comment vas-tu ?"},
    )


def test_empty_result_is_ignored() -> None:
    assert result_event(result("", is_final=True)) is None
    assert result_event(result("", is_final=False)) is None
    empty = SimpleNamespace(is_final=True, channel=SimpleNamespace(alternatives=[]))
    assert result_event(empty) is None


# --- create_speech_event_callback --------------------------------------------------------------


class RecordingBroadcaster:
    def __init__(self) -> None:
        self.events: list[tuple[str, dict[str, Any], int]] = []
        self.received = asyncio.Event()

    @property
    def connections_count(self) -> int:
        return 0

    async def broadcast(self, event_type: SpeechEventType | str, data: dict) -> None:
        self.events.append((str(event_type), data, threading.get_ident()))
        self.received.set()


async def test_events_from_an_audio_thread_are_broadcast_on_the_server_loop() -> None:
    broadcaster = RecordingBroadcaster()
    on_event = create_speech_event_callback(broadcaster, asyncio.get_running_loop())

    thread = threading.Thread(
        target=on_event, args=(SpeechEventType.AUDIO_LEVEL, {"level": 0.42})
    )
    thread.start()
    thread.join()
    await asyncio.wait_for(broadcaster.received.wait(), timeout=1)

    assert broadcaster.events == [("audio_level", {"level": 0.42}, threading.get_ident())]


async def test_events_after_the_loop_closed_are_dropped() -> None:
    loop = asyncio.new_event_loop()
    loop.close()
    broadcaster = RecordingBroadcaster()

    create_speech_event_callback(broadcaster, loop)(SpeechEventType.SPEECH_STARTED, {})

    assert broadcaster.events == []
