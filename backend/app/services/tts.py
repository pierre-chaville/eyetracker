"""
Text-to-Speech service: speech synthesis through OpenRouter (POST /audio/speech).

The model (e.g. mistralai/voxtral-mini-tts-3-0) and voice (e.g. fr_marie_happy) come from
the Setup page (config.json). Generated audio is cached on disk and played on the backend.
"""
from __future__ import annotations

import hashlib
import os
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import httpx
import pygame

from app.http_client import get_httpx_client
from app.settings import Settings, get_settings
from app.utils.exceptions import TTSConfigurationError, TTSProviderError
from app.utils.logging import get_logger
from app.utils.retry import async_with_retry_and_timing

logger = get_logger(__name__)

AUDIO_FORMAT = "mp3"
_MODELS_CACHE_SECONDS = 3600
_RETRY_STATUS = {408, 429, 500, 502, 503, 504, 524, 529}


@dataclass(frozen=True)
class SpeechOptions:
    """Parameters of one synthesis request."""

    model: str
    voice: str
    speed: float = 1.0
    provider: str = ""


@dataclass(frozen=True)
class TTSModelInfo:
    """A speech model offered by OpenRouter, with its voices."""

    id: str
    name: str
    voices: list[str]


def _should_retry(exc: BaseException) -> bool:
    if isinstance(exc, httpx.RequestError):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code in _RETRY_STATUS
    return False


def _error_detail(response: httpx.Response) -> str:
    try:
        data = response.json()
        error = data.get("error") if isinstance(data, dict) else None
        message = error.get("message") if isinstance(error, dict) else None
        if message:
            return f"{response.status_code}: {message}"
    except ValueError:
        pass
    return f"{response.status_code}: {(response.text or '')[:200]}"


