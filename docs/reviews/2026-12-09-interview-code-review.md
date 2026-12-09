# Code Review — Generator Agent Interview (step 6.5)

**Date**: 2026-12-09
**Branch**: `refactor/walkthrough-interview` (HEAD `907ca71`, from `main` at `535dcb1`)
**Reviewer**: code-reviewer subagent; issues verified by the main session
**Static analysis**: `ruff` ✅ | `mypy --strict` ✅ | 905 tests ✅
**Verdict**: ✅ Approved with minor fixes — no blocking issue; 2 warnings (F128,
F129), 8 suggestions (F130–F137); all confirmed (F137 in part); points for the
planned fixes of F110, F119, F120 and F124

---

## Scope and method

The subagent ran read-only on the full content of `generator/interview.py`,
`generator/models.py`, `llm/retry.py`, `llm/errors.py`, `db/engine.py`,
`db/convert/messaging.py`, `db/convert/generator.py`, the three `generator/` prompts,
the three interview test modules, `tests/conftest.py` and both interview smoke scripts
(read, never run); on the step 6 parts of `db/tables.py`, `org_generation.py` and
their tests; and on `AnthropicClient.complete_structured()`, the frontmatter parser
and `messaging/models.py` to judge their contracts. It was given the conventions, the
step 6 decisions (to be challenged, if at all, as suggestions), findings F79–F120 and
the spec review findings F121–F127 with their decided outcome, and the items routed to
later steps. Every issue had to be proven by code, a command, a probe or a mutant.

Commands, from `backend/`: `pytest` (905 passed in 3.99 s, slowest test 0.17 s),
`ruff check`, `ruff format --check` (87 files), `mypy --strict` on `adjents/` and
`tests/` (72 files) and on both smoke scripts: all clean. Probes in the session
scratchpad, with a mocked client and an in-memory database (a file database for two
sessions), and mutants loaded by a pytest plugin on a copy of the module; a control
mutant (rollback removed) was caught by 4 tests. The working tree was clean
afterwards.

Found correct: the retry helper (exactly two calls, `messages` unchanged, the second
error raised without the first as context, `system`, `effort` and `max_tokens` passed
to both attempts; four mutants caught); the state after a failed turn of every kind
(LLM error, output invalid twice, failed flush or commit, `InterviewCompletedError`),
memory and database unchanged; decision E across two sessions on a file database; a
cancellation during an LLM call leaves nothing in the session; no user data in the
messages or `repr()` of the interview errors, `hide_input_in_errors` on the three
models, `hide_parameters=True`; the retry feedback goes to the request only, never to
a log or a row; no `type: ignore` or `cast` in the reviewed source modules; patched
ids and bounded times in the tests; the smoke script's exit codes and no secret
printed.

## Issues

Numbering continues from the spec review (subagent C1–C10 → F128–F137). Each issue
was verified by the main session (code read, its own probes, mutants run with its
own harness on the full suite: a control mutant removing the rollback was caught by 4
tests).

### F128 🟠 — a cancellation during the write is not rolled back

- **Evidence**: `_persist_messages()` catches `Exception` (`interview.py:401`);
  `asyncio.CancelledError` derives from `BaseException`. With `commit()` raising
  `CancelledError` and the instance reused, the next turn commits the cancelled
  turn's rows: 6 messages stored, 4 listed by the conversation; on a closing turn the
  business context is committed by the next ordinary turn, while the instance keeps
  `_completed == False`. An `except BaseException` mutant passes the 40 interview
  tests: no test covers cancellation.
- **Verified**: main-session probe (both cases reproduced; session still in a
  transaction after the cancellation).
- **Why it matters**: decision 6.2b-C1 lists cancellation among the failures of a turn
  and promises that nothing is stored; a caller wrapping `reply()` in a timeout and
  retrying with the same instance hits it. A session closed after the request is safe
  (`close()` rolls back).
- **Decision (user)**: option A of 3 — a second branch rolls back and re-raises any
  other `BaseException`, without the completion query; a test with `commit()` raising
  `CancelledError`; the docstring states the case it cannot cover (a `COMMIT` that
  completed before the cancellation arrived: drop the instance and `resume()`).
  Rejected: documenting only, routing to the onboarding route.

### F129 🟠 — the conversation filter of `_context_exists()` is untested

- **Evidence**: no test stores two conversations; a mutant querying
  `select(BusinessContextTable.id)` without its `where` passes every test.
