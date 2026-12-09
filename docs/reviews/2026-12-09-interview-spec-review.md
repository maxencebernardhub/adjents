# Spec Compliance Review — Generator Agent Interview (step 6.5)

**Date**: 2026-12-09
**Branch**: `refactor/walkthrough-interview` (HEAD `245f539`, from `main` at `535dcb1`)
**Reviewer**: spec-reviewer subagent; findings verified by the main session
**Verdict**: ⚠️ Partially compliant in the strict sense — every interview criterion
implemented or superseded by a step 6 decision implemented as recorded, no violation;
F110, F119 and F120 still open as recorded; 7 new findings (all 🟢), all confirmed

---

## Scope and method

Spec sources: Feature Brief `docs/specs/2026-05-20-generator-agent-interview.md` (its
`PromptLoader`, client and router criteria left out, reviewed in step 4.5); plan
`docs/specs/2026-05-20-generator-agent-interview-plan.md`, tasks T1, T2, T6, T7; the
role-play reference; ADR 0012 with its amendments of 2026-11-30 and 2026-12-08, and
ADRs 0001, 0002, 0003, 0007, 0014; ARCHITECTURE §1, §3, §9, §12; `.claude/CLAUDE.md`;
the step 6 decisions (walkthrough `docs/walkthroughs/step-6-interview.md`, sections
"Decisions for 6.2, 6.2b and 6.3" to "6.4", and the Decisions log rows of 2026-12-03
to 2026-12-09 in `PROJECT_STATE.md`).

**Precedence rule** given to the subagent: where a step 6 decision changed a Brief or
plan item, code that follows the decision is a deviation documented by that decision,
never a violation; a gap is reported only when neither the item nor its replacement is
implemented. The subagent was given the items known to be superseded (table below, to
verify, not to re-argue), findings F79–F120 with their status, the items routed to
later steps, and the interim effort constants. Every finding had to be proven by code,
a command or a probe.

It ran read-only: the full content of `generator/interview.py`, `generator/models.py`,
`llm/retry.py`, `llm/errors.py`, the three `generator/` prompts, the three interview
test modules, `tests/conftest.py` and both interview smoke scripts (read, never run);
the branch diff of the other modules step 6 touched. Commands, from `backend/`:
`pytest` (905 passed), `ruff check` (clean), `mypy --strict adjents/ tests/` (72
files, clean), `mypy --strict` on both smoke scripts (`MYPYPATH=scripts`, clean).
Probes in the session scratchpad (mocked client, in-memory database built by the
production factories): the schema `transform_schema()` builds for both output types;
`start()` without `output_correction.md`; the three open findings; a corrupted stored
turn; an empty conversation resumed; the arguments of every call of a full interview.
The working tree was clean afterwards.

## Results by spec source

