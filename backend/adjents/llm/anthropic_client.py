"""Async Anthropic client implementing the provider-neutral LLM call contract.

Every LLM call of the Generator interview, org generation, team setup and
reconfiguration goes through `AnthropicClient`. `complete()` returns the reply text;
`complete_structured()` returns the reply as a validated instance of a Pydantic model
(structured outputs), used by the Generator interview. Clients are obtained from
`LLMRouter`, which owns the choice of model (architecture rule 4).

Request side: `complete()` always streams (`messages.stream()`). A non-streaming
`messages.create()` is refused by the SDK when its expected duration
(`3600 × max_tokens / 128000` s) exceeds 10 minutes, i.e. above ~21,333
`max_tokens` — below what org generation needs once thinking shares the output
budget. Every request sends adaptive thinking with summarized display and an
explicit effort, so behavior never depends on per-model API defaults. The SDK is
called with typed arguments — the neutral messages are converted to `MessageParam`
— so `mypy --strict` checks every parameter value before a paid call.

Response side: `stop_reason` is checked before any text is read, because the SDK's
`get_final_text()` ignores it and would return truncated or partially refused
output as if complete. Only `text` blocks are returned; thinking summaries go to
the opt-in `adjents.llm.thinking` DEBUG logger. A structured reply is validated
only after that check, so a refused or truncated reply never surfaces as invalid
output.

Related ADRs: 0007 (always stream, amended), 0012 (provider-neutral LLM call
contract, amended for structured outputs).
"""

import logging

import anthropic
from anthropic.types import (
    Message,
    MessageParam,
    OutputConfigParam,
    TextBlock,
    ThinkingBlock,
)
from pydantic import BaseModel, ValidationError

from adjents.llm.errors import (
    LLMOutputValidationError,
    LLMRefusalError,
    LLMResponseError,
    LLMTruncatedError,
)
from adjents.llm.types import Effort

_log = logging.getLogger(__name__)
# Separate logger so reasoning summaries — which contain user business data — are
# enabled on purpose, never as a side effect of turning on DEBUG for the client.
_thinking_log = logging.getLogger("adjents.llm.thinking")

_TRUNCATION_STOP_REASONS = frozenset({"max_tokens", "model_context_window_exceeded"})


def _to_message_params(messages: list[dict[str, str]]) -> list[MessageParam]:
    """Convert the neutral conversation turns to the SDK's typed messages.

    The provider-neutral contract has two roles, `user` and `assistant`; the system
    prompt goes through `system`. The SDK also accepts a `system` role
    (instructions inserted mid-conversation, an Anthropic-specific feature): it is
    rejected here like any other role.

    Raises:
        ValueError: A role other than `user` or `assistant`. The message names the
            role and its position, never the content (user data).
    """
    params: list[MessageParam] = []
    for index, turn in enumerate(messages):
        role, content = turn["role"], turn["content"]
        # One branch per role: mypy narrows `role` to each literal, which a
        # membership test would not.
        if role == "user":
            params.append({"role": "user", "content": content})
        elif role == "assistant":
            params.append({"role": "assistant", "content": content})
        else:
            raise ValueError(f"Unsupported message role {role!r} at index {index}.")
    return params