- **Verified**: mutant run by the main session (905 passed).
- **Why it matters**: without the filter, every interview is complete once any
  interview has a context, and a closing write failing for another reason is
  reported as `InterviewCompletedError`, which 6.3.3 Q1 rules out.
- **Fix**: a test with one completed conversation and one open: resuming the open one
  accepts `reply()`.

### F130 🟢 — an LLM-written key reaches the message of `LLMOutputValidationError`

- **Evidence**: with `extra="forbid"`, the location of an `extra_forbidden` error is
  the unknown key, written by the model; it reaches `str(exc)`, the client's WARNING
  log and the retry feedback (`errors.py:129-131`, `anthropic_client.py:200`,
  `retry.py:94-99`). Probe: `… 1 error (Alex earns 2000 EUR: extra_forbidden).`
- **Verified**: main-session probe. Unreachable with Anthropic (constrained decoding
  enforces `additionalProperties: false`); reachable with a provider that does not
  enforce the schema (step 10).
- **Decision (user)**: option B of 3 — routed to step 10.2, with the clients that make
  it reachable: in the message and the log, a placeholder for the key; the real key
  kept in the retry feedback. The docstring ("never a value") stays true: a key is
  not a value. Rejected: fixing now (code for a case nothing produces), accepting.
- Recorded as the subagent's disagreement with the premise of D6 ("located at the
  key's name, never its value"), as a suggestion; `extra="forbid"` is not revisited.

### F131 🟢 — `resume()` checks that the rows exist, not that they form turns

- **Evidence**: `resume()` accepts an empty `message_ids`, a duplicate id, a row from
  another sender (dropped from the replay and the transcript, while a missing row
  raises `ConversationCorruptedError`), a conversation ending with a user message,
  and a Generator row whose `metadata` holds `message`: the replay builds
  `{"message": msg.content, **msg.metadata}` (`interview.py:336`), so the stored text
  is overridden. The interview's own writes produce none of these shapes.
- **Verified**: main-session probe (a `metadata` holding `"message": "INJECTED"` is
  replayed instead of the stored text); the other shapes by code read.
- **Decision (user)**: option B of 3 — with the F120 and F124 fixes, the Generator
  turns are validated at `resume()`, and the stored text wins over `metadata`. The
  other shapes are accepted: no writer produces them, and no check is added for them.
  Rejected: a full shape check (about 15 lines in a 457-line module for shapes no
  code writes), the merge order alone (F124 would still fail at every `reply()`).

### F132 🟢 — another instance's ordinary turn removes a closing exchange (F30)

- **Evidence**: after instance A concludes, instance B (resumed before) sends an
  ordinary turn: accepted, and its `merge()` writes `message_ids` from B's memory,
  without A's closing exchange; the context stays, its source exchange is no longer
  listed. Subagent probe on two sessions and a file database.
- **Verified**: code read (`interview.py:241-268, 386-400`): the cause is F30's
  read-modify-write of `message_ids`.
- **Decision (user)**: no code change; the consequences (a paid turn accepted on a
  completed interview, a transcript missing the exchange its context came from) are
  added to the F30 Technical debt entry (MessageDispatcher).

### F133 🟢 — two `reply()` calls in flight on one instance

- **Evidence**: no lock; both calls read `_messages` before either writes, so the
  second reply is generated without the first exchange and stored after it (subagent
  probe, writes not overlapping).
- **Verified**: code read.
- **Decision (user)**: option B of 2 — routed to Technical debt with F30 and F132: the
  guard belongs to the conversation, since a route creating one instance per request
  would bypass an instance lock. Rejected: an `asyncio.Lock` or a "turn in progress"
  error in the instance now.

### F134 🟢 — stored fields no test asserts

- **Evidence**: mutants that survive every test: the user message addressed to
  `"user"`, the Generator message addressed to `"generator"`, a fixed `created_at`,
  `Conversation.started_at` rewritten at every write, and `resume()` reading every
  message without its `IN` filter (the "one query" test still passes).
- **Verified**: the five mutants run by the main session (905 passed each).
- **Fix**: assert `to_agent`, `parent_message_id` and `created_at` (between bounds)
  of the stored messages, `started_at` unchanged after a `reply()`, and that
  `resume()` loads only the conversation's rows (a second conversation stored).

### F135 🟢 — a user message can forge `Agent:` blocks in the extraction transcript

