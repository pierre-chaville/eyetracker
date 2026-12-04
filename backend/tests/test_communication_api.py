"""API tests for /communication: choices, selection, sessions and AI session analysis.

LLM, speech, pictograms and config.json are faked (see conftest): no network, no audio.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CommunicationSession, SessionStep
from app.schemas.config import ConfigModel
from app.services.communication import CommunicationSessionService
from app.utils.exceptions import EntityNotFoundError
from tests.conftest import FakeArasaac, FakeLLM, FakeSpeech


async def _create_session(client: httpx.AsyncClient, **body: Any) -> dict[str, Any]:
    response = await client.post("/communication/sessions", json=body)
    assert response.status_code == 201, response.text
    return response.json()


# --- POST /communication/choices ------------------------------------------------------------


async def test_choices_are_numbered_in_probability_order(
    client: httpx.AsyncClient, fake_llm: FakeLLM, app_config: ConfigModel, fake_arasaac: FakeArasaac
) -> None:
    response = await client.post("/communication/choices", json={"choice_count": 4})

    assert response.status_code == 200
    assert response.json() == {
        "choices": [
            {"id": "1", "text": "I want water", "icon": None, "probability": 0.6, "pictogram_url": None},
            {"id": "2", "text": "I am tired", "icon": None, "probability": 0.3, "pictogram_url": None},
            {"id": "3", "text": "Play", "icon": None, "probability": 0.2, "pictogram_url": None},
        ]
    }
    assert fake_arasaac.calls == []  # no pictogram lookup outside AAC mode
    assert "exactly 4 cells" in fake_llm.choice_calls[0]["system_prompt"]


async def test_aac_mode_adds_a_pictogram_per_choice_in_the_tts_language(
    client: httpx.AsyncClient, fake_llm: FakeLLM, app_config: ConfigModel, fake_arasaac: FakeArasaac
) -> None:
    fake_arasaac.unknown = {"tired"}

    response = await client.post("/communication/choices", json={"aac_mode": True})

    urls = [c["pictogram_url"] for c in response.json()["choices"]]
    assert urls == [
        "https://pictos.test/water.png",  # first keyword found
        None,  # no keyword matched
        None,  # no keywords: no lookup
    ]
    assert fake_arasaac.calls == [(["water", "drink"], "fr"), (["tired"], "fr")]  # "fr-FR" -> "fr"


async def test_choices_fall_back_when_the_llm_fails(
    client: httpx.AsyncClient, fake_llm: FakeLLM, app_config: ConfigModel
) -> None:
    fake_llm.error = RuntimeError("provider down")

    response = await client.post("/communication/choices", json={"choice_count": 2})

    assert response.status_code == 200
    assert [c["text"] for c in response.json()["choices"]] == ["Yes", "No"]


@pytest.mark.parametrize("count", [1, 9])
async def test_choice_count_outside_2_to_8_is_rejected(
    client: httpx.AsyncClient, fake_llm: FakeLLM, app_config: ConfigModel, count: int
) -> None:
    response = await client.post("/communication/choices", json={"choice_count": count})
    assert response.status_code == 422
    assert fake_llm.choice_calls == []


# --- POST /communication/select -------------------------------------------------------------


async def test_full_step_choices_then_gaze_selection_is_recorded(
    client: httpx.AsyncClient,
    fake_llm: FakeLLM,
    app_config: ConfigModel,
    fake_speech: FakeSpeech,
) -> None:
    session = await _create_session(client, user_id=None)
    await client.post(
        "/communication/choices",
        json={
            "session_id": session["id"],
            "step_number": 1,
            "conversation_history": [{"role": "caregiver", "content": "Thirsty?"}],
        },
    )

    response = await client.post(
        "/communication/select",
        json={
            "choice_id": "1",
            "choice_text": "I want water",
            "current_text": "I want water",
            "session_id": session["id"],
            "step_number": 1,
            "activation_mode": "gaze_dwell",
            "dwell_time_ms": 1350,
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "success": True,
        "message": "Choice '1' selected",
        "updated_text": "I want water",
        "audio_base64": "UklGRg==",
        "error": None,
    }
    assert fake_speech.spoken == ["I want water"]

    detail = (await client.get(f"/communication/sessions/{session['id']}")).json()
    [step] = detail["steps"]
    assert step["message_role"] == "caregiver"
    assert step["message_content"] == "Thirsty?"
    assert step["selected_choice_text"] == "I want water"
    assert step["activation_mode"] == "gaze_dwell"
    assert step["dwell_time_ms"] == 1350
    assert [c["text"] for c in step["choices"]] == ["I want water", "I am tired", "Play"]


async def test_selection_without_text_is_not_spoken(
    client: httpx.AsyncClient, fake_speech: FakeSpeech, app_config: ConfigModel
) -> None:
    response = await client.post("/communication/select", json={"choice_id": "3"})

    assert response.status_code == 200
    assert response.json()["audio_base64"] is None
    assert fake_speech.spoken == []


async def test_selection_for_an_unknown_step_is_still_spoken_and_stores_nothing(
    client: httpx.AsyncClient, db: AsyncSession, fake_speech: FakeSpeech, app_config: ConfigModel
) -> None:
    session = await _create_session(client)

    response = await client.post(
        "/communication/select",
        json={"choice_id": "1", "choice_text": "Yes", "session_id": session["id"], "step_number": 7},
    )

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert fake_speech.spoken == ["Yes"]
    detail = (await client.get(f"/communication/sessions/{session['id']}")).json()
    assert detail["steps"] == []


# --- Sessions -----------------------------------------------------------------------------------


async def test_create_and_get_a_session(client: httpx.AsyncClient) -> None:
    created = await _create_session(
        client, user_id=1, caregiver_id=2, prompt="P", llm_model="m", temperature=0.4
    )

    assert created["session_type"] == "communication"
    assert created["steps"] == []
    assert created["ended_at"] is None
    fetched = (await client.get(f"/communication/sessions/{created['id']}")).json()
    assert fetched == created


async def test_get_unknown_session_is_404(client: httpx.AsyncClient) -> None:
    response = await client.get("/communication/sessions/999")
    assert response.status_code == 404
    assert response.json()["detail"] == "Session with id 999 not found"


async def test_list_filters_and_orders_most_recent_first(
    client: httpx.AsyncClient, db: AsyncSession
) -> None:
    start = datetime(2026, 1, 1, 10, 0, 0)
    rows = [
        CommunicationSession(user_id=1, session_type="communication", started_at=start),
        CommunicationSession(user_id=1, session_type="keyboard", started_at=start + timedelta(hours=1)),
        CommunicationSession(user_id=2, session_type="communication", started_at=start + timedelta(hours=2)),
        CommunicationSession(user_id=1, session_type="communication", started_at=start + timedelta(hours=3)),
    ]
    db.add_all(rows)
    await db.commit()
    ids = [r.id for r in rows]

    async def listed(**params: Any) -> list[int]:
        return [s["id"] for s in (await client.get("/communication/sessions", params=params)).json()]

    assert await listed() == [ids[3], ids[2], ids[1], ids[0]]
    assert await listed(user_id=1) == [ids[3], ids[1], ids[0]]
    assert await listed(user_id=1, session_type="communication") == [ids[3], ids[0]]
    assert await listed(skip=1, limit=2) == [ids[2], ids[1]]


async def test_ending_a_session_with_feedback(client: httpx.AsyncClient) -> None:
    session = await _create_session(client)
    ended_at = "2026-12-04T10:30:00"

    response = await client.put(
        f"/communication/sessions/{session['id']}",
        json={"ended_at": ended_at, "feedback": {"overall_rating": "good", "key_achievements": ["said yes"]}},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["ended_at"] == ended_at
    assert body["feedback"] == {"overall_rating": "good", "key_achievements": ["said yes"]}  # no nulls
    assert body["updated_at"] > session["updated_at"]


async def test_update_unknown_session_is_404(client: httpx.AsyncClient) -> None:
    response = await client.put("/communication/sessions/999", json={})
    assert response.status_code == 404


async def test_delete_removes_the_session_and_its_steps(
    client: httpx.AsyncClient, db: AsyncSession, fake_llm: FakeLLM, app_config: ConfigModel
) -> None:
    session = await _create_session(client)
    other = await _create_session(client)
    for session_id in (session["id"], other["id"]):
        await client.post("/communication/choices", json={"session_id": session_id, "step_number": 1})

    response = await client.delete(f"/communication/sessions/{session['id']}")

    assert response.status_code == 204
    assert (await client.get(f"/communication/sessions/{session['id']}")).status_code == 404
    steps = (await db.execute(select(SessionStep.session_id))).scalars().all()
    assert steps == [other["id"]]  # only the other session's step is left


async def test_delete_unknown_session_is_404(client: httpx.AsyncClient) -> None:
    assert (await client.delete("/communication/sessions/999")).status_code == 404


async def test_add_a_step_by_hand(client: httpx.AsyncClient) -> None:
    session = await _create_session(client)

    response = await client.post(
        f"/communication/sessions/{session['id']}/steps",
        json={
            "session_id": session["id"],
            "step_number": 1,
            "message_role": "caregiver",
            "message_content": "Hi",
            "selected_choice_text": "Hello",
        },
    )

    assert response.status_code == 201
    assert response.json()["selected_choice_text"] == "Hello"
    assert (await client.post("/communication/sessions/999/steps", json={"session_id": 999, "step_number": 1})).status_code == 404


async def test_add_a_step_with_choices(client: httpx.AsyncClient) -> None:
    session = await _create_session(client)

    response = await client.post(
        f"/communication/sessions/{session['id']}/steps",
        json={
            "session_id": session["id"],
            "step_number": 1,
            "choices": [{"text": "Yes", "probability": 0.7}, {"text": "No", "probability": 0.3}],
        },
    )

    assert response.status_code == 201, response.text
    assert response.json()["choices"] == [
        {"text": "Yes", "probability": 0.7},
        {"text": "No", "probability": 0.3},
    ]
    detail = (await client.get(f"/communication/sessions/{session['id']}")).json()
    assert detail["steps"][0]["choices"] == response.json()["choices"]


async def test_add_a_step_rejects_a_choice_without_text(client: httpx.AsyncClient) -> None:
    session = await _create_session(client)

    response = await client.post(
        f"/communication/sessions/{session['id']}/steps",
        json={"session_id": session["id"], "step_number": 1, "choices": [{"probability": 0.7}]},
    )

    assert response.status_code == 422


# --- Step selection (used by the keyboard) ------------------------------------------------------


async def test_update_step_selection(db: AsyncSession) -> None:
    session = CommunicationSession(session_type="keyboard")
    db.add(session)
    await db.commit()
    db.add(SessionStep(session_id=session.id, step_number=2, choices_json=[{"text": "A", "probability": 1.0}]))
    await db.commit()
    service = CommunicationSessionService(db)

    await service.update_step_selection(session.id, 2, "A", activation_mode="click", dwell_time_ms=None)

    detail = await service.get_session(session.id)
    assert detail.steps is not None
    assert (detail.steps[0].selected_choice_text, detail.steps[0].activation_mode) == ("A", "click")
    with pytest.raises(EntityNotFoundError):
        await service.update_step_selection(session.id, 99, "A")
    with pytest.raises(EntityNotFoundError):
        await service.update_step_selection(999, 2, "A")


# --- POST /communication/sessions/{id}/analyze ------------------------------------------------


async def test_analysis_sends_the_session_and_stores_the_markdown(
    client: httpx.AsyncClient, fake_llm: FakeLLM, app_config: ConfigModel, fake_speech: FakeSpeech
) -> None:
    app_config.prompt_session_analysis = "ANALYSIS PROMPT"
    session = await _create_session(client, user_notes="Rett, 12 years old")
    await client.post("/communication/choices", json={"session_id": session["id"], "step_number": 1})
    await client.post(
        "/communication/select",
        json={"choice_id": "2", "choice_text": "I am tired", "session_id": session["id"], "step_number": 1},
    )

    response = await client.post(f"/communication/sessions/{session['id']}/analyze")

    assert response.status_code == 200
    assert response.json()["ai_analysis_markdown"] == "## Summary\nGood session."
    [(system_prompt, user_message)] = fake_llm.text_calls
    assert system_prompt == "ANALYSIS PROMPT"
    payload = json.loads(user_message.split("\n\n", 1)[1])
    assert payload["session_context"]["user_notes"] == "Rett, 12 years old"
    assert payload["steps"][0]["selected_choice_text"] == "I am tired"
    assert len(payload["steps"][0]["choices"]) == 3


async def test_analysis_uses_the_default_prompt_when_setup_has_none(
    client: httpx.AsyncClient, fake_llm: FakeLLM, app_config: ConfigModel
) -> None:
    session = await _create_session(client)

    await client.post(f"/communication/sessions/{session['id']}/analyze")

    assert "augmentative and alternative communication" in fake_llm.text_calls[0][0]


async def test_analysis_with_an_unsupported_provider_is_400(
    client: httpx.AsyncClient, fake_llm: FakeLLM, app_config: ConfigModel
) -> None:
    app_config.provider = "ollama"
    session = await _create_session(client)

    response = await client.post(f"/communication/sessions/{session['id']}/analyze")

    assert response.status_code == 400
    assert "openai" in response.json()["detail"]
    assert fake_llm.text_calls == []


async def test_analysis_empty_or_failing_llm_is_503(
    client: httpx.AsyncClient, fake_llm: FakeLLM, app_config: ConfigModel
) -> None:
    session = await _create_session(client)

    fake_llm.analysis = ""
    empty = await client.post(f"/communication/sessions/{session['id']}/analyze")
    fake_llm.error = ConnectionError("timeout")
    failing = await client.post(f"/communication/sessions/{session['id']}/analyze")

    assert empty.status_code == 503
    assert "empty analysis" in empty.json()["detail"]
    assert failing.status_code == 503
    assert "Check API keys" in failing.json()["detail"]
    detail = (await client.get(f"/communication/sessions/{session['id']}")).json()
    assert detail["ai_analysis_markdown"] is None


async def test_analysis_of_unknown_session_is_404(
    client: httpx.AsyncClient, fake_llm: FakeLLM, app_config: ConfigModel
) -> None:
    assert (await client.post("/communication/sessions/999/analyze")).status_code == 404
