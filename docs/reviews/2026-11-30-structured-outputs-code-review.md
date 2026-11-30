# Code Review — Structured outputs (step 4b)

**Date**: 2026-11-30
**Branch**: `feat/structured-outputs` (HEAD `f2aebb4`, base `c000e25`)
**Reviewer**: main session, inline (no subagent in this step, decided in 4b.1)
**Static analysis**: `ruff` ✅ | `mypy --strict` ✅ | 614 tests ✅
**Verdict**: ✅ Approved with minor fixes — 6 findings (0 🟠, 6 🟢), each checked in
the code or by a probe; routing decided with the user

---

## Scope and method

The branch diff `c000e25..HEAD`, code and docs: `llm/anthropic_client.py`
(`complete_structured()`, `_request()`), `llm/errors.py`
(`LLMOutputValidationError`), `llm/types.py` (docstring), `agents/models.py`
(`VisualCharacter`), their tests (`test_llm_anthropic.py`, `test_llm_errors.py`,
`test_models_agents.py`), ADR 0012 (amendment) and ARCHITECTURE §2 / §3. Each source
file was read in full, not only its diff.

Checked against: ADR 0012 and its amendment, ADR 0007, `.claude/CLAUDE.md`
(conventions, file sizes, "log counters, never content"), and the `anthropic` 2.1.0
sources for SDK behavior. Every finding below was confirmed in the code or by a probe
(scripts outside the repository).

## Findings

### F73 — Invalid structured output is not logged (🟢 · observability)

`_extract_text` logs refusals and truncations at WARNING (model, stop reason, token
counts — never content, ADR 0012 §4). `complete_structured()` raises
`LLMOutputValidationError` without any log line: an invalid reply is visible only if
the caller logs it. Callers retry invalid output, so these failures will be the most
frequent unusable outcome once steps 6–8 adopt the method, and the only signal to
calibrate output models and prompts.

Proposed fix: a WARNING on the client logger with the model, the output type, the
error count and the `loc: type` list — the exception message, which holds no value.

### F74 — The suppressed `ValidationError` stays reachable through `__context__` (🟢 · security, hardening)

`raise LLMOutputValidationError(...) from None` sets `__cause__ = None` and
`__suppress_context__ = True`, so a logged traceback omits the Pydantic error
(probe: `logger.exception` output holds no input value). But `__context__` still
references the `ValidationError`, whose text quotes the output when the output model
lacks `hide_input_in_errors` (probe: the input value is in `str(err.__context__)`).
Any tool that walks `__context__` without honoring `__suppress_context__` would
expose it.

Proposed fix: build the error inside the `except` block and raise it after the block,
so no context is attached; test `err.__context__ is None`.

### F75 — `LLMOutputValidationError.model` comes from the client, not from the response (🟢 · consistency)

The other errors take `message.model` (the model that answered); the new error takes
`self._model` (the model requested), because `_request()` returns only the text. The
two are equal today. They can differ once a fallback answers with another model
(server-side fallbacks or router fallbacks, step 10).

Proposed routing: step 10 (fallback policy), where `_request()` may need to return
the response's model anyway.

### F76 — No transport test with a thinking block before the structured text (🟢 · test coverage)

The step 4b real-API control probe returned `['thinking', 'text']` for a structured
reply. The transport tests of `complete_structured()` only send a text block; the
skipping of thinking blocks is covered by the `complete()` tests (above the SDK)
through the shared `_extract_text`, not for the structured path at the transport
level.

Proposed fix: one transport test whose stream holds a thinking block, then the JSON
text block, and returns the validated instance.

### F77 — `anthropic_client.py` is at 288 lines (🟢 · maintainability)

Below the 300-line review trigger, with one responsibility (the Anthropic
implementation of the contract). Step 10.2 adds the mapping of SDK errors and the
`LLMClient` protocol, which will push it past 300.

Proposed routing: decide the split in step 10.2 (e.g. response checks in their own
module); no change now.

### F78 — An unsendable output type fails with the SDK's generic message (🟢 · developer experience)

`transform_schema` raises `ValueError("Schema must have a 'type', 'anyOf', 'oneOf',
or 'allOf' field.")` for a `JsonValue` or `Any` field, without naming the field or
the output type (probe on both). It happens on the first call with a new output
type, before any request, and the docstring names the cause.

Proposed routing: accept; revisit if an adopting step (6.3, 7.3, 8.5b) hits it.

## Checked, no finding

- `exc.errors()` called by mistake on `LLMOutputValidationError` (an attribute, unlike
  Pydantic's method): `mypy --strict` rejects it (`"list[ErrorDetails]" not
  callable`, probe).
- `transform_schema` works on copies (`{**json_schema}` at each level): Pydantic's
  schema is not mutated; recomputing it on each call is negligible next to the LLM
  call.
- Error locations cannot carry dictionary keys from the output: a `dict` field only
  accepts `{}` in a structured-output schema, and `JsonValue` / `Any` fields are
  rejected before the request.
- The unknown-role `ValueError` and the unsendable-type `ValueError` are both raised
  before any request (tests).
- ADR 0012 amendment and ARCHITECTURE §2 / §3 re-read against the code: consistent.

## Verification and routing

| # | Status | Verification | Sev. | Routing (decided 2026-11-30) |
| --- | --- | --- | --- | --- |
| F73 | ✅ Confirmed | Code: no log call on the `ValidationError` path | 🟢 | **Fixed** in 4b (`3d59ef9`): WARNING with the model and the error message (output type, failing locations), never a value; ADR 0012 amendment completed |
| F74 | ✅ Confirmed | Probe: `__context__` is the `ValidationError`, its text holds the input; logged traceback does not | 🟢 | **Fixed** in 4b (`3d59ef9`): error raised after the `except` block; test `__context__ is None` |
| F75 | ✅ Confirmed | Code: `self._model` vs `message.model` in `_extract_text` | 🟢 | **Step 10.1** (fallback policy) |
| F76 | ✅ Confirmed | Tests: no thinking event in the structured transport tests | 🟢 | **Fixed** in 4b (`3d59ef9`): transport test with a thinking block before the JSON text |
| F77 | ✅ Confirmed | `wc -l`: 288 | 🟢 | **Step 10.2**: decide the split with the SDK error mapping and the `LLMClient` protocol (290 lines after the fixes) |
| F78 | ✅ Confirmed | Probe: same message for `JsonValue` and `Any` | 🟢 | **Accepted**; revisited if an adopting step (6.3, 7.3, 8.5b) hits it |
