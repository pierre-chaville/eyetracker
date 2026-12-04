"""Shared fixtures and fakes for backend tests.

The app is used without its lifespan (httpx ``ASGITransport`` and ``AsgiWebSocket`` below do
not run it), so the real ``eyetracker.db``, the shared HTTP client and the
speech-to-text service are never started. ``get_session`` is overridden with an in-memory
SQLite database created per test.
"""
from __future__ import annotations

import asyncio
import json
import random
from collections.abc import AsyncIterator, Callable, Iterator
from typing import Any

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool
from sqlmodel import SQLModel

from app import models  # noqa: F401  (registers all tables on SQLModel.metadata)
from app.database import get_session
from app.main import app
from app.models import Caregiver, User
from app.schemas.config import ConfigModel

Point = tuple[float, float]
Affine = dict[str, float]

# A realistic tracker distortion: slight scale/shear plus an offset (pixels).
TRUE_AFFINE: Affine = {"a0": 40.0, "a1": 1.05, "a2": 0.02, "b0": -25.0, "b1": -0.01, "b2": 0.97}

# 3×3 grid of calibration targets on a 1920×1080 screen.
TARGETS: list[Point] = [(x, y) for y in (108.0, 540.0, 972.0) for x in (192.0, 960.0, 1728.0)]


def invert_affine(coeffs: Affine) -> Callable[[Point], Point]:
    """Return a function mapping a target point to the raw gaze that `coeffs` maps onto it."""
    a0, a1, a2 = coeffs["a0"], coeffs["a1"], coeffs["a2"]
    b0, b1, b2 = coeffs["b0"], coeffs["b1"], coeffs["b2"]
    det = a1 * b2 - a2 * b1

    def to_raw(target: Point) -> Point:
        tx, ty = target[0] - a0, target[1] - b0
        return ((b2 * tx - a2 * ty) / det, (a1 * ty - b1 * tx) / det)

    return to_raw


@pytest.fixture
def rng() -> random.Random:
    """Deterministic random generator."""
    return random.Random(42)


@pytest.fixture
def make_samples(rng: random.Random) -> Callable[..., list[dict[str, float]]]:
    """Build raw gaze samples around `center` with Gaussian noise and far outliers."""

    def _make(
        center: Point, n: int = 60, noise: float = 4.0, outliers: int = 0
    ) -> list[dict[str, float]]:
        samples = [
            {"x": rng.gauss(center[0], noise), "y": rng.gauss(center[1], noise)}
            for _ in range(n - outliers)
        ]
        samples += [
            {"x": center[0] + rng.uniform(300, 500), "y": center[1] - rng.uniform(300, 500)}
            for _ in range(outliers)
        ]
        rng.shuffle(samples)
        return samples

    return _make


# --- Database and API clients ---------------------------------------------------------------


@pytest.fixture
async def engine() -> AsyncIterator[AsyncEngine]:
    """In-memory SQLite shared by every session of the test (StaticPool = one connection)."""
    test_engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with test_engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)
    yield test_engine
    await test_engine.dispose()


@pytest.fixture
def session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False, autoflush=False)


@pytest.fixture
async def db(session_factory: async_sessionmaker[AsyncSession]) -> AsyncIterator[AsyncSession]:
    """A session for arranging and checking data directly in the database."""
    async with session_factory() as session:
        yield session


