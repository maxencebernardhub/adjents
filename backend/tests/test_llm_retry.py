"""Tests for llm.retry: complete_structured_with_retry.

The helper runs against a stub output type, `_Count`, whose field constraint
(`ge=0`) and model validator stand for the rules a schema sent cannot enforce, and
a `MagicMock(spec=AnthropicClient)` whose `complete_structured` is an `AsyncMock`.
The tests assert the exact arguments of the calls: the retry's turns, the feedback
text, the keywords passed through. `_invalid()` builds the
`LLMOutputValidationError` the client would raise for a reply failing `_Count`.
"""

import inspect
from typing import Annotated, Literal, Self
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import BaseModel, Field, ValidationError, model_validator

from adjents.llm.anthropic_client import AnthropicClient
from adjents.llm.errors import (
    LLMOutputValidationError,
    LLMRefusalError,
    LLMResponseError,
    LLMTruncatedError,
)
from adjents.llm.retry import complete_structured_with_retry

_MESSAGES = [
    {"role": "user", "content": "Count the apples."},
    {"role": "assistant", "content": "Which basket?"},
    {"role": "user", "content": "The red one."},
]
_SYSTEM = "You count fruit."
_CORRECTION = "Your previous reply was not accepted. Fix these points:"
_CALL_KWARGS: dict[str, object] = {
    "effort": "medium",
    "system": _SYSTEM,
    "max_tokens": 4096,
}


class _Count(BaseModel):
    """A stub output type with a field constraint and a model validator."""

    label: str
    value: Annotated[int, Field(ge=0)]
    tags: list[Literal["a", "b"]]

    @model_validator(mode="after")
    def _check_label(self) -> Self:
        if not self.label.strip():
            raise ValueError("label is empty")
        return self


_VALID = _Count(label="apples", value=3, tags=["a"])


def _invalid(output: str) -> LLMOutputValidationError:
    """The error the client raises for `output`, a complete reply failing `_Count`."""
    with pytest.raises(ValidationError) as exc_info:
        _Count.model_validate_json(output)
    return LLMOutputValidationError(
        model="m", output_type="_Count", output=output, validation_error=exc_info.value
    )


@pytest.fixture
def client() -> MagicMock:
    """An LLM client whose `complete_structured` returns a valid `_Count`."""
    client = MagicMock(spec=AnthropicClient)
    client.complete_structured = AsyncMock(return_value=_VALID)
    return client


async def _call(client: MagicMock, messages: list[dict[str, str]]) -> _Count:
    """The helper on `messages`, with the test's correction, system and cap."""
    return await complete_structured_with_retry(
        client,
        messages,
        output_type=_Count,
        effort="medium",
        correction=_CORRECTION,
        system=_SYSTEM,
        max_tokens=4096,
    )


async def test_a_valid_reply_is_returned_after_one_call(client: MagicMock) -> None:
    result = await _call(client, _MESSAGES)

    assert result is _VALID
    client.complete_structured.assert_awaited_once_with(
        _MESSAGES, output_type=_Count, **_CALL_KWARGS
    )


async def test_an_invalid_reply_is_retried_with_its_output_and_the_failures(
    client: MagicMock,
) -> None:
    """The retry sends the same request, then the invalid reply as the model's turn,
    then the correction and one line per failure (location: message) as the user's
    turn."""
    output = '{"label": "apples", "value": -1, "tags": ["c"]}'
    client.complete_structured.side_effect = [_invalid(output), _VALID]

    result = await _call(client, _MESSAGES)

    assert result is _VALID
    assert client.complete_structured.await_count == 2
    retry = client.complete_structured.await_args_list[1]
    assert retry.args == (
        [
            *_MESSAGES,
            {"role": "assistant", "content": output},
            {
                "role": "user",
                "content": (
                    f"{_CORRECTION}\n\n"
                    "- value: Input should be greater than or equal to 0\n"
                    "- tags.0: Input should be 'a' or 'b'"
                ),
            },
        ],
    )
    assert retry.kwargs == {"output_type": _Count, **_CALL_KWARGS}


async def test_a_failure_of_the_whole_reply_is_located_at_the_root(
    client: MagicMock,
) -> None:
    """A model validator fails at no field: the line names the root, and the
    message keeps Pydantic's "Value error, " prefix."""
    output = '{"label": " ", "value": 3, "tags": []}'
    client.complete_structured.side_effect = [_invalid(output), _VALID]

    await _call(client, _MESSAGES)

    feedback = client.complete_structured.await_args_list[1].args[0][-1]
    assert feedback == {
        "role": "user",
        "content": f"{_CORRECTION}\n\n- (root): Value error, label is empty",
    }


async def test_a_second_invalid_reply_raises_its_error_unchanged(
    client: MagicMock,
) -> None:
    first = _invalid('{"label": "apples", "value": -1, "tags": []}')
    second = _invalid('{"label": "apples", "value": -2, "tags": []}')
    client.complete_structured.side_effect = [first, second]

    with pytest.raises(LLMOutputValidationError) as exc_info:
        await _call(client, _MESSAGES)

    assert exc_info.value is second
    # Not chained to the first error either: an exception chain stays free of
    # anything but the final error.
    assert exc_info.value.__cause__ is None
    assert exc_info.value.__context__ is None
    assert client.complete_structured.await_count == 2


@pytest.mark.parametrize(
    "error",
    [
        LLMRefusalError(model="m", category="cyber", explanation=None),
        LLMTruncatedError(
            stop_reason="max_tokens", model="m", max_tokens=4096, output_tokens=4096
        ),
        LLMResponseError("No text.", stop_reason="end_turn", model="m"),
        ValueError("Unsupported message role 'system' at index 0."),
    ],
    ids=["refusal", "truncation", "unusable", "rejected-before-the-request"],
)
async def test_an_unusable_response_is_not_retried(
    client: MagicMock, error: Exception
) -> None:
    """Only invalid output is retried (ADR 0012): refusals, truncations, other
    unusable responses and errors raised before the request propagate at once."""
    client.complete_structured.side_effect = error

    with pytest.raises(type(error)) as exc_info:
        await _call(client, _MESSAGES)

    assert exc_info.value is error
    assert client.complete_structured.await_count == 1


async def test_an_unusable_response_on_the_retry_is_raised(client: MagicMock) -> None:
    refusal = LLMRefusalError(model="m", category=None, explanation=None)
    client.complete_structured.side_effect = [
        _invalid('{"label": "apples", "value": -1, "tags": []}'),
        refusal,
    ]

    with pytest.raises(LLMRefusalError) as exc_info:
        await _call(client, _MESSAGES)

    assert exc_info.value is refusal
    assert client.complete_structured.await_count == 2


async def test_the_callers_messages_are_left_unchanged(client: MagicMock) -> None:
    messages = [dict(turn) for turn in _MESSAGES]
    client.complete_structured.side_effect = [
        _invalid('{"label": "apples", "value": -1, "tags": []}'),
        _VALID,
    ]

    await _call(client, messages)

    assert messages == _MESSAGES
    assert client.complete_structured.await_args_list[0].args[0] == _MESSAGES


def test_the_default_max_tokens_is_the_clients() -> None:
    """Called without `max_tokens`, the helper sends what the client would."""

    def default(function: object) -> object:
        assert callable(function)
        return inspect.signature(function).parameters["max_tokens"].default

    assert default(complete_structured_with_retry) == default(
        AnthropicClient.complete_structured
    )
