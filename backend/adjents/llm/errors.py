"""Provider-neutral errors for LLM responses that cannot be used.

Raised by LLM clients when the call succeeded at the HTTP level but the response is
unusable: declined, cut off at a limit, empty or stopped for an unexpected reason.
Callers neither retry nor wrap them: retries cover invalid output only. The loops of
org generation, team setup and reconfiguration retry JSON that does not parse (org
generation also a wrong schema or structure) and call the client outside their
`try`; `complete_structured_with_retry()`, used by the Generator interview, catches
`LLMOutputValidationError` only. These errors propagate to the caller's caller —
today the smoke scripts, later the API layer, which maps refusals and truncations to
distinct outcomes. Transport errors (rate limits, 5xx, network) are not covered
here: they are still raised by the provider SDK (mapping planned in step 10).

Invalid output has its own error when a client validates the response against an
expected output type: `LLMOutputValidationError`, for a complete response whose
content fails validation. It stays outside the `LLMResponseError` family, so a
retry loop can catch it without catching refusals or truncations, as
`complete_structured_with_retry()` (`llm/retry.py`) does.

Entry points: `LLMResponseError`, the base class callers catch to handle every
unusable response at once, and its two subclasses `LLMRefusalError` and
`LLMTruncatedError`, to handle one case; `LLMOutputValidationError` for output that
fails validation; `error_location()`, the form of a failing location in that error's
message and in the retry feedback.

Related ADRs: 0012 (provider-neutral LLM call contract, amended for structured
outputs and the retry of invalid output).
"""

from pydantic import ValidationError


class LLMResponseError(Exception):
    """The LLM call succeeded but its response is unusable.

    Deliberately not a `ValueError`: an unrelated `except ValueError` must not
    swallow it.

    Attributes:
        stop_reason: Why generation stopped, as reported by the provider.
        model: The model that produced the response.
    """

    def __init__(self, message: str, *, stop_reason: str | None, model: str) -> None:
        super().__init__(message)
        self.stop_reason = stop_reason
        self.model = model


class LLMRefusalError(LLMResponseError):
    """The model or a provider safety classifier declined the request.

    Any partial output is discarded, never returned.

    Attributes:
        category: Provider policy category (e.g. "cyber"), or None when unknown.
        explanation: Provider explanation, or None. Not guaranteed to be stable.
    """

    def __init__(
        self, *, model: str, category: str | None, explanation: str | None
    ) -> None:
        super().__init__(
            f"LLM request declined (category: {category or 'unspecified'}).",
            stop_reason="refusal",
            model=model,
        )
        self.category = category
        self.explanation = explanation


class LLMTruncatedError(LLMResponseError):
    """Output stopped at a limit (output token cap or context window).

    Usually a configuration issue (`max_tokens` too low for the effort level), not a
    transient one.

    Attributes:
        max_tokens: The output token cap sent with the request.
        output_tokens: Output tokens actually generated, thinking included.
    """

    def __init__(
        self, *, stop_reason: str, model: str, max_tokens: int, output_tokens: int
    ) -> None:
        super().__init__(
            f"LLM output truncated ({stop_reason}) after {output_tokens} output "
            f"tokens (max_tokens={max_tokens}).",
            stop_reason=stop_reason,
            model=model,
        )
        self.max_tokens = max_tokens
        self.output_tokens = output_tokens


class LLMOutputValidationError(Exception):
    """A complete LLM response does not validate against the expected output type.

    Invalid output, not an unusable response: the provider reported a complete
    response, but its content fails the output type's validation — a constraint the
    provider does not enforce, or a custom validator. Unlike `LLMResponseError`, a
    caller's retry loop may catch it and ask again, showing the model `output` and
    `errors`. Deliberately not a `ValueError`, like `LLMResponseError`.

    Built from the Pydantic `ValidationError`, whose text can quote the output: only
    its error details are kept, without input values. The message names the output
    type, the failing locations and the error types, never a value — `output` and
    the `msg` of a custom validator may hold user data.

    Attributes:
        model: The model that produced the response.
        output_type: Name of the Pydantic model the output was validated against.
        output: The raw output text.
        errors: Pydantic error details (`loc`, `msg`, `type`) without input, URL or
            context.
    """

    def __init__(
        self,
        *,
        model: str,
        output_type: str,
        output: str,
        validation_error: ValidationError,
    ) -> None:
        errors = validation_error.errors(
            include_input=False, include_url=False, include_context=False
        )
        failures = "; ".join(
            f"{error_location(error['loc'])}: {error['type']}" for error in errors
        )
        count = f"{len(errors)} error{'' if len(errors) == 1 else 's'}"
        super().__init__(
            f"LLM output does not validate against {output_type}: {count} ({failures})."
        )
        self.model = model
        self.output_type = output_type
        self.output = output
        self.errors = errors


def error_location(loc: tuple[int | str, ...]) -> str:
    """Dotted path of a Pydantic error location; `(root)` for the whole output.

    Shared by the error message above and the retry feedback (`llm/retry.py`), so
    the model and the logs name a failure the same way.
    """
    return ".".join(str(part) for part in loc) or "(root)"