class TTSService:
    """Speech synthesis through the OpenRouter audio API, with a filesystem cache."""

    def __init__(self, settings: Settings, cache_dir: Optional[Path] = None) -> None:
        self._settings = settings
        self.cache_dir = cache_dir
        if self.cache_dir is not None:
            self.cache_dir.mkdir(exist_ok=True)
        self._models_cache: Optional[tuple[float, list[TTSModelInfo]]] = None

    # ------------------------------------------------------------------ cache

    def _cache_path(self, text: str, options: SpeechOptions) -> Optional[Path]:
        if self.cache_dir is None:
            return None
        key_data = (
            f"openrouter:{options.model}:{options.voice}:{options.speed:.2f}:"
            f"{options.provider}:{text}"
        )
        key = hashlib.sha256(key_data.encode("utf-8")).hexdigest()
        subdir = self.cache_dir / key[:2]
        subdir.mkdir(exist_ok=True)
        return subdir / f"{key}.{AUDIO_FORMAT}"

    @staticmethod
    def _load_from_cache(path: Optional[Path]) -> Optional[bytes]:
        try:
            if path is not None and path.exists():
                data = path.read_bytes()
                logger.debug("TTS cache hit: %s bytes", len(data))
                return data
        except OSError as exc:
            logger.warning("TTS cache load failed: %s", exc, exc_info=True)
        return None

    @staticmethod
    def _save_to_cache(path: Optional[Path], data: bytes) -> None:
        try:
            if path is not None:
                path.write_bytes(data)
        except OSError as exc:
            logger.warning("TTS cache save failed: %s", exc, exc_info=True)

    # ------------------------------------------------------------------ HTTP

    def _base_url(self) -> str:
        return self._settings.openrouter_base_url.rstrip("/")

    def _headers(self) -> dict[str, str]:
        api_key = self._settings.openrouter_api_key
        if not api_key:
            raise TTSConfigurationError("OPENROUTER_API_KEY is not set in backend/.env")
        return {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "X-Title": "Eye Tracker",
        }

    async def _request(
        self, method: str, url: str, payload: Optional[dict[str, object]] = None
    ) -> httpx.Response:
        timeout = self._settings.http_timeout_seconds
        headers = self._headers() if payload is not None else None
        client = get_httpx_client()
        if client is not None:
            response = await client.request(
                method, url, json=payload, headers=headers, timeout=timeout
            )
        else:
            async with httpx.AsyncClient(timeout=timeout) as own_client:
                response = await own_client.request(method, url, json=payload, headers=headers)
        response.raise_for_status()
        return response

    # ------------------------------------------------------------------ public API

    async def generate_speech(self, text: str, options: SpeechOptions) -> Optional[bytes]:
        """Synthesize text to MP3 bytes.

        Args:
            text: Text to speak.
            options: Model, voice, speed and optional OpenRouter provider routing.

        Returns:
            MP3 audio bytes, or None for empty text.

        Raises:
            TTSConfigurationError: API key, model or voice missing.
            TTSProviderError: OpenRouter refused or failed the request.
        """
        text = (text or "").strip()
        if not text:
            return None
        if not options.model or not options.voice:
            raise TTSConfigurationError("TTS model and voice must be set in Setup > TTS")

        cache_path = self._cache_path(text, options)
        cached = self._load_from_cache(cache_path)
        if cached:
            return cached

        payload: dict[str, object] = {
            "model": options.model,
            "input": text,
            "voice": options.voice,
            "response_format": AUDIO_FORMAT,
        }
        # Only send speed when changed: models without speed control reject non-default values.
        if abs(options.speed - 1.0) > 1e-3:
            payload["speed"] = options.speed
        if options.provider:
            payload["provider"] = {"order": [options.provider], "allow_fallbacks": False}

        try:
            try:
                response = await self._synthesize(options.model, payload)
            except httpx.HTTPStatusError as exc:
                # Some models (e.g. Voxtral) have no speed control and answer 400: speak anyway.
                if "speed" not in payload or exc.response.status_code != 400:
                    raise
                logger.warning(
                    "Model %s refused speed %s, retrying at normal speed",
                    options.model,
                    options.speed,
                )
                payload.pop("speed")
                response = await self._synthesize(options.model, payload)
        except httpx.HTTPStatusError as exc:
            detail = _error_detail(exc.response)
            logger.warning("OpenRouter TTS HTTP error %s", detail)
            raise TTSProviderError(f"OpenRouter TTS error {detail}") from exc
        except httpx.RequestError as exc:
            logger.warning("OpenRouter TTS request failed: %s", exc)
            raise TTSProviderError(f"OpenRouter TTS request failed: {exc}") from exc

        audio = response.content
        content_type = response.headers.get("content-type", "")
        if not audio or content_type.startswith("application/json"):
            raise TTSProviderError(f"OpenRouter TTS returned no audio ({content_type})")
        self._save_to_cache(cache_path, audio)
        return audio

    async def _synthesize(self, model: str, payload: dict[str, object]) -> httpx.Response:
        return await async_with_retry_and_timing(
            logger,
            f"OpenRouter TTS {model}",
            self._request,
            "POST",
            f"{self._base_url()}/audio/speech",
            payload,
            retry_if=_should_retry,
        )

    async def list_models(self) -> list[TTSModelInfo]:
        """List OpenRouter speech models with their voices (cached for an hour)."""
        now = time.monotonic()
        if self._models_cache and now - self._models_cache[0] < _MODELS_CACHE_SECONDS:
            return self._models_cache[1]
        try:
            response = await async_with_retry_and_timing(
                logger,
                "OpenRouter list speech models",
                self._request,
                "GET",
                f"{self._base_url()}/models?output_modalities=speech",
                retry_if=_should_retry,
            )
            data = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Could not list OpenRouter speech models: %s", exc)
            raise TTSProviderError(f"Could not list OpenRouter speech models: {exc}") from exc

        models: list[TTSModelInfo] = []
        raw_models = data.get("data") if isinstance(data, dict) else None
        for item in raw_models if isinstance(raw_models, list) else []:
            if not isinstance(item, dict) or not item.get("id"):
                continue
            voices = item.get("supported_voices")
            models.append(
                TTSModelInfo(
                    id=str(item["id"]),
                    name=str(item.get("name") or item["id"]),
                    voices=[str(v) for v in voices] if isinstance(voices, list) else [],
                )
            )
        models.sort(key=lambda m: m.name.lower())
        self._models_cache = (now, models)
        return models

    _playback_lock = threading.Lock()

    _MAX_PLAYBACK_SECONDS = 30

    def play_audio_async(self, audio_data: bytes, audio_format: str = "mp3", stt_service=None):
        """Play audio asynchronously in a separate thread."""

        def _play_audio():
            if not self._playback_lock.acquire(timeout=2):
                logger.warning("TTS playback skipped – another playback is in progress")
                return

            tmp_path: Optional[str] = None
            stt_was_active = False
            try:
                if stt_service and hasattr(stt_service, "is_active") and stt_service.is_active:
                    stt_was_active = True
                    logger.debug("Pausing STT during TTS playback")
                    try:
                        if hasattr(stt_service, "pause_for_tts"):
                            stt_service.pause_for_tts()
                        else:
                            stt_service.stop()
                    except Exception as e:
                        logger.warning("Error pausing STT: %s", e, exc_info=True)

                with tempfile.NamedTemporaryFile(
                    delete=False, suffix=f".{audio_format}"
                ) as tmp_file:
                    tmp_path = tmp_file.name
                    tmp_file.write(audio_data)

                try:
                    pygame.mixer.quit()
                except Exception:
                    pass
                pygame.mixer.init()

                pygame.mixer.music.load(tmp_path)
                pygame.mixer.music.play()

                deadline = time.monotonic() + self._MAX_PLAYBACK_SECONDS
                while pygame.mixer.music.get_busy():
                    if time.monotonic() > deadline:
                        logger.warning("TTS playback exceeded %ss timeout, stopping", self._MAX_PLAYBACK_SECONDS)
                        break
                    pygame.time.wait(100)

                pygame.mixer.music.stop()
                pygame.mixer.music.unload()
                logger.debug("TTS playback finished (format: %s)", audio_format)
            except Exception as e:
                logger.exception("Error playing TTS audio: %s", e)
            finally:
                try:
                    pygame.mixer.quit()
                except Exception:
                    pass

                if tmp_path and os.path.exists(tmp_path):
                    try:
                        os.unlink(tmp_path)
                    except OSError:
                        logger.debug("Could not delete temp file %s, will be cleaned up later", tmp_path)

                if stt_was_active and stt_service:
                    logger.debug("Resuming STT after TTS playback")
                    try:
                        if hasattr(stt_service, "resume_after_tts"):
                            stt_service.resume_after_tts()
                        else:
                            stt_service.start(language="fr", model="nova-2")
                    except Exception as e:
                        logger.warning("Error resuming STT: %s", e, exc_info=True)

                self._playback_lock.release()

        thread = threading.Thread(target=_play_audio, daemon=True)
        thread.start()
        logger.debug("TTS playback started in background (format: %s)", audio_format)



_tts_service: Optional[TTSService] = None


def get_tts_service() -> TTSService:
    """Return the shared TTS service (one instance, so the playback lock is shared)."""
    global _tts_service
    if _tts_service is None:
        backend_dir = Path(__file__).resolve().parents[2]
        _tts_service = TTSService(settings=get_settings(), cache_dir=backend_dir / "tts_cache")
    return _tts_service


__all__ = ["AUDIO_FORMAT", "SpeechOptions", "TTSModelInfo", "TTSService", "get_tts_service"]
