"""Tests for llm.errors: provider-neutral LLM response errors (ADR 0012)."""

from typing import Annotated

import pytest
from pydantic import AfterValidator, BaseModel, Field, ValidationError

from adjents.llm.errors import (
    LLMOutputValidationError,
    LLMRefusalError,
    LLMResponseError,
    LLMTruncatedError,
)

_MODEL = "claude-opus-5-5"


def test_response_error_keeps_stop_reason_and_model() -> None:
    err = LLMResponseError("no text", stop_reason="end_turn", model=_MODEL)
    assert str(err) == "no text"
    assert err.stop_reason == "end_turn"
    assert err.model == _MODEL


def test_response_error_is_not_a_value_error() -> None:
    """An unrelated `except ValueError` must not swallow an unusable response."""
    assert not issubclass(LLMResponseError, ValueError)


def test_refusal_error_is_a_response_error() -> None:
    err = LLMRefusalError(model=_MODEL, category="cyber", explanation="Declined.")
    assert isinstance(err, LLMResponseError)
    assert err.stop_reason == "refusal"
    assert err.category == "cyber"
    assert err.explanation == "Declined."


def test_refusal_error_accepts_unknown_category() -> None:
    err = LLMRefusalError(model=_MODEL, category=None, explanation=None)
    assert err.category is None
    assert "unspecified" in str(err)


def test_truncated_error_keeps_limits() -> None:
    err = LLMTruncatedError(
        stop_reason="max_tokens", model=_MODEL, max_tokens=16000, output_tokens=16000
    )
    assert isinstance(err, LLMResponseError)
    assert err.stop_reason == "max_tokens"
    assert err.max_tokens == 16000
    assert err.output_tokens == 16000
    assert "max_tokens" in str(err)


# --- Invalid structured output ---


def _echo_rejected(value: str) -> str:
    """A custom validator whose message quotes the value, as user code may do."""
    raise ValueError(f"rejected {value!r}")


class _Agent(BaseModel):
    """No `hide_input_in_errors`: the error must not depend on the model's config."""

    name: Annotated[str, AfterValidator(_echo_rejected)]
    level: Annotated[int, Field(ge=0)]


class _Draft(BaseModel):
    agents: list[_Agent]


def _validation_error(output: str) -> ValidationError:
    with pytest.raises(ValidationError) as exc_info:
        _Draft.model_validate_json(output)
    return exc_info.value


_INVALID_OUTPUT = '{"agents": [{"name": "Acme secret plan", "level": -1}]}'


def _output_error(output: str = _INVALID_OUTPUT) -> LLMOutputValidationError:
    return LLMOutputValidationError(
        model=_MODEL,
        output_type="_Draft",
        output=output,
        validation_error=_validation_error(output),
    )


def test_output_validation_error_keeps_model_type_and_output() -> None:
    err = _output_error()
    assert err.model == _MODEL
    assert err.output_type == "_Draft"
    assert err.output == _INVALID_OUTPUT


def test_output_validation_error_keeps_error_details_without_input() -> None:
    """Locations, messages and types, for a retry that tells the model what failed;
    no input value, URL or context."""
    err = _output_error()
    assert [(e["loc"], e["type"]) for e in err.errors] == [
        (("agents", 0, "name"), "value_error"),
        (("agents", 0, "level"), "greater_than_equal"),
    ]
    for detail in err.errors:
        assert "msg" in detail
        assert detail.keys() <= {"loc", "msg", "type"}


def test_output_validation_error_is_neither_response_error_nor_value_error() -> None:
    """Invalid output, which retry loops catch; not an unusable response, which they
    never retry. Not a `ValueError`, like `LLMResponseError`."""
    assert not issubclass(LLMOutputValidationError, LLMResponseError)
    assert not issubclass(LLMOutputValidationError, ValueError)


def test_output_validation_error_message_names_type_count_and_locations() -> None:
    assert str(_output_error()) == (
        "LLM output does not validate against _Draft: 2 errors "
        "(agents.0.name: value_error; agents.0.level: greater_than_equal)."
    )


def test_output_validation_error_message_on_unparsable_output() -> None:
    """Invalid JSON fails at the root: one error, no field location."""
    assert str(_output_error("Sure, here")) == (
        "LLM output does not validate against _Draft: 1 error ((root): json_invalid)."
    )


def test_output_validation_error_holds_no_value_in_message_or_repr() -> None:
    """The output and a custom validator's message may quote user data."""
    err = _output_error()
    for text in (str(err), repr(err)):
        assert "Acme secret plan" not in text
        assert "-1" not in text
