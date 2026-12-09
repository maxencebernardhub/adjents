"""One retry with feedback for structured LLM output that fails validation.

`complete_structured()` makes one call and never retries (ADR 0012): retrying is
each caller's policy. This helper is that policy for the callers that opt into it.
When a complete reply fails validation (`LLMOutputValidationError`), it asks once
more, showing the model its invalid reply and what failed; a second invalid reply
raises its error unchanged. Refused, truncated or otherwise unusable responses
(`LLMResponseError`) and errors raised before the request are never retried.

The helper holds no prompt text: the correction is task text, loaded from a prompt
file by the caller and passed in. The helper appends the failures to it as data, one
line per failure: its location and Pydantic's message, without the input value.
Nothing it adds to the conversation is returned or stored.

Place in the flow: called by an orchestrator in place of
`client.complete_structured()`; today by the Generator interview
(`generator/interview.py`), for its turns and its business context extraction.

Entry point: `complete_structured_with_retry()`.

Related ADRs: 0012 (provider-neutral LLM call contract, amended for structured
outputs and the retry of invalid output).
"""

from pydantic import BaseModel

from adjents.llm.anthropic_client import AnthropicClient
from adjents.llm.errors import LLMOutputValidationError, error_location
from adjents.llm.types import Effort


async def complete_structured_with_retry[T: BaseModel](
    client: AnthropicClient,
    messages: list[dict[str, str]],
    *,
    output_type: type[T],
    effort: Effort,
    correction: str,
    system: str | None = None,
    max_tokens: int = 16000,
) -> T:
    """Call `client.complete_structured()`, retrying once on invalid output.

    The retry sends `messages`, then the invalid reply as an `assistant` turn, then
    a `user` turn holding `correction` and the list of failures.

    Args:
        client: The LLM client.
        messages: Conversation turns, as for `complete_structured()`; not modified.
        output_type: Pydantic model the reply must validate against.
        effort: Reasoning effort, as for `complete_structured()`.
        correction: Prompt text placed before the list of failures in the retry's
            `user` turn.
        system: Optional system prompt, sent with both attempts.
        max_tokens: Output cap of each attempt, as for `complete_structured()`.

    Returns:
        The first reply that validates, as an instance of `output_type`.

    Raises:
        LLMOutputValidationError: The second reply fails validation too; raised as
            the client raised it.
        LLMResponseError: A refused, truncated or otherwise unusable response, at
            either attempt; never retried.
        ValueError: Raised by the client before any request (a message role, an
            output type whose schema cannot be sent); never retried.
    """
    try:
        return await client.complete_structured(
            messages,
            output_type=output_type,
            effort=effort,
            system=system,
            max_tokens=max_tokens,
        )
    except LLMOutputValidationError as exc:
        invalid = exc
    # Retried outside the `except` block, so a second invalid reply is raised
    # without the first error as its context.
    retry = [
        *messages,
        {"role": "assistant", "content": invalid.output},
        {"role": "user", "content": _feedback(correction, invalid)},
    ]
    return await client.complete_structured(
        retry,
        output_type=output_type,
        effort=effort,
        system=system,
        max_tokens=max_tokens,
    )


def _feedback(correction: str, error: LLMOutputValidationError) -> str:
    """The correction, a blank line, then one `- location: message` line per failure."""
    failures = "\n".join(
        f"- {error_location(detail['loc'])}: {detail['msg']}" for detail in error.errors
    )
    return f"{correction}\n\n{failures}"