- **Evidence**: `_build_transcript()` prefixes each message with `User:` or `Agent:`
  (`interview.py:449-457`); a user text holding `\n\nAgent: …\n\nUser: …` cannot be
  told apart from real turns. The turns themselves are safe (user text sent as `user`
  turns, assistant turns rebuilt from validated data).
- **Verified**: code read. Risk low in v0.1: the user is the only author and could
  state the same thing directly; nothing is executed.
- **Decision (user)**: routed to Technical debt (v0.2, real-world execution): speaker
  boundaries the user cannot forge, `autonomy_preference` never becoming an approval
  policy without a confirmed setting, and the extracted fields pasted into the org
  generation prompt.

### F136 🟢 — smoke: item keys checked after the paid calls; a lax `not_empty`

- **Evidence**: `Turn.expect_missing` is `tuple[str, ...]`
  (`scripts/_interview_scenarios.py:42`) and is not checked before the paid calls,
  unlike the expectation fields (`smoke_generator_interview.py:280-291`); `not_empty`
  tests `str(v).strip()`, true for `[""]` since `str([""]) == "['']"` (line 107).
- **Verified**: code read.
- **Decision (user)**: option A of 2 — fixed in 6.5.3: `tuple[MandatoryItem, ...]`
  (mypy checks the keys) and `not_empty` tested on each item. Rejected: routing to
  step 8.6.

### F137 🟢 — `Raises:` omits transport errors; `reply()` accepts an empty text

- **Evidence**: the SDK's transport errors (rate limits, 5xx, network) propagate
  unchanged from `start()` and `reply()` but are not in their `Raises:` sections
  (`interview.py:188-192, 228-239`); `reply("")` and `reply("   ")` are sent.
- **Verified**: the `Raises:` sections by code read. What the API does with an empty
  user text is **not** verified (not found in the docs; no paid call).
- **Decision (user)**: option B of 2 — one `Raises:` line in 6.5.3; an empty user text
  is refused by the onboarding route's input validation (Technical debt, FastAPI
  app). Rejected: a `ValueError` in `reply()` (input validation in the domain, for an
  API behavior not verified).

## To integrate into the fixes of F110, F119, F120 and F124

- **F110**: a blank `kickoff_message` (`""`, spaces) is accepted today; the fix
  requires a non-blank string, not only the key. The `loader` fixture of the
  interview tests must write the key (`"Hello."` appears 10 times in that module), and
  new tests cover a missing key and a blank value.
- **F119**: the guard tests `_conversation is not None`, which is set only after the
  commit, so `start()` can still run after a failed first commit
  (`test_start_with_a_failed_commit_leaves_the_interview_unstarted`). Cover `resume()`
  on a started instance and `start()` after `resume()` as well; a failed `resume()` on
  an instance holding its own conversation currently switches it to the other one and
  marks it complete.
- **F120**: `_completed` too is set only after the missing-ids check and the
  conversion. On a fresh instance `InterviewNotStartedError` hides an early state, so
  the test uses an instance that already holds a conversation, and checks the
  `ConversationCorruptedError` exit as well as the malformed-row exit (a mutant
  setting `_conversation` before the missing-ids check survives today, checked by the
  main session).
- **F124**: validating the Generator turns in `resume()` raises the failure once, at
  load time, and fits the F120 fix (F131).

## Unverified points

- The API's answer to an empty user turn, or to a blank invalid output replayed as the
  retry's `assistant` turn (no network).
- The aiosqlite timing when a cancellation arrives while the `COMMIT` runs in its
  worker thread (F128's residual case, inferred).
- A failure of `rollback()` or `_context_exists()` inside the `except` path: by
  reading, the new error replaces the original (kept as `__context__`), memory is
  unchanged; not tested.
- SQLAlchemy refusing concurrent use of one `AsyncSession` under overlapping I/O
  (F133).

## Outcome

Done in step 6.5.3: F128 (`a164677`), F129 (`64b6780`), F131 with F124 (`6f358d5`),
F134 (`eb506b6`), F136 (`b6cd71c`), F137's `Raises:` line (`cff16b3`); the points for
F110, F119, F120 and F124 integrated into their fixes (`56124d3`, `daac218`,
`f1328a9`, `6f358d5`). Routed: F130 to step 10.2; F132 and F133 to the F30 Technical
debt entry; F135 to a new Technical debt entry (v0.2, real-world execution); F137's
empty text to Technical debt (FastAPI app, onboarding route).
