"""LLMService.generate_choices with a fake chat model: output, fallback, and no personal data leaks."""
from __future__ import annotations

import logging
from typing import Any

import pytest
from langchain_core.runnables import RunnableLambda

from app.chains.choices_chain import ChoicesOutput
from app.services.llm import LLMService

NOTES = "Private medical note: seizures at night"


class FakeChatModel:
    """Stands in for ChatOpenAI / ChatAnthropic: returns fixed structured choices."""

    def __init__(self) -> None:
        self.structured_kwargs: list[dict[str, Any]] = []
        self.received: list[Any] = []
        self.error: Exception | None = None

    def with_structured_output(self, schema: type, **kwargs: Any) -> RunnableLambda:
        assert schema is ChoicesOutput
        self.structured_kwargs.append(kwargs)

        def answer(messages: Any) -> ChoicesOutput:
            self.received.append(messages)
            if self.error:
                raise self.error
            return ChoicesOutput(
                choices=[
                    {"text": "Later", "probability": 0.1},
                    {"text": "Now", "probability": 0.7},
                    {"text": "Maybe", "probability": 0.2},
                ]
            )

        return RunnableLambda(answer)


@pytest.fixture
def chat_model(monkeypatch: pytest.MonkeyPatch) -> FakeChatModel:
    model = FakeChatModel()
    monkeypatch.setattr(LLMService, "_create_llm", lambda self: model)
    return model


async def _generate(service: LLMService) -> list[dict[str, Any]]:
    return await service.generate_choices(
        system_prompt="SYSTEM",
        conversation_history=[{"role": "caregiver", "content": "Do you want to go out?"}],
        user_notes=NOTES,
        caregiver_description="Father",
        current_text="I",
    )


async def test_choices_are_sorted_by_probability(chat_model: FakeChatModel) -> None:
    choices = await _generate(LLMService(provider="openai", model="m"))

    assert [c["text"] for c in choices] == ["Now", "Maybe", "Later"]


async def test_the_context_reaches_the_model(chat_model: FakeChatModel) -> None:
    await _generate(LLMService(provider="openai", model="m"))

    [messages] = chat_model.received
    system = messages[0].content
    assert system.startswith("SYSTEM")
    assert NOTES in system and "Father" in system and "Current text being composed: I" in system
    assert "Do you want to go out?" in messages[1].content


async def test_nothing_is_printed_and_no_personal_data_is_logged(
    chat_model: FakeChatModel, capsys: pytest.CaptureFixture[str], caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.DEBUG):
        await _generate(LLMService(provider="openai", model="m"))

    assert capsys.readouterr().out == ""
    assert NOTES not in caplog.text
    assert "Do you want to go out?" not in caplog.text


async def test_openrouter_uses_tool_calling(chat_model: FakeChatModel) -> None:
    await _generate(LLMService(provider="openrouter", model="vendor/model"))
    await _generate(LLMService(provider="anthropic", model="m"))

    assert chat_model.structured_kwargs == [{"method": "function_calling"}, {}]


async def test_model_failure_returns_the_fallback_choices(chat_model: FakeChatModel) -> None:
    chat_model.error = ValueError("invalid structured output")  # not retried

    choices = await _generate(LLMService(provider="openai", model="m"))

    assert [c["text"] for c in choices] == ["Yes", "No", "More", "Done"]
