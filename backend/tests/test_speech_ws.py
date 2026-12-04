"""Tests for the speech-to-text WebSocket, its broadcaster and the start/stop/status endpoints.

No microphone or Deepgram connection: `SpeechToTextService` is replaced with a fake.
"""
from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any

import httpx
import pytest
from fastapi import WebSocketDisconnect

from app.main import app
from app.routers.speech_to_text import WebSocketBroadcaster, get_broadcaster
from app.services import speech_to_text as stt_module
from app.types import SpeechEventType
from tests.conftest import AsgiWebSocket

Connect = Callable[[str], AsgiWebSocket]

WS_PATH = "/api/v1/ws/speech-to-text"


@pytest.fixture
def broadcaster() -> Iterator[WebSocketBroadcaster]:
    """A fresh broadcaster per test instead of the module-wide one."""
    fresh = WebSocketBroadcaster()
    app.dependency_overrides[get_broadcaster] = lambda: fresh
    yield fresh
    app.dependency_overrides.pop(get_broadcaster, None)


class FakeSpeechToTextService:
    """Stands in for the Deepgram/PyAudio service."""

    instances: list[FakeSpeechToTextService] = []
    fail_on_start = False

    def __init__(self, on_event: Callable[[SpeechEventType, dict[str, Any]], None]) -> None:
        self.is_active = False
        self.start_args: dict[str, Any] | None = None
        self.on_event = on_event
        FakeSpeechToTextService.instances.append(self)

    def start(self, language: str = "fr", model: str = "nova-2") -> None:
        if FakeSpeechToTextService.fail_on_start:
            raise RuntimeError("microphone not found")
        self.start_args = {"language": language, "model": model}
        self.is_active = True

    def stop(self) -> None:
        self.is_active = False


@pytest.fixture
def fake_stt(monkeypatch: pytest.MonkeyPatch) -> Iterator[type[FakeSpeechToTextService]]:
    FakeSpeechToTextService.instances = []
    FakeSpeechToTextService.fail_on_start = False
    monkeypatch.setattr(stt_module, "SpeechToTextService", FakeSpeechToTextService)
    monkeypatch.setattr(stt_module, "_speech_to_text_service", None)
    yield FakeSpeechToTextService


# --- WebSocket endpoint ---------------------------------------------------------------------


async def test_client_receives_connected_event_first(
    ws_connect: Connect, broadcaster: WebSocketBroadcaster
) -> None:
    async with ws_connect(WS_PATH) as ws:
        message = await ws.receive_json()

        assert message["type"] == "connected"
        assert message["data"] == {"message": "WebSocket connected"}
        assert "timestamp" in message
        assert broadcaster.connections_count == 1


async def test_text_from_client_is_answered_with_pong(
    ws_connect: Connect, broadcaster: WebSocketBroadcaster
) -> None:
    async with ws_connect(WS_PATH) as ws:
        await ws.receive_json()  # connected
        await ws.send_text("ping")

        assert await ws.receive_json() == {"type": "pong", "data": "ping"}


async def test_disconnect_removes_the_connection(
    ws_connect: Connect, broadcaster: WebSocketBroadcaster
) -> None:
    async with ws_connect(WS_PATH) as ws:
        await ws.receive_json()
        assert broadcaster.connections_count == 1

    # The client left: the server loop ended and its `finally` removed the socket.
    assert broadcaster.connections_count == 0


async def test_broadcast_reaches_every_connected_client(
    ws_connect: Connect, broadcaster: WebSocketBroadcaster
) -> None:
    async with ws_connect(WS_PATH) as first, ws_connect(WS_PATH) as second:
        await first.receive_json()
        await second.receive_json()
        assert broadcaster.connections_count == 2

        await broadcaster.broadcast(SpeechEventType.TRANSCRIPTION, {"text": "bonjour"})

        for ws in (first, second):
            message = await ws.receive_json()
            assert message["type"] == "transcription"
            assert message["data"] == {"text": "bonjour"}
            assert not ws.has_pending_message()


async def test_client_that_left_no_longer_receives_broadcasts(
    ws_connect: Connect, broadcaster: WebSocketBroadcaster
) -> None:
    async with ws_connect(WS_PATH) as staying:
        await staying.receive_json()
        async with ws_connect(WS_PATH) as leaving:
            await leaving.receive_json()
        assert broadcaster.connections_count == 1

        await broadcaster.broadcast(SpeechEventType.SPEECH_STARTED, {})

        assert (await staying.receive_json())["type"] == "speech_started"
        assert not leaving.has_pending_message()


# --- Broadcaster with failing sockets -------------------------------------------------------


class FakeSocket:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.sent: list[dict[str, Any]] = []
        self.accepted = False

    async def accept(self) -> None:
        self.accepted = True

    async def send_json(self, message: dict[str, Any]) -> None:
        if self.fail:
            raise WebSocketDisconnect(code=1006)
        self.sent.append(message)