@pytest.fixture
async def client(
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[httpx.AsyncClient]:
    """Async HTTP client on the app, with `get_session` bound to the test database."""

    async def _get_session() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _get_session
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test/api/v1") as ac:
        yield ac
    app.dependency_overrides.clear()


class AsgiWebSocket:
    """Minimal WebSocket client speaking ASGI directly to the app, on the test's event loop.

    Starlette's TestClient is not used: the pinned Starlette (0.35) is incompatible with
    httpx >= 0.28. Use as ``async with AsgiWebSocket(path) as ws``.
    """

    TIMEOUT_S = 2.0

    def __init__(self, path: str) -> None:
        self._path = path
        self._to_app: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._from_app: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._task: asyncio.Task[None] | None = None

    async def __aenter__(self) -> AsgiWebSocket:
        scope = {
            "type": "websocket",
            "asgi": {"version": "3.0"},
            "scheme": "ws",
            "path": self._path,
            "raw_path": self._path.encode(),
            "root_path": "",
            "query_string": b"",
            "headers": [(b"host", b"test")],
            "client": ("127.0.0.1", 50000),
            "server": ("test", 80),
            "subprotocols": [],
        }
        self._task = asyncio.create_task(app(scope, self._to_app.get, self._from_app.put))
        await self._to_app.put({"type": "websocket.connect"})
        accepted = await self._next()
        assert accepted["type"] == "websocket.accept", accepted
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self._to_app.put({"type": "websocket.disconnect", "code": 1000})
        assert self._task is not None
        await asyncio.wait_for(self._task, self.TIMEOUT_S)

    async def _next(self) -> dict[str, Any]:
        return await asyncio.wait_for(self._from_app.get(), self.TIMEOUT_S)

    async def send_text(self, text: str) -> None:
        await self._to_app.put({"type": "websocket.receive", "text": text})

    async def receive_json(self) -> Any:
        message = await self._next()
        assert message["type"] == "websocket.send", message
        return json.loads(message.get("text") or message["bytes"])

    def has_pending_message(self) -> bool:
        return not self._from_app.empty()


@pytest.fixture
def ws_connect() -> Iterator[Callable[[str], AsgiWebSocket]]:
    """Open WebSocket sessions on the app: ``async with ws_connect('/api/v1/ws/...') as ws``."""
    yield AsgiWebSocket
    app.dependency_overrides.clear()


@pytest.fixture
def make_user(db: AsyncSession) -> Callable[..., Any]:
    """Insert a user directly in the test database."""

    async def _make(
        name: str = "Test user", calibration: str | None = None, notes: str | None = None
    ) -> User:
        user = User(name=name, calibration=calibration, notes=notes)
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return user

    return _make


@pytest.fixture
def calibration_payload(
    make_samples: Callable[..., list[dict[str, float]]],
) -> Callable[..., dict[str, Any]]:
    """Body of POST /calibration/process: samples on every target, seen through TRUE_AFFINE."""
    to_raw = invert_affine(TRUE_AFFINE)

    def _make(
        user_id: int,
        targets: list[Point] = TARGETS,
        skipped: frozenset[int] = frozenset(),
        timestamp: int | None = None,
    ) -> dict[str, Any]:
        points = []
        for i, target in enumerate(targets):
            points.append(
                {
                    "position": {"row": i // 3, "col": i % 3},
                    "targetX": target[0],
                    "targetY": target[1],
                    "samples": [] if i in skipped else make_samples(to_raw(target), outliers=6),
                    "skipped": i in skipped,
                    "time_to_fixation_ms": 250.0 + 10 * i,
                    "time_to_complete_ms": 1500.0,
                }
            )
        return {
            "user_id": user_id,
            "points": points,
            "timestamp": timestamp,
            "screen_width": 1920,
            "screen_height": 1080,
            "settings": {"dwell_ms": 1200},
        }

    return _make


# --- LLM, config, speech and pictogram fakes ------------------------------------------------


class FakeLLM:
    """Stands in for LLMService: records calls, answers with fixed choices or an error."""

    def __init__(self) -> None:
        self.choices: list[dict[str, Any]] = [
            {"text": "I want water", "probability": 0.6, "arasaac_keywords": ["water", "drink"]},
            {"text": "I am tired", "probability": 0.3, "arasaac_keywords": ["tired"]},
            {"text": "Play", "probability": 0.2, "arasaac_keywords": None},
        ]
        self.error: Exception | None = None
        self.analysis = "## Summary\nGood session."
        self.choice_calls: list[dict[str, Any]] = []
        self.text_calls: list[tuple[str, str]] = []
        self.created_with: list[dict[str, Any]] = []

    def factory(self, **kwargs: Any) -> FakeLLM:
        """Replacement for `get_llm_service(provider=..., model=..., temperature=...)`."""
        self.created_with.append(kwargs)
        return self

    async def generate_choices(self, **kwargs: Any) -> list[dict[str, Any]]:
        self.choice_calls.append(kwargs)
        if self.error:
            raise self.error
        return [dict(c) for c in self.choices]

    async def generate_plain_text(self, system_prompt: str, user_message: str) -> str:
        self.text_calls.append((system_prompt, user_message))
        if self.error:
            raise self.error
        return self.analysis


@pytest.fixture
def fake_llm(monkeypatch: pytest.MonkeyPatch) -> FakeLLM:
    llm = FakeLLM()
    monkeypatch.setattr("app.services.suggestions.get_llm_service", llm.factory)
    monkeypatch.setattr("app.services.llm.get_llm_service", llm.factory)  # session analysis
    return llm


@pytest.fixture
def app_config(monkeypatch: pytest.MonkeyPatch) -> ConfigModel:
    """Config served instead of config.json (mutable per test)."""
    config = ConfigModel(
        provider="openai",
        model="test-model",
        temperature=0.2,
        communicate_prompt="COMMUNICATE PROMPT",
        keyboard_prompt="KEYBOARD PROMPT",
        tts_language="fr-FR",
    )
    monkeypatch.setattr("app.services.suggestions.load_config", lambda: config)
    monkeypatch.setattr("app.services.communication.load_config", lambda: config)
    return config


class FakeSpeech:
    def __init__(self) -> None:
        self.spoken: list[str] = []

    async def speak_text(self, text: str) -> str | None:
        self.spoken.append(text)
        return "UklGRg=="  # base64 of the first bytes of a WAV file


@pytest.fixture
def fake_speech(monkeypatch: pytest.MonkeyPatch) -> FakeSpeech:
    speech = FakeSpeech()
    monkeypatch.setattr("app.services.communication.speak_text", speech.speak_text)
    return speech


class FakeArasaac:
    """Pictogram lookup: a URL per first keyword, nothing for keywords in `unknown`."""

    def __init__(self) -> None:
        self.calls: list[tuple[list[str], str]] = []
        self.unknown: set[str] = set()

    async def resolve_pictogram_url(self, keywords: list[str], locale: str = "en") -> str | None:
        self.calls.append((list(keywords), locale))
        known = [k for k in keywords if k not in self.unknown]
        return f"https://pictos.test/{known[0]}.png" if known else None


@pytest.fixture
def fake_arasaac(monkeypatch: pytest.MonkeyPatch) -> FakeArasaac:
    arasaac = FakeArasaac()
    monkeypatch.setattr("app.services.arasaac.resolve_pictogram_url", arasaac.resolve_pictogram_url)
    return arasaac


@pytest.fixture
def make_caregiver(db: AsyncSession) -> Callable[..., Any]:
    async def _make(name: str = "Caregiver", description: str | None = None) -> Caregiver:
        caregiver = Caregiver(name=name, description=description)
        db.add(caregiver)
        await db.commit()
        await db.refresh(caregiver)
        return caregiver

    return _make
