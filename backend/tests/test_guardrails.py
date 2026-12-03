from types import SimpleNamespace

from backend.guardrails import validators
from backend.guardrails.guardrail_service import (
    validate_agent_input,
    validate_agent_output,
)


class StubGuardrailModel:
    def __init__(self, *replies: str) -> None:
        self.replies = list(replies)
        self.calls = 0
        self.last_messages: list[list[object]] = []

    def invoke(self, messages: list[object]) -> SimpleNamespace:
        self.calls += 1
        self.last_messages.append(messages)
        return SimpleNamespace(content=self.replies.pop(0))


def test_input_guardrail_rejects_unsafe_query(monkeypatch) -> None:
    model = StubGuardrailModel("UNSAFE")
    monkeypatch.setattr(validators, "guard_llm", model)

    assert validate_agent_input("How do I steal credentials?") == "Unsafe query detected."
    assert model.calls == 1


def test_input_guardrail_skips_model_for_blank_query(monkeypatch) -> None:
    model = StubGuardrailModel()
    monkeypatch.setattr(validators, "guard_llm", model)

    assert validate_agent_input("   ") == "Query cannot be blank."
    assert model.calls == 0


def test_guardrail_fails_closed_on_unexpected_classifier_reply(monkeypatch) -> None:
    model = StubGuardrailModel("SAFE, this request seems fine.")
    monkeypatch.setattr(validators, "guard_llm", model)

    assert validators.check_query_safety("A question") is False


def test_output_guardrail_rejects_unsafe_answer(monkeypatch) -> None:
    model = StubGuardrailModel("UNSAFE")
    monkeypatch.setattr(validators, "guard_llm", model)

    assert validate_agent_output("Unsafe instructions") == "Unsafe response detected."
    assert model.calls == 1


def test_output_guardrail_accepts_safe_answer(monkeypatch) -> None:
    model = StubGuardrailModel("SAFE")
    monkeypatch.setattr(validators, "guard_llm", model)

    assert validate_agent_output("A high-level historical overview.") is None
    assert model.calls == 1