class AnthropicClient:
    """Anthropic implementation of the LLM call contract (ADR 0012).

    Args:
        api_key: Anthropic API key.
        model: Model ID, chosen by `LLMRouter`.
    """

    def __init__(self, api_key: str, model: str) -> None:
        self._client = anthropic.AsyncAnthropic(api_key=api_key)
        self._model = model

    @property
    def model(self) -> str:
        """The model ID every request is sent to."""
        return self._model

    async def complete(
        self,
        messages: list[dict[str, str]],
        *,
        effort: Effort,
        system: str | None = None,
        max_tokens: int = 16000,
    ) -> str:
        """Send a conversation and return the model's reply text.

        Args:
            messages: Conversation turns (`role` + `content`), roles `user` or
                `assistant`, ending with a user turn — assistant prefill is
                rejected by current models.
            effort: Reasoning effort; required so no default applies silently.
            system: Optional system prompt.
            max_tokens: Output cap, thinking included. A guardrail on cost and
                latency, not a cost: billing is on generated tokens.

        Returns:
            The concatenated text blocks of a complete (`end_turn`) response.

        Raises:
            ValueError: A message role other than `user` or `assistant`, raised
                before any request is sent.
            LLMRefusalError: The model or a safety classifier declined.
            LLMTruncatedError: Output hit `max_tokens` or the context window.
            LLMResponseError: Any other unusable response (no text, unexpected
                stop reason).
        """
        return await self._request(
            messages,
            output_config={"effort": effort},
            system=system,
            max_tokens=max_tokens,
        )

    async def complete_structured[T: BaseModel](
        self,
        messages: list[dict[str, str]],
        *,
        output_type: type[T],
        effort: Effort,
        system: str | None = None,
        max_tokens: int = 16000,
    ) -> T:
        """Send a conversation and return the reply as a validated `output_type`.

        The reply is constrained to the JSON Schema of `output_type` (structured
        outputs), then validated by Pydantic once the stop reason is checked. The
        SDK moves the keywords the API does not enforce (`pattern`, `minimum`,
        `maximum`...) into the field descriptions, and custom validators never
        reach the schema: a reply that matches the schema can still fail
        validation. One call, no retry: retrying is the caller's policy.

        Args:
            messages: Conversation turns, as for `complete()`.
            output_type: Pydantic model the reply must validate against. Its
                docstring and field descriptions reach the LLM through the schema.
            effort: Reasoning effort, as for `complete()`.
            system: Optional system prompt.
            max_tokens: Output cap, thinking included, as for `complete()`.

        Returns:
            The reply, validated as an instance of `output_type`.

        Raises:
            ValueError: A message role other than `user` or `assistant`, or an
                output type whose JSON Schema cannot be sent (e.g. a `JsonValue`
                or `Any` field); raised before any request is sent.
            LLMRefusalError: The model or a safety classifier declined.
            LLMTruncatedError: Output hit `max_tokens` or the context window.
            LLMResponseError: Any other unusable response.
            LLMOutputValidationError: The complete reply does not validate
                against `output_type`.
        """
        # Not the SDK's `output_format` helper: it validates each text block as soon
        # as the block closes, before the stop reason arrives, so a refused or
        # truncated reply would surface as a validation error.
        schema = anthropic.transform_schema(output_type)
        text = await self._request(
            messages,
            output_config={
                "effort": effort,
                "format": {"type": "json_schema", "schema": schema},
            },
            system=system,
            max_tokens=max_tokens,
        )
        try:
            return output_type.model_validate_json(text)
        except ValidationError as exc:
            error = LLMOutputValidationError(
                model=self._model,
                output_type=output_type.__name__,
                output=text,
                validation_error=exc,
            )
        # Raised outside the `except` block: the Pydantic error, whose text can
        # quote the output, is then neither chained nor kept as the context.
        _log.warning("Invalid LLM output (model=%s): %s", self._model, error)
        raise error

    async def _request(
        self,
        messages: list[dict[str, str]],
        *,
        output_config: OutputConfigParam,
        system: str | None,
        max_tokens: int,
    ) -> str:
        """Stream one request and return the text of a complete response.

        The single request path of every public method: they differ only in
        `output_config`, which always carries the effort.
        """
        async with self._client.messages.stream(
            model=self._model,
            messages=_to_message_params(messages),
            max_tokens=max_tokens,
            thinking={"type": "adaptive", "display": "summarized"},
            output_config=output_config,
            # `omit` leaves the key out of the request body entirely.
            system=system if system is not None else anthropic.omit,
        ) as stream:
            message = await stream.get_final_message()
        return self._extract_text(message, max_tokens)

    def _extract_text(self, message: Message, max_tokens: int) -> str:
        """Validate the stop reason, then return the reply text."""
        stop_reason = message.stop_reason
        output_tokens = message.usage.output_tokens
        _log.debug(
            "model=%s stop_reason=%s output_tokens=%d",
            message.model,
            stop_reason,
            output_tokens,
        )
        for block in message.content:
            if isinstance(block, ThinkingBlock) and block.thinking:
                _thinking_log.debug(
                    "model=%s thinking summary:\n%s", message.model, block.thinking
                )

        if stop_reason == "refusal":
            details = message.stop_details
            category = details.category if details else None
            _log.warning(
                "LLM refusal: model=%s category=%s output_tokens=%d",
                message.model,
                category,
                output_tokens,
            )
            raise LLMRefusalError(
                model=message.model,
                category=category,
                explanation=details.explanation if details else None,
            )
        if stop_reason in _TRUNCATION_STOP_REASONS:
            _log.warning(
                "LLM output truncated: model=%s stop_reason=%s output_tokens=%d "
                "max_tokens=%d",
                message.model,
                stop_reason,
                output_tokens,
                max_tokens,
            )
            raise LLMTruncatedError(
                stop_reason=str(stop_reason),
                model=message.model,
                max_tokens=max_tokens,
                output_tokens=output_tokens,
            )
        # We send no tools and no stop sequences: any other stop reason means the
        # response cannot be trusted to be complete.
        if stop_reason != "end_turn":
            raise LLMResponseError(
                f"Unexpected stop_reason {stop_reason!r}.",
                stop_reason=stop_reason,
                model=message.model,
            )
        text = "".join(
            block.text for block in message.content if isinstance(block, TextBlock)
        )
        if not text:
            raise LLMResponseError(
                "LLM response contained no text.",
                stop_reason=stop_reason,
                model=message.model,
            )
        return text