async def test_broadcast_drops_dead_sockets_and_still_serves_the_others() -> None:
    broadcaster = WebSocketBroadcaster()
    alive, dead = FakeSocket(), FakeSocket(fail=True)
    await broadcaster.connect(alive)  # type: ignore[arg-type]
    await broadcaster.connect(dead)  # type: ignore[arg-type]
    assert alive.accepted and broadcaster.connections_count == 2

    await broadcaster.broadcast("speech_started", {})

    assert broadcaster.connections_count == 1
    assert [m["type"] for m in alive.sent] == ["speech_started"]

    await broadcaster.broadcast("transcription", {"text": "encore"})
    assert [m["type"] for m in alive.sent] == ["speech_started", "transcription"]


async def test_broadcast_with_no_client_does_nothing() -> None:
    broadcaster = WebSocketBroadcaster()
    await broadcaster.broadcast("error", {"error": "x"})
    assert broadcaster.connections_count == 0


def test_disconnect_of_unknown_socket_is_harmless() -> None:
    WebSocketBroadcaster().disconnect(FakeSocket())  # type: ignore[arg-type]


# --- Start / stop / status ------------------------------------------------------------------


async def test_status_when_idle_reports_websocket_connections(
    client: httpx.AsyncClient,
    ws_connect: Connect,
    broadcaster: WebSocketBroadcaster,
    fake_stt: type[FakeSpeechToTextService],
) -> None:
    async with ws_connect(WS_PATH) as ws:
        await ws.receive_json()
        response = await client.get("/speech-to-text/status")

    assert response.status_code == 200
    assert response.json() == {"is_active": False, "websocket_connections": 1}


async def test_start_then_stop(
    client: httpx.AsyncClient, broadcaster: WebSocketBroadcaster, fake_stt: type[FakeSpeechToTextService]
) -> None:
    started = await client.post("/speech-to-text/start")
    assert started.status_code == 200
    assert started.json() == {"success": True, "message": "Speech-to-text started"}
    assert fake_stt.instances[0].start_args == {"language": "fr", "model": "nova-2"}
    assert (await client.get("/speech-to-text/status")).json()["is_active"] is True

    again = await client.post("/speech-to-text/start")
    assert again.json()["message"] == "Speech-to-text is already active"
    assert len(fake_stt.instances) == 1

    stopped = await client.post("/speech-to-text/stop")
    assert stopped.json() == {"success": True, "message": "Speech-to-text stopped"}
    assert (await client.get("/speech-to-text/status")).json()["is_active"] is False


async def test_stop_when_not_running(
    client: httpx.AsyncClient, broadcaster: WebSocketBroadcaster, fake_stt: type[FakeSpeechToTextService]
) -> None:
    response = await client.post("/speech-to-text/stop")
    assert response.status_code == 200
    assert response.json()["message"] == "Speech-to-text is not active"


async def test_start_failure_is_a_500_with_the_reason(
    client: httpx.AsyncClient, broadcaster: WebSocketBroadcaster, fake_stt: type[FakeSpeechToTextService]
) -> None:
    fake_stt.fail_on_start = True

    response = await client.post("/speech-to-text/start")

    assert response.status_code == 500
    assert "microphone not found" in response.json()["detail"]


async def test_start_without_stt_dependencies_is_503(
    client: httpx.AsyncClient,
    broadcaster: WebSocketBroadcaster,
    fake_stt: type[FakeSpeechToTextService],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(stt_module, "SpeechToTextService", None)

    response = await client.post("/speech-to-text/start")

    assert response.status_code == 503


async def test_events_of_a_running_capture_reach_the_websocket(
    client: httpx.AsyncClient,
    ws_connect: Connect,
    broadcaster: WebSocketBroadcaster,
    fake_stt: type[FakeSpeechToTextService],
) -> None:
    async with ws_connect(WS_PATH) as ws:
        await ws.receive_json()
        assert (await client.post("/speech-to-text/start")).status_code == 200
        emit = fake_stt.instances[0].on_event

        sequence = [
            (SpeechEventType.CAPTURE_RESUMED, {}),
            (SpeechEventType.AUDIO_LEVEL, {"level": 0.5}),
            (SpeechEventType.SPEECH_STARTED, {}),
            (SpeechEventType.TRANSCRIPTION_PARTIAL, {"text": "tu veux"}),
            (SpeechEventType.TRANSCRIPTION, {"text": "Tu veux boire ?"}),
            (SpeechEventType.CAPTURE_PAUSED, {}),
        ]
        for event_type, data in sequence:
            emit(event_type, data)
        received = [await ws.receive_json() for _ in sequence]

    assert [(m["type"], m["data"]) for m in received] == [
        (str(event_type), data) for event_type, data in sequence
    ]