| Source | Result |
| --- | --- |
| Brief — interview acceptance criteria (12 items included) | ✅ all, most superseded by a step 6 decision implemented as recorded; prompt-level behaviors checked in the prompt text and by the paid runs of 6.3.8 |
| Brief — edge cases and constraints | ✅ all but one ⚠️: "a domain the user keeps is excluded from `domains_to_staff`" is covered only implicitly (F123); "no prompt strings in Python source" holds but for F110 (known) |
| Plan — T1, T2, T6, T7 | ✅ all; every difference traces to a recorded decision |
| Role-play reference | ✅ its three "add to the prompt" items are in `interview.md`; its figures and agent names overridden by F103 and F102 |
| ADR 0012 and both amendments | ✅ on every interview call: explicit `effort`, `max_tokens` 16000 (the helper's default equals the client's), errors of §4 neither retried nor wrapped, structured outputs only, the two-attempt retry with its exact feedback, output types described and refusing unknown keys |
| ADRs 0001, 0002, 0003, 0007, 0014 | ✅ (the replay's `model_dump_json()` builds the LLM request, not stored data: ADR 0002 does not apply to it) |
| ARCHITECTURE §1, §3, §9, §12 | ✅ but one inaccurate §9 row (F121) |
| `.claude/CLAUDE.md` | ✅ but F110 (known) |

About 220 factual statements of the docstrings, comments and ARCHITECTURE sections
written or corrected in step 6.4 were checked; one was inaccurate (F121) and three
module docstrings imprecise (F126).

## Superseded items verified

Brief and plan items (May 2026) replaced by a step 6 decision; each decision was found
implemented as recorded.

| Brief / plan item | Superseded by | Evidence |
| --- | --- | --- |
| `work_hours` field | `user_availability`, the user's review window, type `WorkHours` (F92, F97) | `generator/models.py` (`user_availability`); table column, conversions, `org_generation.py:212` |
| `created_at: datetime` | `AwareDatetime` (step 4.7) | `test_business_context_rejects_naive_datetime` |
| Language from the user's first message, English by default | English opening saying the user may answer in their language; the user's language from their first reply (F94) | `interview.md`, "Opening and language"; `fr` paid runs (6.3.8) |
| JSON payload per turn; `InterviewResponse`; `start() -> str` | `InterviewTurn` through structured outputs, returned by `start()` and `reply()` (D3) | `interview.py` (`start()`, `reply()`) |
| Generator message `content` = raw JSON (plan T7.2) | Text in `content`, turn state in `metadata`, the JSON rebuilt with `model_dump_json()` for the replay (D4, 6.3.5 Q2) | `test_a_generator_turn_stores_its_text_and_its_state`, `test_a_replayed_turn_is_the_compact_json_of_its_fields` |
| Retry ×3 on invalid JSON with a Python correction string (plan T7.3); Brief edge case "retry with explicit instruction" | One retry with feedback through `llm/retry.py`, correction text in `generator/output_correction.md`, final `LLMOutputValidationError` not wrapped (D5, D7, S, ADR 0012 amendment 2026-12-08) | `test_an_invalid_turn_is_retried_with_the_failures`, `test_a_turn_invalid_twice_raises_its_error_and_stores_nothing`, `test_a_second_invalid_reply_raises_its_error_unchanged` |
| Extraction: JSON schema in the prompt, empty-list defaults, JSON parsed (plan T6, T7.4) | Structured outputs with `BusinessContextExtraction`, inherited by `BusinessContext` (D1, D2); field meanings in the output types | `test_output_type_describes_itself_and_every_field`; `extract_business_context.md` holds the task only |
| Identity item "may be `None`" | `business_name` nullable; `founder_name` required, never proposed by the Generator (F93, F115) | `generator/models.py`; `interview.md`; `noname` paid runs |
| Closing sequence of 3 questions | Kept, with F96's rules (a "no" to the third question asks it again) | `interview.md`, "Closing the interview"; `closing-no` paid run |
| Interrupted interview: partial transcript persisted | Each completed turn stored atomically, a failed turn stores nothing, completion restored by `resume()` from the `business_contexts` row (6.2b-C) | `test_reply_with_a_failed_llm_call_stores_nothing`; `interview.py` (`resume()`) |
| `merge()` for the conversation (plan T7.5) | `merge(conversation_to_table(...))`, row held, `message_ids` serialized in `db/convert` (6.2-B, ADR 0002) | `test_reply_writes_the_conversation_without_reading_it` |
| `resume()` loads messages in order | One `IN` query reordered by `message_ids`; missing row → `ConversationCorruptedError` (6.2-A); unknown id → `ConversationNotFoundError` (D7) | `test_resume_loads_the_messages_in_one_query` |
| One `BusinessContext` | At most one per conversation (`UNIQUE`, `SCHEMA_VERSION` 2, ADR 0014); a closing write refused because another instance concluded → `InterviewCompletedError` (E) | `test_closing_reply_after_another_instance_concluded_raises_completed` |
| "No prompt strings in Python source — everything in `interview.md`" | The D1 boundary: field meanings in output types, task text in `.md` (ARCHITECTURE §3, ADR 0012 amendment 2026-12-08) | ✅ except the `"Hello."` fallback (F110, open) |
| "Files max 300 lines" | 300 = review trigger, 500 = hard limit; `interview.py` at 457 lines kept whole (6.4 Q3) | `wc -l` |
| `PromptLoader` template substitution | Removed in step 4.7 (Q7) | Out of scope |

## Findings

Numbering continues from step 6.4 (subagent N1–N7 → F121–F127). Each finding was
verified by the main session before any decision.

### F121 🟢 — ARCHITECTURE §9: when `generator/output_correction` is loaded

- **Evidence**: the row "An interview turn or the extraction returns invalid output"
  (`docs/ARCHITECTURE.md:1199`). The interview passes
  `self._loader.get("generator/output_correction").content` as an argument of every
  turn and extraction call (`interview.py:322, 439`), so the prompt is first read at
  `start()`; the subagent's probe: with the file removed, a `start()` whose reply is
  valid raises `FileNotFoundError`.
- **Verified**: code read (the argument is evaluated before the LLM call).
- **Decision (user)**: option A of 2 — fix the row. Rejected: loading the correction
  only after a failure (a missing file would then surface rarely, after a paid call;
  the helper would take a function instead of the text).

### F122 🟢 — an assumption left uncorrected: recorded or not?

- **Evidence**: after two unanswered asks, the interview states a likely answer "as
  your assumption… and treat the item as collected" (`interview.md:57-60`, F113); the
  extraction records "what the user stated or agreed to" and adds "nothing the user did
  not give" (`extract_business_context.md:14-16`). Neither says whether an assumption
  the user saw and did not correct counts as agreed. On a nullable field such as
  `user_availability`, `null` would then mean "no regular window", the opposite of the
  assumption.
- **Verified**: prompt reading. Not reached by the 6.3.8 paid runs, where the
  assumptions were corrected by later answers.
- **Decision (user)**: option A of 4 — one sentence in the extraction prompt: an
  assumption the Generator stated and the user did not correct counts as agreed; a
  scenario with an assumption left uncorrected routed to the step 10.1 eval. Rejected:
  asking the user to confirm the assumption (a third ask, against F113's reason);
  routing the fix to 10.1 or accepting (the meaning of a nullable field can flip in
  silence).

### F123 🟢 — a domain the user keeps: covered only implicitly

- **Evidence**: Brief edge case "User explicitly says they want to handle a domain
  themselves → that domain excluded from `domains_to_staff`". The `domains_to_staff`
  description says "following what the user wants to delegate"; its explicit exclusion
  names "a domain already handled by people". The smoke rules (`FieldRule`,
  `scripts/_interview_scenarios.py:25`) cannot check an absence, and `alex` keeps "the
  design work and the client meetings" (line 100) with no expectation on
  `domains_to_staff`.
- **Verified**: code read. Run 1 (6.1) printed `alex`'s `domains_to_staff` without
  design or client meetings; the 6.3.8 runs did not record the field.
- **Decision (user)**: option B of 3 — routed to step 10.1 as a check of the scenario
  eval. Rejected: a `not_contains` smoke rule now (script code no run exercises before
  step 10), a new `domains_to_staff` description (LLM text changed with no observed
  defect, a paid run needed).

### F124 🟢 — a corrupted stored turn: documented, untested

- **Evidence**: the `reply()` docstring raises `ValidationError` when "a stored
  Generator message no longer forms a valid turn" (`interview.py:237-238`, 6.3.5 Q2);
  no test alters a stored turn. The subagent's probe: `ValidationError`, no LLM call,
  input hidden.
- **Verified**: grep of the tests. The subagent's recommendation ("`resume()` and
  `reply()` raise") is corrected: `resume()` does not validate the turns; `reply()`
  raises, in `_build_llm_messages()`, before the LLM call.
- **Decision (user)**: fix with a test in 6.5.3. Where the error is raised (`reply()`
  today, or `resume()` with the F120 fix) is decided with the F120 plan.

### F125 🟢 — the messages of three interview errors are not pinned

- **Evidence**: D7 requires constant messages (ids, never LLM text or user data). Only
  `InterviewNotStartedError`'s text is asserted (`test_generator_interview.py:344`);
  `ConversationNotFoundError`, `ConversationCorruptedError` and
  `InterviewCompletedError` are checked by their attributes only.
- **Verified**: grep of the tests. Scope narrowed: their constructors take ids only
  (keyword arguments), so no content can reach the message without a signature
  change; what no test fixes is the message text.
- **Decision (user)**: fix in 6.5.3 — assert each message, as for
  `InterviewNotStartedError`.

### F126 🟢 — "Related ADRs" omits the 2026-12-08 amendment

- **Evidence**: `llm/retry.py:21-22`, `llm/errors.py:26-27` and
  `generator/models.py:31-32` cite ADR 0012 as amended for structured outputs only;
  the retry helper, `error_location()` in the feedback and the output-type rules come
  from the 2026-12-08 amendment, which `interview.py:30-31` cites.
- **Verified**: code read.
- **Decision (user)**: fix in 6.5.3.

### F127 🟢 — the source of the restored completion is not pinned

- **Evidence**: 6.2b-C2 chose the `business_contexts` row over the last turn's
  `metadata` flag; `test_reply_after_resuming_a_completed_interview_raises` sets both,
  so it cannot tell them apart.
- **Verified**: mutation by the main session — `_completed` read from the last
  message's `metadata_json` instead of `_context_exists()` — survived the 40 tests of
  `test_generator_interview.py` (the subagent had inferred it).
- **Decision (user)**: fix in 6.5.3 — a test that deletes the context row, resumes,
  and sees `reply()` accepted.

## Known findings confirmed open

The subagent's probes confirm the status recorded in 6.3.6 and 6.4, for the 6.5 fixes:

- F110: without `kickoff_message`, `start()` sends `"Hello."` (`interview.py:195`).
- F119: after two `start()` calls, the next `reply()` sends 5 turns, both
  conversations replayed.
- F120: a malformed row makes `resume()` raise `JSONDecodeError` with the conversation
  set and no message loaded.

## Unverified by the subagent

- Prompt-level behaviors (adaptive order, volunteered information not asked again,
  language, closing sequence, F93–F96, F102–F104, F113, F115): checked in the prompt
  text and by the paid runs of 6.3.8, not by unit tests, by design.
- The frontend half of `make lint` / `typecheck` / `test` (no frontend file changed).

## Outcome

Done in step 6.5.3: F121 and F126 (`cff16b3`), F122 (`cf74c11`, extraction prompt
version 3), F124 (`6f358d5`), F125 (`ffba957`), F127 (`a5dcce0`), with the known
F110 (`56124d3`), F119 (`daac218`) and F120 (`f1328a9`); the header note of the Brief
and the plan (`a26b067`). Routed to step 10.1: F122's scenario, F123. No violation, no
disagreement with a recorded decision.
