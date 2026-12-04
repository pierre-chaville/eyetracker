"""Tests for SuggestionsService: prompt building, LLM call, fallback and session-step persistence.

The LLM is faked (`fake_llm`) and config.json replaced (`app_config`): no network, no file read.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CommunicationSession, SessionStep
from app.schemas import ChoicesRequest
from app.schemas.config import ConfigModel
from app.services.suggestions import SuggestionsService
from tests.conftest import FakeLLM

FALLBACK_TEXTS = ["Yes", "No", "More", "Done"]


async def _steps(db: AsyncSession) -> list[SessionStep]:
    db.expire_all()
    return list((await db.execute(select(SessionStep).order_by(SessionStep.id))).scalars().all())


async def _make_session(db: AsyncSession) -> int:
    """Create a session and return its id (objects expire when the tests re-read the db)."""
    session = CommunicationSession()
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return session.id


# --- Context and prompt ---------------------------------------------------------------------


async def test_communication_mode_sends_the_full_context_to_the_llm(
    db: AsyncSession,
    fake_llm: FakeLLM,
    app_config: ConfigModel,
    make_user: Callable[..., Any],
    make_caregiver: Callable[..., Any],
) -> None:
    user = await make_user(notes="Loves music; tires quickly")
    caregiver = await make_caregiver(description="Mother, speaks French")
    history = [{"role": "caregiver", "content": "Do you want to drink?"}]

    items = await SuggestionsService(db).generate(
        ChoicesRequest(
            user_id=user.id,
            caregiver_id=caregiver.id,
            conversation_history=history,
            current_text="I",
        ),
        "communication",
    )

    assert fake_llm.created_with == [{"provider": "openai", "model": "test-model", "temperature": 0.2}]
    call = fake_llm.choice_calls[0]
    assert call["system_prompt"] == "COMMUNICATE PROMPT"
    assert call["user_notes"] == "Loves music; tires quickly"
    assert call["caregiver_description"] == "Mother, speaks French"
    assert call["conversation_history"] == history
    assert call["current_text"] == "I"
    assert [i["text"] for i in items] == ["I want water", "I am tired", "Play"]
    assert items[0] == {"text": "I want water", "probability": 0.6, "arasaac_keywords": ["water", "drink"]}


async def test_unknown_user_and_caregiver_are_ignored(
    db: AsyncSession, fake_llm: FakeLLM, app_config: ConfigModel
) -> None:
    await SuggestionsService(db).generate(
        ChoicesRequest(user_id=999, caregiver_id=999), "communication"
    )

    call = fake_llm.choice_calls[0]
    assert call["user_notes"] is None
    assert call["caregiver_description"] is None
    assert call["conversation_history"] == []
    assert call["current_text"] == ""


async def test_default_prompts_when_the_setup_prompts_are_empty(
    db: AsyncSession, fake_llm: FakeLLM, app_config: ConfigModel
) -> None:
    app_config.communicate_prompt = ""
    app_config.keyboard_prompt = ""
    service = SuggestionsService(db)

    await service.generate(ChoicesRequest(), "communication")
    await service.generate(ChoicesRequest(), "keyboard")

    assert "Suggest 2-8 short phrases" in fake_llm.choice_calls[0]["system_prompt"]
    assert "suggests words for text input" in fake_llm.choice_calls[1]["system_prompt"]


async def test_choice_count_is_imposed_in_the_prompt_and_extra_choices_are_dropped(
    db: AsyncSession, fake_llm: FakeLLM, app_config: ConfigModel
) -> None:
    items = await SuggestionsService(db).generate(ChoicesRequest(choice_count=2), "communication")

    prompt = fake_llm.choice_calls[0]["system_prompt"]
    assert prompt.startswith("COMMUNICATE PROMPT")
    assert "exactly 2 cells" in prompt
    assert "two most likely opposite" in prompt  # specific hint for 2 cells
    assert [i["text"] for i in items] == ["I want water", "I am tired"]  # most likely kept


async def test_no_two_cell_hint_for_larger_grids(
    db: AsyncSession, fake_llm: FakeLLM, app_config: ConfigModel
) -> None:
    items = await SuggestionsService(db).generate(ChoicesRequest(choice_count=8), "communication")

    prompt = fake_llm.choice_calls[0]["system_prompt"]
    assert "exactly 8 cells" in prompt
    assert "two most likely opposite" not in prompt
    assert len(items) == 3  # fewer than 8 returned: nothing invented


async def test_aac_mode_asks_for_pictogram_keywords(
    db: AsyncSession, fake_llm: FakeLLM, app_config: ConfigModel
) -> None:
    service = SuggestionsService(db)

    await service.generate(ChoicesRequest(), "communication", aac_mode=True)
    await service.generate(ChoicesRequest(), "communication", aac_mode=False)

    assert "arasaac_keywords" in fake_llm.choice_calls[0]["system_prompt"]
    assert "arasaac_keywords" not in fake_llm.choice_calls[1]["system_prompt"]


async def test_keyboard_mode_uses_the_keyboard_prompt_and_ignores_choice_count(
    db: AsyncSession, fake_llm: FakeLLM, app_config: ConfigModel
) -> None:
    items = await SuggestionsService(db).generate(ChoicesRequest(choice_count=2), "keyboard")

    prompt = fake_llm.choice_calls[0]["system_prompt"]
    assert prompt == "KEYBOARD PROMPT"
    assert len(items) == 3


async def test_keyboard_mode_sends_the_typed_letter_tokens_as_is(
    db: AsyncSession, fake_llm: FakeLLM, app_config: ConfigModel
) -> None:
    """The keyboard sends letters as "<B><O>"; they reach the LLM unchanged."""
    await SuggestionsService(db).generate(ChoicesRequest(current_text="Hello <B><O>"), "keyboard")

    assert fake_llm.choice_calls[0]["current_text"] == "Hello <B><O>"


# --- Fallback when the LLM fails ------------------------------------------------------------


async def test_llm_failure_returns_the_fallback_choices(
    db: AsyncSession, fake_llm: FakeLLM, app_config: ConfigModel
) -> None:
    fake_llm.error = RuntimeError("provider down")

    items = await SuggestionsService(db).generate(ChoicesRequest(), "communication")

    assert [i["text"] for i in items] == FALLBACK_TEXTS


async def test_fallback_is_cut_to_the_grid_size_in_communication_mode_only(
    db: AsyncSession, fake_llm: FakeLLM, app_config: ConfigModel
) -> None:
    fake_llm.error = RuntimeError("provider down")
    service = SuggestionsService(db)

    communication = await service.generate(ChoicesRequest(choice_count=2), "communication")
    keyboard = await service.generate(ChoicesRequest(choice_count=2), "keyboard")

    assert [i["text"] for i in communication] == ["Yes", "No"]
    assert [i["text"] for i in keyboard] == FALLBACK_TEXTS


async def test_config_failure_also_returns_the_fallback(
    db: AsyncSession, fake_llm: FakeLLM, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken_config() -> ConfigModel:
        raise OSError("config.json unreadable")

    monkeypatch.setattr("app.services.suggestions.load_config", broken_config)

    items = await SuggestionsService(db).generate(ChoicesRequest(), "communication")

    assert [i["text"] for i in items] == FALLBACK_TEXTS
    assert fake_llm.choice_calls == []


async def test_fallback_choices_are_not_recorded_as_a_session_step(
    db: AsyncSession, fake_llm: FakeLLM, app_config: ConfigModel
) -> None:
    """Consequence: a later selection of a fallback choice finds no step to update."""
    session_id = await _make_session(db)
    fake_llm.error = RuntimeError("provider down")

    await SuggestionsService(db).generate(
        ChoicesRequest(session_id=session_id, step_number=1), "communication"
    )

    assert await _steps(db) == []


# --- Session steps ----------------------------------------------------------------------------


async def test_choices_are_recorded_as_a_session_step(
    db: AsyncSession, fake_llm: FakeLLM, app_config: ConfigModel
) -> None:
    session_id = await _make_session(db)

    await SuggestionsService(db).generate(
        ChoicesRequest(
            session_id=session_id,
            step_number=3,
            conversation_history=[
                {"role": "caregiver", "content": "Hello"},
                {"role": "caregiver", "content": "Are you hungry?"},
            ],
        ),
        "communication",
    )

    [step] = await _steps(db)
    assert step.session_id == session_id
    assert step.step_number == 3
    assert step.message_role == "caregiver"
    assert step.message_content == "Are you hungry?"  # last message only
    assert step.selected_choice_text is None
    assert step.choices_json == [  # pictogram keywords are not stored
        {"text": "I want water", "probability": 0.6},
        {"text": "I am tired", "probability": 0.3},
        {"text": "Play", "probability": 0.2},
    ]


@pytest.mark.parametrize(
    ("role", "stored"),
    [
        ("user", "user"),
        ("caregiver", "caregiver"),
        ("Caregiver", "caregiver"),
        ("assistant", "user"),
        ("human", "user"),
        ("system", None),
        ("", None),
    ],
)
async def test_message_roles_are_normalised(
    db: AsyncSession, fake_llm: FakeLLM, app_config: ConfigModel, role: str, stored: str | None
) -> None:
    session_id = await _make_session(db)

    await SuggestionsService(db).generate(
        ChoicesRequest(
            session_id=session_id,
            step_number=1,
            conversation_history=[{"role": role, "content": "x"}],
        ),
        "communication",
    )

    [step] = await _steps(db)
    assert step.message_role == stored


async def test_step_without_conversation_has_no_message(
    db: AsyncSession, fake_llm: FakeLLM, app_config: ConfigModel
) -> None:
    session_id = await _make_session(db)

    await SuggestionsService(db).generate(
        ChoicesRequest(session_id=session_id, step_number=1), "communication"
    )

    [step] = await _steps(db)
    assert step.message_role is None
    assert step.message_content is None


async def test_nothing_is_recorded_without_both_session_and_step_number(
    db: AsyncSession, fake_llm: FakeLLM, app_config: ConfigModel
) -> None:
    session_id = await _make_session(db)
    service = SuggestionsService(db)

    await service.generate(ChoicesRequest(session_id=session_id), "communication")
    await service.generate(ChoicesRequest(step_number=1), "communication")

    assert await _steps(db) == []


async def test_recording_a_step_updates_the_session_timestamp(
    db: AsyncSession, fake_llm: FakeLLM, app_config: ConfigModel
) -> None:
    session_id = await _make_session(db)
    before = (await db.get(CommunicationSession, session_id)).updated_at

    await SuggestionsService(db).generate(
        ChoicesRequest(session_id=session_id, step_number=1), "communication"
    )

    db.expire_all()
    refreshed = await db.get(CommunicationSession, session_id)
    assert refreshed is not None and refreshed.updated_at > before
