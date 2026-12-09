# Walkthrough — Step 6: Generator Agent interview

> Branch: `refactor/walkthrough-interview` · Started: 2026-12-03
> Plan: `PROJECT_STATE.md` → Next steps → Step 6.

Walkthrough notes for the Generator Agent interview: its tests, `generator/interview.py`,
its two prompts and its smoke script (6.1), then the changes of 6.2, 6.2b and 6.3, the
docstrings (6.4) and the reviews (6.5). For each file: role and place in the flow,
design choices and their trade-offs, library idioms, test coverage. Then the questions
asked during the walkthrough, the answers, the findings and the decisions taken.

Findings are numbered from F79 (step 4 and its follow-ups stopped at F78). Nothing is
fixed during the reading (6.1). The decisions of 6.2, 6.2b and 6.3 are taken together
after 6.1, then implemented in that order with TDD; docstrings (6.4) are written on the
final code.

Every library behavior stated here was checked by running code against the installed
versions (Pydantic 2.14.1, SQLAlchemy 2.1.6, SQLModel 0.0.48, aiosqlite 0.22.1,
pytest 9.1.1, pytest-asyncio 1.4.0, `anthropic` 2.1.0), not from memory.

---

## 6.0 — Setup

- Branch created from `main` at `535dcb1` (PR #12 merge commit).
- `PROJECT_STATE.md`: PR #12 merge and its CI recorded, step 6 started, Technical debt
  entry for a `workflow_dispatch` trigger. Commit `58281a7`.
- `make lint && make typecheck && make test`: green, 837 tests.
- Plan validated with the user: 6.1 in four blocks (tests, source, prompts, smoke
  script), one decision session for 6.2 / 6.2b / 6.3, then 6.2 → 6.2b → 6.3 (TDD), a
  second paid smoke run, 6.4, 6.5.

---

## 6.1 — Walkthrough

### Block 1 — `test_generator_interview.py` (330 lines, 17 tests)

#### Place in the flow — block 6.1.1

- The tests drive `GeneratorInterview` (`generator/interview.py`) through its three
  public methods, `start()`, `reply()` and `resume()`, with:
  - a **mocked LLM client**: `MagicMock(spec=AnthropicClient)` whose `complete` is an
    `AsyncMock` returning canned JSON strings — no network, no cost;
  - a **real `PromptLoader`** on two stub prompt files written in `tmp_path` — the
    production prompts are never loaded here (only `test_every_real_prompt_parses`
    in `test_prompts_loader.py` parses them);
  - a **real in-memory SQLite database**: the `async_session` fixture of `conftest.py`,
    built by the production factories (`make_engine`, `create_db_and_tables`,
    `make_session_factory`), so the schema version guard runs.
- No other production module calls `GeneratorInterview`: its only caller is
  `scripts/smoke_generator_interview.py` (block 4). The future FastAPI onboarding
  route will be the second.

#### Test idioms — block 6.1.1

| Idiom | What to know (checked) |
| --- | --- |
| `asyncio_mode = "auto"` (`pyproject.toml`) | pytest-asyncio runs every `async def test_*` in an event loop without a `@pytest.mark.asyncio` marker; async fixtures (`async_session`) are awaited the same way. |
| `MagicMock(spec=AnthropicClient)` | Attributes absent from the class raise `AttributeError` (a typo in the code under test fails). A child built from an `async def` method is an `AsyncMock`. The **signature is not checked**: `await mock.complete([], bogus=1)` is accepted. Only `create_autospec` checks call signatures. Low risk here: `mypy --strict` checks the real calls in `interview.py`. |
| `client.complete = AsyncMock(...)` | Replaces the spec'd child: calling it with any arguments returns the value. `return_value` = same value on every call; `side_effect=[a, b, c]` = one item per call, an exception item is raised instead of returned. |
| `call_args_list[i].kwargs` | The arguments of each recorded call; the effort tests read `kwargs["effort"]`. |
| Fixture returning a `Generator` (`interview`) | `yield` without code after it: equivalent to `return` (no teardown). |
| `# type: ignore[union-attr]` (`test_resume…`, line 206) | `iv1._conversation` is `Conversation \| None`; the test knows it is set after `start()`. |
| Same `AsyncSession` for writer and reader | The session keeps objects after a commit (`expire_on_commit=False`) and its identity map returns the same Python object for a row it already holds; a `SELECT` also flushes pending changes first (autoflush). A read in the same session therefore does not prove a commit. |

#### What the 17 tests check

| Group | Tests | Checked |
| --- | --- | --- |
| `start()` | 3 | returned text = the `message` field; 1 `ConversationTable` row with `participant_agents` stored as `'["generator", "user"]'`; 2 `MessageTable` rows whose senders are `{"user", "generator"}` |
| `reply()` | 3 | `InterviewResponse` fields; 4 messages in total; `message_ids` holds 4 ids |
| `BusinessContext` | 2 | `ready_to_generate=True` → 1 row with `founder_name == "Alex Chen"`; an unfinished interview → no row |
| `resume()` | 2 | conversation id and 4 messages reloaded (private attributes); unknown id → `InterviewError` "not found" |
| Retry | 2 | 2 invalid JSON replies then a valid one → the text; 3 invalid → `InterviewError` "valid JSON" |
| Errors | 2 | extraction missing fields → `InterviewError` "BusinessContext extraction failed"; a second `ready_to_generate` → still 1 row |
| ADR 0012 contract | 3 | effort `"medium"` on turns and on the extraction; a refusal at `start()` propagates after exactly 1 call |

#### What the tests do not check (proven by surviving mutations)

Each line below is a one-line mutation of `interview.py`; the 17 tests stay green.
Method: backup in the scratchpad, exact-string mutation (pattern count 1), run with a
fresh `PYTHONPYCACHEPREFIX`, restore, `cmp` against the backup, file identical to
`HEAD` at the end.

| # | Mutation | Gap it shows |
| --- | --- | --- |
| M1 | `reply()` sends only the last turn (`_build_llm_messages()[-1:]`) | The history sent to the LLM is never checked (plan T7 asked "LLM called with full history"). |
| M2 | `reply()` sends an empty system prompt | The system prompt passed is never checked. |
| M3 | The retry loop no longer appends the failed reply and the correction message | The retry feedback is never checked (only the final result). |
| M4 | `resume()` reloads the messages in reverse order | Message order after a reload is never checked (only the count). |
| M5 | `_persist_messages()` no longer commits | No test reads what SQLite stores: writer and reader share one session (idioms table). |
| M6 | The `BusinessContext` gets `conversation_id="x"` | The link from the context to its interview is never checked. |
| M7 | The transcript sent to the extraction is empty | What the extraction call receives is never checked. |
| M8 | A missing `ready_to_generate` key defaults to `True` | Every canned reply carries all three keys: tolerance to missing keys is untested. |

Also untested (code paths read, no test reaches them): `reply()` before `start()`; a
reply without `message` (`_parse_response` → `InterviewError`); invalid JSON from the
extraction; any LLM error raised by `reply()` or by the extraction (only a refusal at
`start()` is tested); `resume()` of a conversation whose `message_ids` names a missing
message; `resume()` followed by `reply()` (plan T7: "subsequent `reply()` works
correctly"); the kickoff text and its frontmatter key `kickoff_message` (the stub
prompt has none, so the default `"Hello."` is used).

#### How a test can prove a commit (checked) — block 6.1.1

`make_engine("sqlite+aiosqlite://")` gives an in-memory database on a `StaticPool`: one
connection shared by every session of the engine. Probes:

- a second session sees rows the first one only flushed (same connection, same
  transaction), so reading through a second session does not prove a commit;
- worse, a second session that runs a query and closes returns the connection to the
  pool, which rolls back: the first session's flushed, uncommitted rows are gone;
- `await session.rollback()` then a read with `populate_existing=True` tells the two
  cases apart: a flushed row is gone (0), a committed row survives (1).

#### Findings — block 6.1.1

Severity: 🟠 medium · 🟢 low. No runtime bug in the tests themselves.

| # | File:line | Category | Sev. | Finding → recommendation | Step |
| --- | --- | --- | :-: | --- | --- |
| F79 | `test_generator_interview.py` (whole file) | Missing test | 🟠 | What reaches the LLM is never checked: history (M1), system prompt (M2), retry feedback (M3), extraction transcript (M7); only `effort` is → assert the messages and `system` of each call | 6.3 |
| F80 | `test_generator_interview.py` (every DB test) | Missing test | 🟠 | No test proves a commit (M5): writer and reader share one session → `rollback()` then read with `populate_existing=True`; never a second session on the in-memory engine (it shares the connection, checked) | 6.2 |
| F81 | `test_generator_interview.py:197-213` | Missing test | 🟢 | `resume()`: message order (M4) and a `reply()` after a reload (plan T7) untested | 6.2 |
| F82 | `test_generator_interview.py:166-181` | Missing test | 🟢 | `BusinessContext` content: only `founder_name` is checked; `conversation_id` (M6) and the Python-set `id` / `created_at` untested | 6.3 |
| F83 | `interview.py` (paths listed above) | Missing test | 🟢 | Error paths untested: `reply()` before `start()`, reply without `message` (M8), invalid extraction JSON, LLM errors in `reply()` and in the extraction, missing message at `resume()` | 6.2b / 6.3 by path |
| F84 | `test_generator_interview.py:84-90, 206-213, 110` | Readability | 🟢 | `interview` fixture yields without teardown; tests read private attributes; an orchestrator test asserts a column's JSON format | 6.2 |

#### Decisions — block 6.1.1 (2026-12-03)

- No question from the user on block 1.
- F79–F84 and their target steps validated as listed.

### Block 2 — `generator/interview.py` (244 lines)

#### Place in the flow — block 6.1.2

```text
caller (smoke script; later the onboarding API route)
  └─ GeneratorInterview(client, prompt_loader, session)
       ├─ start()   → LLM (turn) → Conversation + kickoff + reply persisted → text
       ├─ reply(t)  → user message persisted → LLM (turn) → reply persisted
       │              └─ ready_to_generate (first time) → LLM (extraction)
       │                   → BusinessContext persisted → org generation reads it
       └─ resume(id) → Conversation + Messages reloaded, no LLM call
```

- Calls: `AnthropicClient.complete()` (ADR 0012), `PromptLoader.get()` (two keys),
  `db/convert` (`message_*`, `conversation_*`, `business_context_to_table`),
  `AsyncSession` directly (no repository layer, F28).
- One instance = one conversation, held in memory (`_conversation`, `_messages`,
  `_completed`) and mirrored in SQLite after each step.

#### Design choices — block 6.1.2

| Choice | Benefit | Cost |
| --- | --- | --- |
| LLM called **before** the conversation exists (`start()`) | A failed first call leaves nothing in the database | The kickoff turn is built by hand, then persisted after |
| Hidden kickoff turn (`kickoff_message` in the prompt frontmatter, default `"Hello."`) | The API needs a first `user` turn; the Generator speaks first | The kickoff is stored as a user message and appears in the transcript ("User: Hello.") |
| Generator messages store the **raw JSON** reply (plan T7 decision 2) | The history replayed to the LLM shows it its own format | Every reader parses the JSON again (`_build_transcript`) |
| Retry ×3 on invalid JSON with the bad reply + a correction turn, not persisted (decision 3) | The stored transcript stays clean | Covers `JSONDecodeError` only (probe c) |
| One extraction call at `ready_to_generate` (decision 4; same pattern as ADR 0008) | One structured summary from the whole transcript | No retry on the extraction |
| `_completed` flag in memory | No second extraction in the same instance | Not persisted, not restored by `resume()` (probe a) |
| A commit after every `_persist_messages()` | The transcript survives an interruption (Brief) | One reply = 2 transactions (probe j); not atomic with the LLM call (6.2b) |

#### Idioms — block 6.1.2

| Idiom | What to know (checked where marked) |
| --- | --- |
| `from __future__ import annotations` | Annotations are kept as strings (PEP 563), evaluated only on demand. Not needed on Python 3.13 for this file; harmless. |
| `@dataclass InterviewResponse` | A plain dataclass: no validation, unlike a Pydantic model; whatever `_parse_response` builds is accepted. |
| `select(T).where(T.id == x)` + `session.exec()` + `.first()` | `sqlmodel.select` returns typed model instances (Decisions log 2026-05-28); `.first()` gives the row or `None`. `session.get(T, pk)` does the same by primary key and returns the identity-map object without SQL when the session already holds it. |
| In-place update of a loaded row (`row.message_ids = ...`) | The session tracks loaded objects (unit of work): a changed attribute becomes an `UPDATE` at the next flush (probe j: `INSERT, SELECT, UPDATE`). |
| `session.add()` then `commit()` | `add` registers a new object; `commit` flushes every pending change and commits. Autoflush also flushes before each query. |
| `**data` into `BusinessContext(...)` | Keys become keyword arguments: an unknown key is dropped (`extra="ignore"`), a key also given explicitly would raise `TypeError` — hence the three `pop()` calls. |
| Consecutive `user` turns | The SDK documents that consecutive `user` or `assistant` turns "will be combined into a single turn" (`message_create_params.py`, `anthropic` 2.1.0): no API error, the two texts reach the model as one turn. |

#### Per method — block 6.1.2

- **`start()`** (lines 59-76): reads the prompt, sends `[kickoff]`, parses, creates the
  `Conversation` (participants `["generator", "user"]`), persists kickoff + reply.
- **`reply()`** (78-98): guard, persists the user message, sends the full history,
  parses, persists the reply; on the first `ready_to_generate` sets `_completed`,
  **then** extracts and persists the `BusinessContext`.
- **`resume()`** (100-115): one `SELECT` for the conversation, one per message id
  (probe j: 11 for 10 messages — step 6.2); a missing message is skipped silently.
- **`_call_llm()`** (117-140): turns only (`_TURN_EFFORT`); the client is called
  outside the `try`, so LLM errors are neither retried nor wrapped (ADR 0012 §4). The
  final `InterviewError` quotes the first 200 characters of the last reply (probe h).
- **`_parse_response()`** (142-151): `str()` / `bool()` / `list()` coercions with
  defaults for the two optional-looking keys (probe d/e).
- **`_build_llm_messages()`** (153-160): `user` / `generator` senders → `user` /
  `assistant` roles; the raw JSON goes back as the assistant content.
- **`_persist_messages()`** (173-198): appends to memory, `add()`s each message,
  rebuilds the `Conversation` with the new ids, `SELECT`s its row, then inserts it or
  rewrites `message_ids` in place with `json.dumps` (F30, F48), commits.
- **`_build_business_context()`** (200-230): extraction call (`_EXTRACTION_EFFORT`), no
  retry; `json.loads`; drops `id` / `conversation_id` / `created_at`; builds the
  model; `ValidationError` → `InterviewError` with `str(exc)`.
- **`_build_transcript()`** (232-244): `User: …` / `Agent: <message field>` blocks.

#### Behaviors checked by probe — block 6.1.2

Mocked client, real prompts, in-memory database built by the production factories.

| # | Scenario | Result |
| --- | --- | --- |
| a | Completed interview, `resume()` in a new instance, then a `ready_to_generate` reply | **2** `BusinessContext` rows |
| b | Extraction returns invalid JSON, then a later `ready_to_generate` reply | `InterviewError`, then no extraction call at all (4 calls): **no** `BusinessContext`, ever |
| c | Valid JSON without `message` | `InterviewError: Invalid LLM response: 'message'` after **1** call (no retry) |
| d / e | `ready_to_generate: "false"`, `missing_mandatory_info: "abc"` | `True`; `['a', 'b', 'c']` |
| f | Refusal during `reply()`, then another `reply()` | 3 messages stored (the unanswered user message stays); next request roles: `user, assistant, user, user` |
| g | Extraction returns `[]` | Raw `TypeError` (from `[].pop("id", None)`), not `InterviewError` |
| h | Three invalid replies | `InterviewError` text contains the reply |
| i | Extraction with a missing field, an off-format `work_hours`, an unknown key | `InterviewError` lists locations, types, the pattern and Pydantic URLs — **no input value** (`hide_input_in_errors`, step 4.7); the unknown key is dropped silently |
| j | `resume()` of 10 messages; one `reply()` | 11 `SELECT`s; `INSERT, SELECT, UPDATE` twice (2 transactions) |

#### Conformance — block 6.1.2

- Plan T7: decisions 1-4 and 6 implemented. Decision 5 (`session.merge()` for the
  upsert) is not: `SELECT` then `add()` or an in-place update — same effect, and the
  6.2 options cover it.
- Brief: "LLM response missing the expected JSON payload → retry with explicit
  instruction" holds for unparsable JSON only (probe c); the extraction is never
  retried. "Resumable" holds for the transcript, not for the completion (probe a).
- ADR 0012: effort required and passed, interim constants, errors outside the retry
  `try` ✅. ADR 0002: JSON written outside `db/` (F48, step 6.2).
- Correction to the 6.3 plan text: since step 4.7 the `InterviewError` built from a
  `ValidationError` no longer carries input values (probe i); F62's open part is
  `_call_llm`'s message (probe h).

#### Q&A — block 6.1.2

**Q1 — What is `class InterviewError(Exception): ...` for, and why has it no code?**

- It defines an exception type of the module, so that a caller can catch the interview's
  failures without catching everything else: the smoke script catches
  `(InterviewError, LLMResponseError)` (`smoke_generator_interview.py:153`), while a
  bare `except Exception` would also swallow real bugs.
- Everything is inherited from `Exception`: the message is kept in `args` and returned
  by `str(exc)`; traceback and `raise … from …` work (checked). The subclass adds only a
  name, and the name is what an `except` clause matches.
- A class body needs at least one statement (an empty body is an `IndentationError`,
  checked). `...` is the `Ellipsis` literal used as that statement (AST:
  `Expr(Constant(Ellipsis))`); `pass` is equivalent, and a docstring alone is also a
  valid body — 6.4 replaces `...` with one. Same style as `TeamSetupError`
  (`adjents/errors.py:4`).
- By contrast, `LLMResponseError` has an `__init__` because it carries attributes
  (`stop_reason`, `model`) that a caller can act on without parsing the message.
- What it shows: one type for 8 raise sites of different kinds (calling order, missing
  data, invalid LLM output); a caller tells them apart only by the message text, as
  the tests do (`match="not found"`) → F91.

#### Findings — block 6.1.2

| # | File:line | Category | Sev. | Finding → recommendation | Step |
| --- | --- | --- | :-: | --- | --- |
| F85 | `interview.py:57, 100-115` | Bug | 🟠 | `resume()` does not restore the completion: a completed, resumed interview creates a second `BusinessContext` on the next `ready_to_generate` (probe a) | 6.2b |
| F86 | `interview.py:92-96` | Bug | 🟠 | `_completed` is set before the extraction: a failed extraction is never retried, the interview never gets a `BusinessContext` (probe b) | 6.2b |
| F87 | `interview.py:137-140` | Security (data) | 🟠 | The `InterviewError` raised after the retries quotes up to 200 characters of the LLM reply, i.e. user business data (probe h) — F62's open part | 6.3 (D7) |
| F88 | `interview.py:124-136, 142-151` | Spec deviation | 🟢 | Valid JSON of the wrong shape is not retried (probe c); the Brief's edge case asks for a retry when the payload is missing | 6.3 |
| F89 | `interview.py:145-149` | Robustness | 🟢 | Lax coercions: `"false"` → `True`, a string → a list of characters (probe d/e) | 6.3 |
| F90 | `interview.py:188-198` | Efficiency | 🟢 | `_persist_messages()` selects the conversation row at every call while the session holds it (`session.get`); one `reply()` = 2 transactions (probe j) | 6.2 |
| F91 | `interview.py:42` | Design | 🟢 | `InterviewError` covers failures of different kinds (calling order, missing conversation, invalid LLM output); callers and tests tell them apart by message text only | 6.3 (with D7) |

Already routed, not numbered: partial state after a failed call (probe f, 6.2b);
non-object extraction JSON (probe g, 6.3); N + 1 `SELECT`s in `resume()` (probe j,
6.2); JSON outside `db/` (F48, 6.2).

#### Decisions — block 6.1.2 (2026-12-03)

- F85–F91 and their target steps validated as listed.

### Block 3 — the interview prompts

Read against the Brief (12 mandatory items, language, closing sequence), the role-play
(`2026-05-20-generator-agent-interview-roleplay.md`, its "What should be added to the
prompt" list) and `BusinessContext`. The audit for Claude 5.5 is 6.3, not here.

#### Place in the flow — block 6.1.3

- `generator/interview` (82 lines): the system prompt of every interview turn
  (`start()`, `reply()`). Its frontmatter key `kickoff_message` is read by `start()`;
  `version`, `description` and `model_hint` are read by nothing (`model_hint` equals
  the router's `_GENERATOR_MODEL`, `claude-opus-5-5`; step 10 decides its fate).
- `generator/extract_business_context` (70 lines): the system prompt of the extraction
  call; the transcript (`User: …` / `Agent: …`) arrives as one user message.
- Both are fixed texts loaded through `PromptLoader` (no templating, step 4.7).

#### `interview.md` — block 6.1.3

| Section | Content | Against the sources |
| --- | --- | --- |
| Output format | One JSON object every turn, `\n` for line breaks, nothing outside | Brief payload ✅; replaced by the schema in 6.3 |
| Language detection | From the "first substantive message"; English if ambiguous | The opening turn answers the kickoff `"Hello."` — ambiguous by the prompt's own rule — before the user has written anything: no input can give it the user's language (the role-play opens in French). The Brief says "first message" |
| 12 mandatory items | A key table (`identity` … `closing`) | Brief's 12 items ✅. `identity` is the **business** name only: nothing asks for the founder's name, a required non-null `BusinessContext` field |
| Closing sequence | 3 questions quoted in English, separate consecutive turns, `ready_to_generate` after a positive answer to the third | Brief ✅. Unspecified: a "no" to the third, or new information given during the sequence; the quoted English wording in a French interview |
| Guidelines | ≤ 2 questions per turn, say why, one follow-up on vague answers ("what time roughly?"), keep `missing_mandatory_info` up to date | Role-play additions: precise hours ✅, explicit "keep for themselves" ✅ (in `delegation`), business name asked early ❌ |
| Opening turn | Introduce, explain Adjents, 15–30 minutes, first question; calls the kickoff a "system kickoff message" | It is sent with the `user` role; `"Hello."` is written both here and in the frontmatter |

Not in the prompt: the v0.1 limits (agents draft, they do not send emails or call
external apps — `.claude/CLAUDE.md` "What NOT to do"); the role-play's Generator states
them, the prompt never does, so the Generator may promise what v0.1 cannot do.

#### `extract_business_context.md` — block 6.1.3

- The JSON schema in the prompt is written by hand; its 15 keys equal the
  `BusinessContext` fields minus `id`, `conversation_id`, `created_at` (checked).
  Structured outputs (6.3) replace it with the schema of the output model.
- Field instructions match the `BusinessContext` docstring, with two gaps:
  - `founder_name` (required, non-null) has no rule for a transcript without it;
    `null` then fails validation → `InterviewError`, and F86 blocks every later
    extraction;
  - `work_hours`: one `"HH:MM-HH:MM"` window, no rule for days ("weekdays only" in
    the smoke scenario) or several windows.
- Internal contradiction: `domains_to_staff` is to be inferred "from the delegation
  discussion", while the last line forbids to "invent or infer information that is
  not explicitly present".

#### What `work_hours` means (checked across the sources) — block 6.1.3

| Source | Meaning |
| --- | --- |
| `interview.md`, item `work_hours` | "User's availability and work schedule (when agents should run / when user is reachable)" — two meanings in one item |
| `extract_business_context.md`, `BusinessContext` docstring | The user's available hours |
| `org_generation.md:100-104`, ARCHITECTURE §3 | The default **active window of every agent** (deviation allowed "if semantically justified") |
| ARCHITECTURE §5 | The loop sleeps outside `work_hours` |
| VISION (opening) | "a full team of AI agents working 24/7" |
| Role-play | Alex works on his business in the evenings and counts on his team to work "même si je ne suis pas disponible" |

With the role-play's `"18:00-23:00"`, every agent would sleep while Alex is at his day
job — the opposite of what he asked for.

#### Findings — block 6.1.3

| # | File:line | Category | Sev. | Finding → recommendation | Step |
| --- | --- | --- | :-: | --- | --- |
| F92 | `interview.md:52`, `extract_business_context.md:60-61`, `generator/models.py:52-55`, `org_generation.md:100-104` | Design / spec ambiguity | 🟠 | `work_hours` mixes the user's availability and the agents' active window; org generation copies the first into the second, against VISION ("working 24/7") and the role-play → decide the meaning on the producer side | 6.3 (decision), 7.3 (org generation) |
| F93 | `interview.md:43`, `extract_business_context.md:44` | Prompt gap | 🟢 | The founder's name is never asked, and the extraction has no rule when it is missing (required field; F86 then blocks every later extraction); the role-play's "ask the business name early" is missing | 6.3 |
| F94 | `interview.md:29-33, 78-82` | Spec deviation | 🟢 | The opening turn cannot be in the user's language (it answers the kickoff, ambiguous by the prompt's own rule); the Brief says "first message", the role-play opens in French | 6.3 |
| F95 | `interview.md` | Prompt gap | 🟢 | The v0.1 limits (drafts only, no email sent, no external app) are never stated: the Generator may promise what v0.1 cannot do | 6.3 |
| F96 | `interview.md:56-65, 78-82`; frontmatter `kickoff_message` | Prompt gap | 🟢 | Closing sequence: a "no" to the third question and new information during the sequence are unspecified; the questions are quoted in English; the kickoff is called "system" but sent as `user`, and `"Hello."` is written twice | 6.3 |
| F97 | `extract_business_context.md:51-52, 60-61, 70` | Prompt gap | 🟢 | `domains_to_staff` is to be inferred while the last line forbids inferring; no rule for days or several windows in `work_hours` | 6.3 |

#### Decisions — block 6.1.3 (2026-12-03)

- No question from the user on block 3.
- F92–F97 and their target steps validated as listed.

### Block 4 — `scripts/smoke_generator_interview.py` (215 lines)

#### Reading — block 6.1.4

- Runs the scripted Alex Chen scenario (role-play, in English, completed in step 3.4b)
  against the real API through `LLMRouter.get_generator_client()`: `start()`, up to 7
  scripted replies, then up to 3 fallback closing replies, stopping at the first
  `ready_to_generate`; prints each turn and the still-missing items; exits 1 without a
  `BusinessContext`. `--llm-debug` (`_common.py`) shows each call's stop reason,
  output tokens and thinking summary.
- Database: `create_async_engine("sqlite+aiosqlite:///:memory:")` +
  `SQLModel.metadata.create_all` (hence the side-effect import of `adjents.db.tables`)
  and `AsyncSession(engine)` — not the production factories of step 4.7: the schema
  version guard does not run, and the session keeps SQLAlchemy's default
  `expire_on_commit=True` where `make_session_factory()` sets `False`. The interview
  thus runs under a session configuration production does not use.
- Errors: `InterviewError` and `LLMResponseError` print one line; SDK transport errors
  print a traceback (F60, step 8.6). `_load_env()` and `_hr()` duplicated across the
  smoke scripts (step 8.6).
- Checks: only that a `BusinessContext` row exists; six fields are printed, none is
  compared with what the scenario states (`Luminescence`, `en`, `18:00-23:00`,
  auto-entrepreneur). `resume()` is never exercised.
- The scenario never reaches: a missing founder name (F93), a non-English user (F94),
  a "no" during the closing sequence (F96). It does give "weekdays only" (F97).
- Turn 3 joins two literals without a space: "LinkedIn communication.I live in
  Paris".
- `MYPYPATH=scripts uv run mypy --strict scripts/smoke_generator_interview.py`
  (from `backend/`): no issue.

#### Paid run — block 6.1.4 (2026-12-03)

Approved by the user (estimate ≈ $0.40). From `backend/`, `ANTHROPIC_BASE_URL` and
`ANTHROPIC_CUSTOM_HEADERS` removed from the environment, key loaded by the script:
`uv run python scripts/smoke_generator_interview.py --llm-debug`, output kept in the
session scratchpad.

| Measure | Value |
| --- | --- |
| Result | exit 0, `ready_to_generate` after the 7 scripted turns and the 3 closing turns |
| Calls | 12 (`start()`, 10 replies, 1 extraction), every one `end_turn`, no retry |
| Output tokens | 11,749 in total, 1,747 at most per call (cap 16,000) — ≈ $0.23 at $20 / MTok |
| Input tokens | Not logged (Technical debt, step 10); estimated ≈ 35,000–45,000 → ≈ $0.15 |
| Duration | 117 s (112 s in step 3) |
| `BusinessContext` (printed fields) | `Luminescence`, `Alex Chen`, `en`, auto-entrepreneur with a note that registration is unconfirmed, `domains_to_staff` = Prospecting / LinkedIn communication / Administration / Accounting and invoicing, `work_hours` = `18:00-23:00`, 7 tasks |

Reading trap: with output redirected to a file, Python buffers `stdout` but not
`stderr`, so the log lines (stderr) appear before the turns they belong to.

What the run shows:

- **Closing sequence** followed exactly: the three questions in order, one per turn,
  `ready_to_generate` after the "yes" (Brief ✅).
- **F92 observed live**: turn 4 tells Alex "Your agents can work during the day
  (finding leads, drafting posts, preparing invoices) and have everything ready for
  you to review when your evening starts"; the `BusinessContext` stores
  `work_hours = "18:00-23:00"`, which org generation copies into every agent.
- **F95 observed**: the Generator says the agents "can start working with real tools
  from day one", "will match incoming payments to your invoices and keep your calendar
  limited to your evening window", "connect to Google Workspace and Qonto" — none of
  which v0.1 does.
- **F97 observed**: "weekdays only" is lost (`18:00-23:00`).
- **Team announced vs data passed on**: the Generator presents a team of two agents
  (Growth; Admin and Finance) and recaps it before generation, while the
  `BusinessContext` lists four `domains_to_staff`; org generation receives the
  domains, not the announced team.
- **Unrequested legal and tax advice with figures**: social contributions "roughly a
  quarter" of revenue, employment-contract exclusivity rules in France, revenue and
  billed-day targets — none asked for, none checkable by the system.
- **Format**: bold markdown (`**Target clients:**`) and emoji in `message`, while the
  prompt asks for plain text; a thinking summary notices it ("the earlier reply used
  bold markdown where plain text was asked").
- **Positive**: one question repeated across turns 2–4 (the brand name) only while
  unanswered; volunteered information captured; an unanswered clarification turned
  into a stated assumption the user can correct; the extraction's thinking separates
  what the user confirmed from what the Generator suggested.
- The extraction's thinking mentions fields the smoke does not print
  (`autonomy_preference`, `tasks_user_keeps`): they cannot be checked from the output
  (F99).

#### Q&A — block 6.1.4

**Q1 — The scenario's coverage (F93, F94, F96 never exercised) had no finding: is that
normal?** No, it was an omission. A smoke script is a nominal scenario by design, and
each added scenario is a paid run. But F93, F94 and F96 are behaviors of the model
facing the prompt: the unit tests mock the client and cannot check them, so only a
real run can, and all three are fixed in 6.3 → F101 (decision in 6.3: more smoke
scenarios, an eval in step 10, or both).

**Q2 — Pylance reports `Import "_common" could not be resolved` in the smoke script:
is that normal?** Yes, with no effect at run time. `uv run python scripts/<name>.py`
puts the script's directory, `scripts/`, first on `sys.path`, so `import _common`
finds `_common.py` (the convention stated in `_common.py`'s docstring). mypy needs
`MYPYPATH=scripts` for the same reason; Pylance only searches the workspace root and
the virtual environment. A `python.analysis.extraPaths` entry in
`.vscode/settings.json` (git-ignored, `.gitignore:36`) or a `[tool.pyright]` section
in `pyproject.toml` would silence it → declined by the user: no change.

#### Findings — block 6.1.4

| # | File:line | Category | Sev. | Finding → recommendation | Step |
| --- | --- | --- | :-: | --- | --- |
| F98 | `smoke_generator_interview.py:141-148` | Test fidelity | 🟢 | The smoke builds its database outside the production factories: no schema guard, `expire_on_commit=True` where `make_session_factory()` sets `False` → use the factories | 6.2 (before the second run) |
| F99 | `smoke_generator_interview.py:190-207` | Missing check | 🟢 | No `BusinessContext` field is compared with what the scenario states; `autonomy_preference` and `tasks_user_keeps` are not even printed; `resume()` is never exercised | 6.3 |
| F100 | `smoke_generator_interview.py:57-58` | Typo | 🟢 | Two literals joined without a space ("communication.I live") | 6.3 |
| F101 | `smoke_generator_interview.py:44-93` | Missing check | 🟢 | One nominal English scenario: the prompt behaviors of F93, F94, F96 are checked nowhere → decide: more scenarios, an eval (step 10), or both | 6.3 |
| F102 | `interview.md` (no rule); run, turns 6–7 and closing | Prompt / data flow | 🟢 | The Generator announces a team composition (2 agents) that the `BusinessContext` does not carry (4 `domains_to_staff`): org generation may build another team than the one announced | 6.3 (prompt), 7.3 (org generation side) |
| F103 | `interview.md` (no rule); run, turns 4–5 | Prompt gap | 🟢 | Unrequested legal and tax advice with figures (contribution rate, exclusivity clauses, revenue targets), outside the interview's role and unverifiable | 6.3 |
| F104 | `interview.md:23`; run, turns 0, 3, closing | Prompt adherence | 🟢 | Bold markdown and emoji in `message` despite "plain text"; whether markdown is allowed depends on the frontend's rendering | 6.3 |

The run is added as evidence to F92, F95 and F97 (no new number).

#### Decisions — block 6.1.4 (2026-12-03)

- Paid run approved by the user (≈ $0.40 estimated, ≈ $0.40 spent: $0.23 measured
  output plus ≈ $0.15 estimated input).
- F98–F104 and their target steps validated as listed.
- No `python.analysis.extraPaths` setting (Q2).
- 6.1 complete: findings F79–F104.

---

## Decisions for 6.2, 6.2b and 6.3 (session of 2026-12-03)

Each decision was presented with the verified facts, 2–4 options with pros and cons,
the same example under each option, what depends on it and a recommendation.

### D4 — what a Generator message stores and replays

- Facts: `Message.content` is "Message text" (its docstring) and holds plain text in
  team setup and reconfiguration, which keep control data in `metadata`; the interview
  stores the raw JSON reply there. `complete_structured()` returns a validated
  instance, not the raw text. `metadata` (`dict[str, JsonValue]`) holds
  `ready_to_generate` and `missing_mandatory_info`, and the turn rebuilds identically
  from `content` + `metadata` (probe).
- Options: A JSON in `content` (status quo, re-serialized); B text only; C text in
  `content`, turn state in `metadata`, the JSON rebuilt for the replay; D as C, text
  only replayed.
- **Chosen: C** (recommended). Displayable text and control state are separated, as in
  team setup; the completion signal is persisted (F85); the model's input is
  unchanged, while B and D would change its behavior in a way only paid runs measure.
- Depends on it: D3 (the `metadata` keys), 6.2b / F85 / F86 (restoring the completion,
  sub-question of C), F79 (tests of the exact replay), `_build_transcript()`.

### D1 — LLM-facing text in output models (cross-step: 6.3, 7.3, 8.5b)

- Facts (probes, `anthropic` 2.1.0 `transform_schema`): the whole class docstring
  becomes the schema `description`, `Attributes:` section included; each
  `Field(description=...)` is sent as is; the class name and field titles are sent;
  the SDK appends `{pattern: ...}` to `work_hours`. A `json_schema_extra` hook can
  drop the class description while the docstring stays in the code; an alias
  description nested in the schema survives it. The "Structured outputs" docs show
  models without any description and state that changing only descriptions does not
  invalidate the grammar cache.
- Options: A extend the exception (field meanings in the output model); B no LLM text
  in output models (docstring dropped from the schema, meanings in the `.md`); C
  meanings in the `.md`, parsed and injected into the schema at run time.
- First recommendation B (narrow exception, all LLM text in one place). The user
  asked what A really costs; the negatives reviewed: the class docstring leaks
  developer notes unless written for the LLM; one text for two audiences; duplicate
  descriptions if the `.md` keeps them; local models (step 10) may not show schema
  descriptions to the model — not checked; no `version` for text in Python. None
  blocking. Revised recommendation: A, which generalizes the step 5 exception rather
  than adding a new kind.
- **Chosen: A, with a boundary**: *text describing the shape and meaning of the data
  an LLM produces lives in the types (schema); text describing the task lives in the
  `.md` prompts.*

Implications, to carry out (6.3 unless stated):

1. Rewrite the rule in `.claude/CLAUDE.md` ("No prompt strings in Python source") and
   ARCHITECTURE §3: the boundary replaces the exception limited to `Literal` alias
   descriptions.
2. Record the decision: an amendment of ADR 0012 (its structured-outputs section
   already says the docstring and descriptions reach the model) rather than a new
   ADR — wording proposed to the user when written.
3. Output models: a class docstring written for the LLM (one or two sentences); a
   `Field(description=...)` on every field, except fields typed with a described
   `Literal` alias (a field description replaces the alias one, step 5); developer
   notes in the module docstring or comments. Exception to the `Attributes:`
   convention (Decisions log 2026-10-29) for output models only — applies in 6.4,
   7.4, 8.7.
4. Two tests per output model: every field has a description (or a described alias);
   the schema sent holds no developer note (e.g. no `Attributes:` in the class
   description).
5. Prompts: the sections describing fields (the extraction's "JSON schema" and
   "Field instructions", the interview's output-format bullets) leave the `.md`
   during the 6.3 audit; the `.md` keeps the task.
6. The same rule binds 7.3 (org generation output model — mind the SDK dropping a
   `description` next to a `$ref`, step 4b) and 8.5b (adjustments extraction).
7. Step 10.2: check that every provider client — Ollama included — shows the schema
   descriptions to the model; if one does not, its client adds the schema to the
   prompt.
8. D2 is shaped by it: for a field's meaning to have one source, the extraction
   output model and `BusinessContext` must share their field definitions.

### D3 — the output model of an interview turn

- Facts: `reply()` returns the dataclass `InterviewResponse` (not validated), `start()`
  the text only; the 12 item keys exist only in the `interview.md` table and the run
  used exactly them; a field description on a `list[Alias]` field and the alias
  description on `items` coexist (probe); enum values without spaces are not affected
  by the documented casing caveat.
- **D3a — chosen B** (recommended): one Pydantic model `InterviewTurn`, the turns'
  `output_type` and the return type of both `reply()` and `start()`; fields kept in
  today's order (`message`, `ready_to_generate`, `missing_mandatory_info`), so the
  replayed JSON (D4) is today's format. Rejected: `start()` returning `str` (loses the
  initial state), an internal model plus the public dataclass (two types).
- **D3b — chosen B** (recommended): `missing_mandatory_info: list[MandatoryItem]`,
  `MandatoryItem` a described `Literal` alias of the 12 keys; a test checks that its
  keys equal those of the `interview.md` table. The vocabulary is in the type, what
  each item means for the interview stays in the prompt (D1 boundary).
- **D3c — chosen A** (recommended): two model checks with constant messages at the
  model (`loc == ()`): `ready_to_generate` implies an empty `missing_mandatory_info`;
  `message` is not empty. Neither reaches the schema, so a violation surfaces after
  the paid call as `LLMOutputValidationError` (D5).

### D2 — the output model of the extraction

- Facts (probes): with `class BusinessContext(BusinessContextExtraction)` the subclass
  inherits fields, descriptions and `hide_input_in_errors` (errors still quote no
  value); the schema sent for the base holds its 15 fields only; the 3 own fields
  move to the end of the field order; the table drift test compares dictionaries, so
  order does not matter.
- **Chosen: A** (recommended), inheritance: `BusinessContextExtraction` (15 fields,
  described, class docstring written for the LLM) and `BusinessContext` adding `id`,
  `conversation_id`, `created_at`, built with
  `BusinessContext(id=..., conversation_id=..., created_at=...,
  **extraction.model_dump())`. Rejected: two classes kept equal by a test (two
  sources, against D1), composition (changes the domain shape, the table and org
  generation).
- Consequences: changing an extraction field changes the domain model and the table
  when its nullability changes (`SCHEMA_VERSION` + DDL fingerprint); the
  `BusinessContext` docstring documents its own 3 fields only (6.4); `InterviewTurn`,
  `MandatoryItem` and `BusinessContextExtraction` live in `generator/models.py`.

### F92 — the meaning of `work_hours` in `BusinessContext`

- Facts: every agent has its own `work_hours` (`None` = always active), read by the
  loop with `scheduler_interval_seconds` and `is_paused`; no agent-side code reads
  `BusinessContext` (the agent context message shows the agent's own window); org
  generation alone reads the field, as every agent's default.
- The user's questions (answered before choosing): when do the user's hours and the
  agents' windows differ — in the target case (a side business: agents work while the
  user is away), for agents that must finish before the user's window, for agents
  that follow third parties' hours (v0.2), when the user restricts the agents; they
  coincide only when the user wants to work in sync with them. A general agents'
  window as stored data has no run-time consumer and would be a second source of
  truth next to each agent's field; a constraint the user states belongs in text
  (`additional_context`). Agents gain from knowing the user's availability (blocking
  questions, approvals, deliverables timed for the window, v0.2 meeting slots), but
  none can read it today.
- Options: A one meaning (the user's availability), renamed `user_availability`; A′
  the same without renaming; B two fields; C the agents' window only.
- **Chosen: A** (recommended), with the minimal org generation change in 6.3:
  - `BusinessContextExtraction.work_hours` → `user_availability` (`WorkHours | None`):
    table column renamed, `SCHEMA_VERSION` 1 → 2, DDL fingerprint, conversions,
    tests, both smoke scripts, the extraction prompt, ARCHITECTURE §3;
  - the interview item asks when the user is reachable and can review; a constraint
    on the agents' hours goes into `additional_context` (6.3 prompt audit);
  - org generation in 6.3: only what the rename forces — `org_generation.py:212`
    labelled "User availability" and the matching rule line of `org_generation.md`;
    the rule itself (agents default to `null`, a window only when the role or a stated
    constraint justifies it, the user's availability given as context) → 7.3;
  - routed to Technical debt (agent loop / memory): how agents learn the user's
    availability and use it.

### D5 — retry policy on invalid structured output

- Facts: `complete_structured()` makes one call and never retries; an invalid complete
  reply raises `LLMOutputValidationError` with `output` and `errors` (location, type,
  message, no input). With constrained decoding only the rules outside the schema can
  fail: the D3c checks, and `user_availability`'s format and distinct bounds (probe:
  `string_pattern_mismatch`, `value_error` "start and end times must differ"). Today
  the interview retries 3 times on unparsable JSON with a correction string written in
  Python, the extraction never retries, org generation retries 3 times with Python
  strings too (`org_generation.py:401, 413`).
- **D5a — chosen B** (recommended): one retry with feedback (2 attempts at most) for
  the turns and for the extraction — an `assistant` turn holding the invalid `output`,
  then a `user` turn listing the failures (location and message), neither persisted;
  after the second attempt the error is raised (its form: D7). Rejected: no retry
  (against the Brief's edge case), 3 attempts (little gain after precise feedback),
  setting `user_availability` to `null` as a last resort (silently changes the
  meaning; the format is fixed through the prompt, F97).
- **D5b — chosen A** (recommended): the correction text lives in a prompt file (e.g.
  `prompts/generator/output_correction.md`), shared by turns and extraction; the code
  appends the failure list as data (concatenation, no templating). Org generation's
  Python correction strings → 7.3, same rule.
- Consequences: F88 resolved; tests assert the exact retry history (F79); the ADR 0012
  amendment of D1 also updates its sentence on the interview's retry loop.

### D6 — unknown keys in an LLM output (`extra`)

- Facts (probes): `transform_schema` sets `additionalProperties: false` whatever
  `extra` is — the schema sent is identical with `"ignore"` and `"forbid"`, so
  Anthropic's constrained decoding cannot produce an unknown key; with `"forbid"` an
  unknown key raises `extra_forbidden` located at the key's name, never its value;
  `BusinessContext` inherits the setting from `BusinessContextExtraction` (D2). The
  case becomes real in step 10 with a provider that does not enforce the schema.
- **Chosen: B** (recommended): `extra="forbid"` on the output models (`InterviewTurn`,
  `BusinessContextExtraction`, hence `BusinessContext`); an unknown key becomes an
  `LLMOutputValidationError` handled by the D5 retry. The validator enforces what the
  schema sent declares (same reasoning as D1: the type is the source). Rejected:
  `"ignore"` (silent loss, validator laxer than the schema), a warning naming unknown
  keys (code for an unreachable case), deferring to 10.2.
- Consequences: one test per output model (unknown key → error); `BusinessContext`
  becomes stricter than the other domain models, by inheritance.

### D7 — interview errors: types and messages (F87, F91)

- Facts: after 6.3 three kinds of failure remain — calling order (`reply()` before
  `start()` / `resume()`), unknown conversation at `resume()`, output still invalid
  after the D5 retry; the four JSON-parsing raise sites disappear.
  `LLMOutputValidationError`'s message names the output type, locations and error
  types, never a value. ADR 0012 §4: callers neither retry nor wrap refusals and
  truncations; its amendment says nothing of a final `LLMOutputValidationError`.
- **Chosen: A** (recommended): `InterviewError` stays the module's root;
  `InterviewNotStartedError(InterviewError)` for the calling order;
  `ConversationNotFoundError(InterviewError)` with a `conversation_id` attribute; the
  final `LLMOutputValidationError` propagates unchanged. Messages constant: no LLM
  text, no user data (a conversation id may appear). Rejected: built-in types
  (`RuntimeError` too broad, no root), one type with a `kind` attribute (branching on
  an attribute, wrapping hides the LLM error), the status quo with constant messages
  (does not fix F91).
- Consequences: F87 and F91 fixed by construction; a missing message at `resume()`
  (6.2, decision A) would also sit under `InterviewError`; the smoke script also
  catches `LLMOutputValidationError`; 7.3 and 8.5b follow the same convention.
- Noted at the user's request, out of scope: an async factory
  (`await GeneratorInterview.start(...)` returning a ready instance) would make the
  calling-order error impossible by design → Technical debt, FastAPI app.

### 6.2-A — a `message_ids` entry without a row at `resume()`

- Facts: `resume()` skips an id without a row silently (`interview.py:109-115`).
  `_persist_messages()` writes the messages and `message_ids` in one commit, so the
  interview never produces the state; nothing prevents it either (no foreign key, and
  `message_ids` is a JSON array no foreign key could check). Probe (mocked client,
  real prompts, production factories): 6 messages, the 4th (a Generator reply)
  deleted → the `DELETE` is accepted, `resume()` raises nothing and reloads 5, the
  next request sends `user, assistant, user, user, assistant, user` (the two `user`
  turns merged by the SDK, so the model sees no gap). Read in the code: the gap is
  permanent (the next `reply()` copies `message_ids`, missing id included) and the
  extraction transcript loses the message too. The `db/convert` convention: "repair
  nothing".
- Options: A skip silently (status quo); B skip with a WARNING log (ids and count,
  never content); C raise `ConversationCorruptedError(InterviewError)`.
- **Chosen: C** (recommended): `ConversationCorruptedError(InterviewError)` with
  `conversation_id` and `missing_message_ids` attributes, constant message (ids, no
  content), raised before any LLM call. An id without a row means the database
  contradicts its own index; A and B would build the `BusinessContext`, hence the
  generated org, from an incomplete transcript without anyone knowing. Rejected: A
  (against "repair nothing"), B (same wrong data; nobody reads the logs of a local
  single-user app).
- **Timing** (agreed): `ConversationNotFoundError` (D7) moves forward from 6.3 to 6.2,
  so that `resume()`, which raises both, is rewritten once; `InterviewNotStartedError`
  stays in 6.3.
- Consequences: the 6.2-B query also reports the missing ids; 6.2b-C can trust the
  last reloaded message; one test (deleted row → error naming the ids, no LLM call);
  the smoke script catches the new errors through `InterviewError`.

### 6.2-B — writing `message_ids` through `db/convert` (F48, F90)

- Facts (probes, SQL counted with a `before_cursor_execute` listener):
  - **Correction to F90's premise**: the identity map holds weak references
    (`_WeakInstanceDict`). `session.get()` runs no SQL only while something keeps the
    row object alive; the interview keeps nothing after `add()`, so `session.get()`
    alone would still run a `SELECT` at every write. The `conftest.py` docstring
    already says so ("while a test holds a reference").
  - `merge()` with the row not held: `SELECT` then `INSERT` or `UPDATE`; with the row
    held: `UPDATE` only, and it returns the held object. The `UPDATE` sets the changed
    column only (`SET message_ids=?`).
  - A `rollback()` that discards a flush expires the held row; the next `merge()`
    reloads it (`SELECT`, `UPDATE`), same object, right value. A `rollback()` with
    nothing pending expires nothing.
  - `WHERE id IN (...)` walks the primary key index (`EXPLAIN QUERY PLAN`: `SEARCH
    messages USING INDEX sqlite_autoindex_messages_1`): rows come back sorted by id,
    not in `message_ids` order.
- Not an option: `resume()` reads the messages with one `IN` query, maps id → row and
  walks `message_ids` in order; a missing id raises `ConversationCorruptedError`
  (6.2-A). For TDD: with `uuid4` ids, an order test on 4 messages misses the "no
  reordering" mutation 1 time in 24 → the test fixes decreasing ids (`monkeypatch`).
- Options: A `merge(conversation_to_table(conv))` at every write, nothing held (plan
  T7 decision 5); B the same `merge()`, the instance keeping the returned row; C the
  row kept and one column copied from `conversation_to_table()`; D a new column
  helper in `db/convert` with `session.get()`. Example (`start()` + 10 `reply()` =
  21 writes): status quo and A 21 `SELECT`s, B 1, C 0, D 21.
- **Chosen: B** (recommended): `self._conversation_row` holds what `merge()` returns,
  set by `start()` and `resume()`; one code path (`merge()` everywhere, `start()`
  included: one `SELECT` per interview). Fixes F48 (JSON only in `db/convert`,
  through the existing function) and F90 (no repeated `SELECT`) with no new API and
  no assumption on which columns change; correct after a `rollback()`. The held row
  is a handle for the session, never read: `_conversation` stays the source of
  truth. Rejected: A (F90 not fixed), C (assumes only `message_ids` changes), D (a
  function outside the "one model ↔ one row" convention, `SELECT` every time).
- Consequences: the F90 test counts queries (no `SELECT` on `conversations` after
  `start()`); F30 (read-modify-write with concurrent writers) stays in Technical debt.

### 6.2b-C — state after a failed call, completion (F85, F86)

Split in two parts presented one after the other: C1, a failed turn call; C2, the
completion and the extraction.

#### C1 — state after a failed turn call

- Facts: `start()` calls the LLM before the conversation exists, so a failure stores
  nothing; `reply()` commits the user message before the call and appends it to
  `_messages`. Probe (refusal on a `reply()`, then the caller sends the same text
  again): 3 messages stored and 3 in memory after the failure; the retry sends `user,
  assistant, user, user`, the last two with the same text — the SDK merges
  consecutive turns (`message_create_params.py:56`), so the model gets the text twice
  in one turn. Failures of a turn after 6.3: the three `LLMResponseError` kinds,
  `LLMOutputValidationError` after the D5 retry, SDK transport errors, cancellation.
  A call lasts ≈ 10 s on average (paid run 1).
- Options: A status quo (user message committed before the call, kept on failure);
  B atomic turn (request built from `_messages + [user]`, user message and reply
  committed together after success, nothing stored nor kept in memory on failure);
  C commit before the call plus a pending state (`retry()`, `reply()` refused while a
  message waits, `resume()` detecting it). Rejected without a table: commit then
  delete on failure (B's result in two transactions; a crash in between leaves A's
  state).
- **Chosen: B** (recommended): the rule `start()` already follows, extended to
  `reply()` — a turn is all or nothing, the stored interview holds complete
  exchanges, and retrying means sending the same text again. A's duplicate is a trap
  for any natural caller (a "Retry" button); C fixes it at the cost of a state, a
  method and an error, to protect a few seconds of input the UI keeps anyway.
- Consequences: one write per `reply()` (one `merge()`, 11 `UPDATE`s instead of 21 in
  the 6.2-B example); a stored conversation never ends with a user message; tests: a
  turn error leaves the database and `_messages` unchanged, and resending the same
  text sends one user turn. Out of this step: the UI keeps the text of a failed turn
  → Technical debt, FastAPI app / onboarding route.

#### C2 — completion and extraction

**Q&A — what is "the `business_contexts` row"?** Correction to the presentation: the
term was used without being defined. `business_contexts` is the SQLite table defined
by `BusinessContextTable` (`db/tables.py:172`), the stored form of the Pydantic
`BusinessContext` (ADR 0002); a row is one stored `BusinessContext`, written by the
interview when the extraction succeeds (`interview.py:95-96`). Its `conversation_id`
column holds the id of the interview that produced it. "Source = the row" means that
`resume()` learns whether the interview is finished by looking for a row whose
`conversation_id` is the resumed conversation's id (one `SELECT`), rather than by
reading `ready_to_generate` in the `metadata` of the last Generator message (already
loaded, no query): the first proves that a `BusinessContext` exists — the very
question of F85 —, the second only that the Generator concluded. A `UNIQUE`
constraint on that column would make SQLite itself refuse a second row for the same
conversation (`IntegrityError` at commit); none exists today.

- Facts: `_completed = True` is set before the extraction (`interview.py:92-94`), so a
  failed extraction is never run again (F86, probe b), while the closing turn is
  already committed; `_completed` lives in memory only, so a resumed, completed
  interview creates a second `BusinessContext` (F85, probe a). The `metadata` flag
  (D4) says the Generator concluded, not that the extraction succeeded.
  `business_contexts.conversation_id` has no constraint (no `unique` nor index in
  `db/tables.py`). Org generation receives a `BusinessContext` object; the table's
  only reader is the smoke script (`rows[0]`). The Brief says nothing of what follows
  the conclusion; adjustments go through team setup (step 8).
- **C2a — where the extraction sits. Chosen: A** (recommended): in the closing turn —
  turn call, extraction call, then one commit (user message, reply,
  `BusinessContext`); a failed extraction stores nothing, and retrying means sending
  the same answer again (C1). No intermediate "concluded without context" state is
  ever stored; no new API; F86 fixed by construction. Cost: a retry also runs the
  turn call again, and the model may not conclude again (the interview then goes on,
  unbroken). Rejected: B (turn committed, then a public idempotent `finish()`: an
  intermediate state to store, expose after `resume()` and retry, two paths for every
  caller), C (retry at the next concluding `reply()`: depends on the model concluding
  again).
- **C2b — a `reply()` after the conclusion. Chosen: A** (recommended): refused with
  `InterviewCompletedError(InterviewError)` (D7 convention, constant message), before
  any LLM call; F85 fixed by construction. Rejected: B (allowed without extraction:
  paid turns whose content never reaches the `BusinessContext`).
- **Restored state — chosen: the row**: `resume()` sets the completion when a
  `business_contexts` row has the conversation's id (one `SELECT`). Under C2a = A the
  `metadata` flag says the same; the row answers F85's question directly.
- **`UNIQUE` on `business_contexts.conversation_id` — chosen: yes, in 6.3**, with the
  F92 rename (one `SCHEMA_VERSION` bump to 2): "one interview gives one context" is a
  domain rule the database then enforces whatever the writer. First such constraint
  in `db/tables.py`.
- Consequences: tests — a failed extraction leaves the database and memory unchanged,
  then resending creates one context (F86); `resume()` of a completed interview then
  `reply()` raises `InterviewCompletedError` without an LLM call (F85); the current
  duplicate test is rewritten; in 6.3 a test that the database refuses a second row.
  Out of this step: how the onboarding route gets the `BusinessContext` and the
  completion after `resume()` (which returns nothing) → Technical debt, FastAPI app /
  onboarding route, with C1.

### F101 — checking the prompts' behavior

- Facts: unit tests mock the client, so they check what the code sends, never what
  the model answers; only a real call checks a prompt instruction. The smoke plays one
  nominal English scenario (the name given at turn 1, "yes" to every closing
  question) and checks no field (F99). Changed in 6.3 and exercised by no scenario:
  F93 (founder's name), F94 (user's language), F96 ("no" to the third closing
  question, new information during the closing). Visible in the nominal run: F95,
  F102, F103, F104. Paid run 1: ≈ $0.40 for one full interview; F93 and F96 need the
  closing and the extraction, i.e. a full interview each. One run is one sample of a
  non-deterministic model: it shows the prompt *can* behave, not that it does every
  time; an eval repeats each scenario N times and measures a pass rate per check.
  Step 10.1 already plans to run the smoke scripts per provider, and its per-call
  traces are to be reused for evals; no eval harness is planned.
- Options: A smoke scenarios in 6.3 only (a `--scenario` argument, e.g. `alex`, `fr`,
  `noname`, `closing-no`; automatic checks on stable facts — `BusinessContext`
  fields, the turn where `ready_to_generate` becomes true —, human reading for the
  rest; each played once in the second paid run); B an eval in step 10 only; C both.
- **Chosen: C** (recommended): a step that fixes a behavior checks it at least once,
  hence the scenarios in 6.3; reliability (N runs, several providers) needs the step
  10 tooling, which reuses the same scenarios. Rejected: A (one sample, no
  reliability nor provider measure), B (the 6.3 prompt fixes left unchecked until step
  10).
- Consequences: the second paid run plays ≈ 4 interviews (≈ $1.60 estimated from run
  1, to confirm before the run); F99's field checks use the same mechanism; the smoke
  script grows (helpers into `scripts/_common.py` beyond 400 lines; duplicated helpers
  stay in 8.6); routed to 10.1: turn the interview smoke scenarios into an eval.
  Not now: starting a scenario from a stored conversation through `resume()` to pay
  only the closing — that prefix would come from the old prompt.

### End of the decision session (2026-12-03)

Part 2 settled 6.2-A, 6.2-B, 6.2b-C (C1, C2) and F101. Every finding of 6.1 now has a
decision and a target sub-step: 6.2 → F80, F81, F84, F90, F98, plus 6.2-A and 6.2-B;
6.2b → F85, F86 (C1, C2); 6.3 → F79, F82, F83, F87–F89, F91–F97, F99–F104 and the
implications of D1, D2, D3, D5, D6, D7, F92, plus the `UNIQUE` constraint of C2.

---

## 6.2 and 6.2b — implementation (2026-12-08)

Implemented with TDD as decided above, with no deviation from the decisions. Each
block's tests, reds, mutations and file sizes are recorded in `PROJECT_STATE.md`
(Last session of 2026-12-03, subsections "Block 6.2.1" to "Block 6.2b.3"); only
the outcome is summarized here.

| Sub-step | Commit | Change | Findings |
| --- | --- | --- | --- |
| 6.2 block 1 | `b233200` | Tests read what SQLite committed; resumed history checked in order | F80, F81, F84 |
| 6.2 block 2 | `67715ed`, `1c086ca` | `ConversationNotFoundError`, `ConversationCorruptedError`; one `IN` query reordered by `message_ids` | 6.2-A, 6.2-B |
| 6.2 block 3 | `79ea9eb` | The conversation written with `merge(conversation_to_table(...))`, the row kept | F48, F90 |
| 6.2 block 4 | `9786e63` | Smoke database built with the production factories | F98 |
| 6.2b block 1 | `404a9d4` | Atomic turn: user message and reply committed together after the call | C1 |
| 6.2b block 2 | `2852dc7` | Extraction inside the closing turn's commit | F86 |
| 6.2b block 3 | `7220aca` | `InterviewCompletedError`; completion restored at `resume()` | F85 |

Left for 6.3, as agreed:

- A failing commit is not handled: the session then needs a `rollback()`. The
  `UNIQUE` constraint of 6.3 makes it reachable and testable; until then the mutation
  "memory updated before the commit" survives, since no test can make a commit fail.
- `interview.py` is at 316 lines (300 = review trigger); its split is decided in
  6.3, which rewrites most of the module.

---

## 6.3.0 — Prompt audit and decisions (2026-12-08)

Block 6.3.0 of the validated 6.3 plan: the `claude-api` skill's `prompt-audit` on the two
interview prompts, then one decision session. No code changed.

### Audit — method and assumptions

- Method: `shared/prompt-audit.md` of the `claude-api` skill (inventory, provenance,
  pattern scan, report, proposed diff). Claims checked in the official docs ("Prompting
  best practices", "Prompting Claude Opus 5.5", "Preserved thinking", "Prefix checks on
  thinking blocks") and in the repository.
- Scope: `interview.md`, `extract_business_context.md`, and the request-building code
  (`generator/interview.py`, `llm/anthropic_client.py`). Out of scope: `org_generation.md`
  (7.3), `agent/*.md` (8.5c).
- Target model: `claude-opus-5-5` (the router's `_GENERATOR_MODEL`), effort `medium`.
- Provenance: both prompts written on 2026-05-22 (`75ec85f`, `71e9901`) for Claude Opus
  4.7; only `model_hint` changed since (`a7e1fa4`, step 3).

### Audit — findings

Confidence: high = documented or contradicted by the repository; medium = documented
technique or behavior observed in run 1; low = heuristic (flag only).

| # | Location | Finding | Conf. | Outcome |
| --- | --- | --- | :-: | --- |
| A1 | `interview.md:15-27`; `interview.py:191-225` | JSON-forcing stack: "without exception… a single valid JSON object", "Produce nothing outside the JSON object", `json.loads` retry loop | High | Structured outputs (D3, D5), 6.3.5 |
| A2 | `interview.md:23-25, 76` | Field meanings in the prompt | High | Moved to `InterviewTurn` descriptions (D1) |
| A3 | `extract_business_context.md:13-68` | Output format, hand-written schema, field instructions, defaults | High | Structured outputs + `BusinessContextExtraction` descriptions |
| A4 | `extract_business_context.md:51-52, 70` | "infer from the delegation discussion" vs "Do not invent or infer" | High | Task text rewritten (H12) |
| A5 | `interview.md:80` | Kickoff called "system" while sent as `user`; "Hello." written twice | High | Rewritten (H2) |
| A6 | `interview.md` | v0.1 limits never stated; `:53` "shapes agent integrations" | High | F95 |
| A7 | `interview.md` | Unrequested legal and tax advice with figures | Medium | F103 |
| A8 | `interview.md` | Team composition announced | Medium | F102 |
| A9 | `interview.md:29-33, 78-82` | Opening turn cannot be in the user's language | Medium | F94 |
| A10 | `interview.md:56-65` | Closing questions quoted in English; "no" unspecified | Medium | F96 |
| A11 | `interview.md:23` | "plain text" stated negatively, in a markdown-heavy prompt | Medium | F104 |
| A12 | `interview.md:43` | Founder's name never asked | Medium | F93 |
| A13 | `interview.md:52`; `extract_business_context.md:60-61` | Availability: two meanings, no days nor windows | Medium | F92, F97, item key |
| A14 | `interview.md:74` | "Be warm and professional" (generic virtue) | Low | No change |
| A15 | `interview.md:67-76` | Behavioral bullets without reasons | Low | Absorbed by F104 (prose) |
| A16 | `extract_business_context.md` | Generator suggestions could be read as facts | Low | One sentence in H12 |
| A17 | `interview.py:304-316` | Transcript without XML tags | Low | No change |

Request side (group 4): effort explicit, `max_tokens` 16,000 (run 1 maximum 1,747),
adaptive thinking with summarized display, no prefill, no sampling parameters, `system`
fixed per conversation. Flags: no refusal fallback (ADR 0012 §5, step 10), no prompt
caching (10.1), thinking blocks never sent back (F106 below).

### Q&A — structured outputs and other providers

**Q — Do A1–A3 also work if the interview later runs on OpenAI or Google?** Designed for
it, checked in their docs only, verified in step 10.2. The ADR 0012 amendment (step 4b)
records that OpenAI and Gemini document the same capability, implemented by their
clients in step 10. Step 4b docs check: OpenAI strict mode accepts `pattern`, `minimum`
and `maximum` and requires every field; `pattern` was not found in Gemini's docs. The
D3c and D5 checks run in Pydantic whatever the provider; D6 turns an unknown key into a
retried error; D1 implication 7 makes a client add the schema to the prompt when its
provider does not show descriptions. Not checked at all: Ollama structured outputs
(the offline case, already a 10.1 contradiction to settle). No new decision.

### F93 — the founder's name

- Facts: `founder_name: str` is required, non-null, `NOT NULL` in the table; the prompt
  never asks for it (run 1 got it because the scenario volunteered it); its only reader
  at run time is `org_generation.py:197` (`Founder: …`); D3c blocks the conclusion
  while an item is missing.
- Options: A ask the name, field required; B ask the name, field nullable; C extraction
  rule only.
- First recommendation B: with a required field, a user who refuses forces an invented
  value, against the "no invented fact" rule of H12.
- **The user questioned it**: why not A — games require a name at start, and the user
  may give a nickname or a first name. Re-examined: B's objection assumed the field
  holds the user's real full name; defined as "the name the user chose to be called
  by", a value is never invented, D3c blocks the conclusion without it as a game's form
  does, and readers keep a non-null name. Residual risk: the model concludes without a
  name (smoke `noname` checks it). No non-blank constraint: at extraction it could only
  push the model to invent.
- **Decided A**: `identity` covers the name the user wants to be called by (full name,
  first name or nickname) and the business name if any, both asked early with the
  reason; the interview does not end without the first. Field description: the name the
  user chose to be called by. `founder_name` not renamed; the column stays `NOT NULL`.

### F97 — the shape of `user_availability`

- Facts: `WorkHours` is one `HH:MM-HH:MM` window; ARCHITECTURE §3 shares it with
  `AgentSpec` because org generation copies the value into every agent, a copy F92 ends
  only in 7.3; the only reader is org generation's context message (LLM text); run 1
  lost "weekdays only"; `None` meant both "always available" and "not discussed", the
  second impossible at the conclusion (item mandatory, D3c).
- Options: A one `WorkHours` window, days and other windows in `additional_context`;
  B free text (no validation; an agent copy before 7.3 would raise a raw
  `ValidationError` after the paid call); C `list[Window]` (a format designed before any
  consumer, a nested model behind a `$ref`).
- **Decided A**: the main recurring window (the one covering most days) in the field;
  days and other windows in `additional_context`; `None` = no regular window (always
  available or irregular), details in `additional_context`. Routed: the structured shape
  joins the Technical debt entry on how agents learn the user's availability.

### F102 — the team announced during the interview

- Facts: run 1 announced two agents while the context listed four domains; org
  generation receives only the context message built from `BusinessContext`
  (`org_generation.py:376`), never the transcript; the user reviews each agent right
  after generation (ADR 0006); the interview collects, org generation designs.
- Options: A no team announced, the delegated domains recapped; B a `proposed_team`
  field (team designed twice, schema change, reconciliation in 7.3); C status quo.
- **Decided A**: no number of agents nor agent names; the recap names the delegated
  domains, which are what org generation receives. The 7.3 check "the team the
  interview announced matches the generated one" is removed.
- **Extension (correction to the presentation)**: found while reading the role-play for
  F103 — the prompt's guideline example names an agent ("how your Finance agent will be
  configured", `interview.md:70-71`), and the role-play speaks of "votre agent Finance",
  "votre agent Commercial". Confirmed by the user: speak of domains, not agents ("the
  finance side of your team"). The role-play spec stays unchanged (historical example).

### Availability item key of `MandatoryItem`

- Facts: keys name interview topics, not fields (`identity`, `autonomy`, `delegation`);
  the key appears in `missing_mandatory_info`, in the stored `metadata` (no DDL effect)
  and in the smoke output; `work_hours` carries the ambiguity F92 removes.
- Options: A keep `work_hours`; B `availability`; C `user_availability`.
- **Decided B** (`availability`): the style of the other keys, no reference to working
  hours.

### F94 — the language of the opening turn

- Facts: `start()` takes no argument and sends the kickoff as a `user` turn, so the
  opening is written before any user text; the Brief: language from the user's first
  message, English if ambiguous, "adapt next turn"; the role-play opens in French; no
  caller knows the user's language today.
- Options: A English opening saying the user may answer in their language, switch at
  the user's first message; B a language passed to `start()`; C a first turn asking the
  language.
- **Decided A**; B routed to the Technical debt entry on the onboarding route (it knows
  the interface language).

### F96 — the closing sequence

- Facts: three questions quoted in English, "exact order"; ready only after a positive
  answer to the third; a "no" and new information unspecified; the "yes" is final
  (`InterviewCompletedError` since 6.2b; adjustments in team validation, ADR 0006).
- Options: A after a "no", collect then ask question 3 again; B collect then replay the
  three questions; C status quo.
- **Decided A**: questions given by their intent, asked in the interview's language; new
  information in questions 1–2 taken into account (one follow-up if vague); before
  question 3, one sentence says the team is generated after the "yes" and each agent is
  then reviewed; a "not now" leaves the interview open.

### Order of the session (the user's remark)

The user noticed F95 came after F96 while the plan listed "F94–F96". Correction to the
presentation: the audit summary had moved F95 among the texts to validate without saying
it departed from the plan. No dependency between the two; F96's decision stands.

### F95 — the v0.1 limits

- Facts: `.claude/CLAUDE.md` "No real-world execution in v0.1"; the prompt never says it
  and its `existing_tools` row says "shapes agent integrations"; run 1 promised real
  tools and account connections; the role-play states the limits when the topic comes up
  (lines 206-208).
- Options: A state them at least once when answers touch sending, publishing, payments
  or the user's tools; B also in the opening; C context only.
- **Decided A**; the `existing_tools` row loses "integrations".

### F103 — legal, tax and financial advice

- Facts: run 1 volunteered figures (social contributions, exclusivity rules, revenue
  targets); the role-play answers a direct question on the legal status and volunteers a
  regulatory figure (~77,700 €/year); nothing in Adjents checks a figure; the extraction
  records the user's statements, not the Generator's suggestions.
- Options: A no advice, no figure; B a brief general answer when asked, no figure,
  pointing to the competent source, nothing volunteered; C status quo.
- **Decided B**, with the reason given to the model: nothing checks a figure and the user
  may act on it.

### F104 — the format of `message`

- Facts: "plain text" asked negatively in a markdown-heavy prompt; run 1 used bold and
  emoji; the docs ("Control the format of responses"): say what to do, give the reason,
  match the prompt's style; no onboarding view exists and no markdown renderer is
  installed; team setup's `agent/intro.md:28` already asks for plain text.
- Options: A plain text, stated positively with its reason; B light markdown rendered by
  the UI; C defer.
- **Decided A, without emoji**: the `message` description says the chat window shows
  plain text; the behavior sections of `interview.md` are rewritten in prose, the item
  table stays a table. Paid run 2 checks it automatically (no `**`, no `#`, no line
  starting with a dash).

### S — the split of `interview.py`

- Facts: 316 lines; 6.3 removes ≈ 60 and adds ≈ 60, so ≈ 300–320 after 6.3 and
  ≈ 370–400 after the 6.4 docstrings (estimates); the D5 policy has three planned users
  (interview, 7.3, 8.5b in `agents/`); ADR 0012: retrying "stays each caller's policy".
- Options: A one module; B the errors in `generator/interview_errors.py`; C the retry
  helper in `llm/`; D B and C.
- **Decided C**: a provider-neutral retry-with-feedback helper in `llm/` (the correction
  text passed in, no prompt loading there), with its own test file; `interview.py` keeps
  one responsibility (≈ 325–355 lines after 6.4); 7.3 and 8.5b reuse it; the ADR 0012
  amendment states that callers opt into it.

### F105 — SQL errors quoting user data

- Probes (scratchpad): `make_engine()` calls `create_async_engine(async_url)` only
  (`db/engine.py:142`); a failed commit raises an `IntegrityError` whose message quotes
  the SQL parameters, i.e. business data, and leaves the session in
  `PendingRollbackError` until `rollback()`; with `hide_parameters=True` the message
  names the constraint only ("UNIQUE constraint failed: messages.id") plus "[SQL
  parameters hidden due to hide_parameters=True]", the values staying on `exc.params`.
- Options: A `hide_parameters=True` in `make_engine()` now; B route to the FastAPI app's
  logging; C status quo.
- **Decided A**, in block 6.3.3, with a test in `test_db_engine.py`: the rule of
  `hide_input_in_errors`, for every caller of the engine.

### E — the error of a failed commit in the interview

- Facts: memory is updated only after a successful commit (6.2b); the `UNIQUE`
  constraint fails when two instances of one conversation both conclude; other failures
  are infrastructure, like the LLM transport errors that propagate unwrapped; matching
  SQLite's message text would be brittle.
- Options: A rollback, re-raise unchanged; B rollback, wrap everything in an
  `InterviewPersistenceError`; C rollback, then `InterviewCompletedError` when a context
  now exists for the conversation (one `SELECT`, failure path only), else re-raise.
- **Decided C**. Tests in 6.3.3: an existing context gives `InterviewCompletedError`,
  nothing stored, the session usable, the instance marked complete; another commit
  failure gives a rollback, unchanged memory and the error propagated.

### F106 — thinking blocks never sent back

- Facts (docs "Preserved thinking", "Prefix checks on thinking blocks"): Claude can build
  on its earlier reasoning when the thinking blocks are sent back, billed as input; the
  neutral contract (ADR 0012) carries text only, so each turn starts without it; sending
  blocks back requires every earlier assistant turn exactly as returned, while D4
  rebuilds the JSON; the benefit is unmeasured.
- Options: A route to step 10 (measure with the scenario eval, decide the contract with
  `LLMClient`); B implement in 6.3; C never send them back.
- **Decided A**, with the constraint on D4 recorded in 10.2.

### Findings — block 6.3.0

| # | File:line | Category | Sev. | Finding → recommendation | Step |
| --- | --- | --- | :-: | --- | --- |
| F105 | `db/engine.py:142` | Security (data) | 🟠 | SQL error messages quote the statement's parameters (business data) → `hide_parameters=True` in `make_engine()` | 6.3.3 |
| F106 | `llm/anthropic_client.py` (`_extract_text`), `generator/interview.py` (`_build_llm_messages`) | LLM contract | 🟢 | Thinking blocks are never sent back, so each turn loses the earlier reasoning → measure, then decide the contract; replayed turns must then equal the returned text (D4) | 10.1, 10.2 |

### End of block 6.3.0 (2026-12-08)

Every finding routed to 6.3 has a decision. Changes to the 6.3 plan: 6.3.2 has no
founder change (F93 A); 6.3.3 also carries F105 and E; 6.3.5 writes the retry helper in
`llm/` (S); the prompt texts follow F93–F97, F102–F104 and the audit (H2, H12).

---

## 6.3.1 — The D1 rule in the texts (2026-12-08)

Block 6.3.1 of the 6.3 plan: the rule "No prompt strings in Python source" rewritten along
the D1 boundary before the output models of 6.3.4 exist. Commit `4042ec6`; no behavior
changed (two code comments corrected, F107).

### Where the rule is stated (grep of `.claude/`, `docs/`, `backend/`, READMEs)

| Place | Outcome |
| --- | --- |
| `.claude/CLAUDE.md`, "What NOT to do" | Rewritten: task text in the `.md` prompts, data meaning in the output types |
| ARCHITECTURE §3, `Literal` convention bullet | Exception sentence replaced by a pointer to a new paragraph "LLM output types" |
| ARCHITECTURE §9, opening | One sentence: the meaning of LLM-produced data is not prompt text (§3) |
| ARCHITECTURE §12, Backend | New bullet: the two tests per output type |
| `prompts/loader.py` module docstring | Unchanged: "prompts" there means task text, still true |
| Interview and org generation specs; reviews of 2026-10-29 and 2026-12-01 | Historical, unchanged |
| Decisions log, 2026-12-02 line | Historical; superseded by the D1 line of 2026-12-03 |

No production code calls `complete_structured()` yet, so no output type exists; the only
LLM text in Python today is the description of `TaskPriority`, `TaskComplexity` and
`ReasoningTier`, plus retry correction strings that break the old rule as well as the new
one (routed below). The `Attributes:` convention is stated only in the Decisions log
(2026-10-29); the exception for output types is now in ARCHITECTURE §3.

### Probe — field and alias descriptions (`anthropic` 2.1.0, `transform_schema`)

| Field type | Schema sent |
| --- | --- |
| `A` (the described alias alone) | The field description replaces the alias description |
| `list[A]` | Both kept: the field's on the array, the alias's on `items` |
| `A \| None` | Both kept: the field's next to `anyOf`, the alias's inside it |

### Decisions — block 6.3.1 (2026-12-08)

Wording proposed in English, approved by the user as proposed.

- **Where the two tests per output type live — A, §12** (recommended), with "Tests: §12"
  in §3. Rejected: §3 (mixes model conventions and test strategy), `.claude/CLAUDE.md`
  (kept short; would duplicate ARCHITECTURE).
- **The reference — A, "ARCHITECTURE §3; ADR 0012"** (recommended): ADR 0012 exists, its
  2026-11-30 amendment already says the docstring and field descriptions reach the
  model, and its 6.3.5 amendment will add the decision without another edit of the
  references. Rejected: §3 alone then an edit in 6.3.5 (an edit to remember in two
  files), the Decisions log (moves to `docs/decisions/log.md` in the interlude).
- **F107 — A, fixed in the same commit** (recommended): `tasks/models.py` and
  `agents/models.py` comments now forbid a field description only on a field typed by
  the alias alone. Rejected: routing to 7.4 / 8.7 (6.3.4 would read a comment forbidding
  the description `list[MandatoryItem]` needs), leaving them.
- Approved addition: a field description also says what `None` means for a nullable
  field (follows the F93 and F97 descriptions; no earlier decision stated it).

### Findings — block 6.3.1

| # | File:line | Category | Sev. | Finding → recommendation | Step |
| --- | --- | --- | :-: | --- | --- |
| F107 | ARCHITECTURE §3; `tasks/models.py:43-44`; `agents/models.py:107` | Documentation | 🟢 | "A field using an alias adds no description" is too broad: only a field typed by the alias alone loses it (probe); `list[MandatoryItem]` needs its own → state the exact case | 6.3.1 (fixed) |

### Routed — block 6.3.1

- Python retry correction strings: `interview.py:208` → 6.3.5 (planned);
  `org_generation.py:390, 401, 414` → 7.3 (its item cited 401 and 413 only);
  `team_setup.py:707`, `reconfiguration.py:134` → 8.5b, named in its item.
- ARCHITECTURE §3 `BusinessContext` ("from the JSON returned by the prompt", the sketch)
  → 6.3.4 / 6.3.5 with D2 and structured outputs; its copy-into-agents lines → 6.3.2
  (planned).
- D6 (`extra="forbid"`) is in no ARCHITECTURE convention → one bullet in "LLM output
  types" in the 6.3.4 commit, with the code it describes.

---

## 6.3.2 — Schema (2026-12-08)

Block 6.3.2 of the 6.3 plan, with TDD: the `UNIQUE` constraint of 6.2b-C2 (commit
`f21b4c4`), then the F92 rename (commit `4768a68`). No founder change (F93 A).

### Probes — block 6.3.2

| # | Question | Result (SQLModel 0.0.48, SQLAlchemy 2.1.6) |
| --- | --- | --- |
| a | `Field(unique=True)` vs `__table_args__ = (UniqueConstraint(...),)` | Same DDL, `UNIQUE (conversation_id)` inside `CREATE TABLE`; a second row raises `IntegrityError` "UNIQUE constraint failed: <table>.conversation_id" |
| b | A table class built with an unknown keyword (`user_availability=` before the rename) | Dropped silently: no error, the real column keeps `None` |

### `UNIQUE` on `business_contexts.conversation_id` (`f21b4c4`)

- Red: the new test (two rows on two conversations committed, a third on the first
  one) failed with `DID NOT RAISE IntegrityError`; its `match` names the column, so a
  primary key collision cannot pass it.
- `Field(unique=True)` (style of `Field(primary_key=True)`): the test passed and the DDL
  fingerprint test failed, version 1 with a new hash — the ADR 0014 guard at work.
- `SCHEMA_VERSION` 1 → 2, fingerprint pinned; `tables.py` docstrings and the ARCHITECTURE
  §3 sketch name the constraint.

### The `user_availability` rename (`4768a68`)

- Scope: `BusinessContext` only. `AgentSpec.work_hours`, `agent_specs`, the agent
  context, team setup and the agents' JSON of org generation keep `work_hours` (each
  agent's active window).
- Red: tests renamed first (5 files); 41 failures and 21 errors, all from
  `work_hours — Field required` on `BusinessContext`. `test_db_tables.py` stayed green
  although its valid row already used the new key → probe b → F108.
- Renamed: model, table, conversions, the extraction prompt (key and instruction),
  org generation's label "User availability" and its rule line (the copy into every
  agent stays until 7.3), both smoke scripts, ARCHITECTURE §3. The meaning of `None`
  (F97) comes with the 6.3.4 descriptions.
- New test: the org generation context message labels the availability as the user's
  (two cases). A first version read `call_args.kwargs["messages"]` while `messages` is
  passed positionally — a test error, fixed. Mutation "Work hours" label back: both
  cases fail.
- Version kept at 2 (no version 2 database outside the branch), fingerprint pinned
  again.
- Tests: 846 → 863 (1 `UNIQUE`, 14 F108, 2 label).

### Decisions — block 6.3.2 (2026-12-08)

- F108 — A, in the rename commit (recommended): a test that the keys of each valid test
  row equal its table's columns; red for `BusinessContextTable` only before the column
  rename. Rejected: routing it to 6.4 or later.

### Findings — block 6.3.2

| # | File:line | Category | Sev. | Finding → recommendation | Step |
| --- | --- | --- | :-: | --- | --- |
| F108 | `test_db_tables.py` (`_VALID_ROWS`) | Missing test | 🟢 | A table class drops an unknown keyword silently (probe b): a misspelt or stale key in a valid test row leaves a nullable column at `None` unnoticed → check each row's keys against its table's columns | 6.3.2 (fixed) |

---

## 6.3.3 — A failed commit (2026-12-08)

Block 6.3.3 of the 6.3 plan, with TDD: F105 (commit `d5d37a8`), then decision E and F109
(commit `00367a1`).

### Decisions — block 6.3.3 (2026-12-08)

- **Q1 — when E looks for an existing context. Chosen: A** (recommended), only when the
  failed write carried a business context: only a closing turn can break "one context per
  conversation". Example: instance 1 concludes, then an ordinary turn of instance 2 fails
  on a message id collision — A raises the `IntegrityError` naming `messages.id`; B (a
  `SELECT` after every failure, E to the letter) would raise `InterviewCompletedError`
  and hide the real cause.
- **Q2 — one commit or two. Chosen: A** (recommended), two: `fix(db)` for F105, which
  holds for every caller of the engine, then `fix(interview)`. Rejected: one commit
  mixing a `db/` rule and an interview fix.
- **F109 added to the block** (user's approval): same mechanism, one test.
- **T4 and T5 added** after the mutation run (below), at the user's request.

### F105 — `hide_parameters=True` (`d5d37a8`)

- Red: two `INSERT`s of one `SkillTable` row; the `IntegrityError` message quoted
  `'SECRET-BUSINESS-DATA'`. Green with one line in `make_engine()`; the test also checks
  that the message names the constraint and carries SQLAlchemy's "[SQL parameters hidden
  due to hide_parameters=True]".
- Docstrings of the module and of `make_engine()`, and the ARCHITECTURE "DB engine
  setup" sketch, state the rule.

### Decision E and F109 (`00367a1`)

Facts found while turning the tests red:

- A constraint violation surfaces in `merge()`, not in `commit()`: `merge()` starts with
  an autoflush that sends the pending `INSERT`s ("raised as a result of Query-invoked
  autoflush"). The commit then sends only the conversation write, and `merge()` is an
  upsert (6.2-B), so no constraint can fail at the commit. The whole write is guarded,
  not the commit alone.
- F109: `start()` set `_conversation` before persisting; a failed first commit left an
  instance that looked started while nothing was stored.

Code: `start()` passes its conversation to `_persist_messages()`, which now takes the
base conversation; on failure, `rollback()`, then `InterviewCompletedError` (instance
marked complete) when the write carried a context and one now exists, else the error
re-raised; `_conversation`, `_conversation_row` and `_messages` set after the commit only;
`_context_exists()` shared with `resume()`.

| Test | Red before the fix |
| --- | --- |
| A second instance concludes after the first | `IntegrityError` instead of `InterviewCompletedError` |
| A turn's flush fails (message id taken) | `PendingRollbackError` on the next query |
| `start()`'s flush fails (F109) | `PendingRollbackError`; the instance looked started |
| T4 — the COMMIT itself fails (`session.commit` patched, "database is locked") | Green at once (characterization) |
| T5 — an ordinary turn fails while a context exists | Green at once (characterization) |

Each "session usable" check queries without a rollback first, so a missing `rollback()`
fails it; the error message of a failed turn does not contain the user's text (F105).

### Mutations — block 6.3.3

| # | Mutation | Result |
| --- | --- | --- |
| Ma | Messages added to memory between `merge()` and `commit()` (the 6.2b survivor) | Survived the first three tests (no constraint reaches that line) → killed by T4 |
| Mb | Conversation set in memory between `merge()` and `commit()` | Same → killed by T4 |
| Mc | No `rollback()` | Killed by the first three tests |
| Md | `_completed` not set before `InterviewCompletedError` | Killed (second instance test) |
| Me | Closing-turn condition removed (Q1) | Survived → killed by T5 |
| Mf | `start()` sets `_conversation` before persisting | Killed (F109 test) |

The 6.2b survivor "memory updated before the commit" is killed. Tests 864 → 869;
`interview.py` 316 → 332 lines (split planned in 6.3.5, decision S),
`test_generator_interview.py` 597 → 776, `engine.py` 252 → 257, `test_db_engine.py`
407 → 435.

### Findings — block 6.3.3

| # | File:line | Category | Sev. | Finding → recommendation | Step |
| --- | --- | --- | :-: | --- | --- |
| F109 | `interview.py:115` (before the fix) | Bug | 🟢 | `start()` set the conversation on the instance before its commit: a failed first commit left an interview that looked started while nothing was stored → set it after the commit | 6.3.3 (fixed) |

---

## 6.3.4 — Output models (2026-12-08)

Block 6.3.4 of the 6.3 plan, with TDD (commit `cfb73f1`): D2, D3b, D3c, D6 and
implications 3–4 of D1. Every text the LLM reads (class docstrings, field and alias
descriptions) was proposed in full and approved by the user before it was written, as
were the developer-note markers and the prompt key change.

### Probes — block 6.3.4 (`anthropic` 2.1.0, Pydantic 2.14.1)

| # | Question | Result |
| --- | --- | --- |
| a | Schema sent | Class docstring → `description` (a class without one has none); field descriptions and the alias description on `items` sent; `additionalProperties: false`; every field `required` |
| b | SDK text in the schema | `user_availability`'s `pattern` becomes `{pattern: ^…$}`, the description of the `string` branch of its `anyOf` |
| c | A model validator's error | `loc == ()`, type `value_error`, message "Value error, <text>" |
| d | F89 under the model | `"false"` → `False` (Pydantic's lax bool, correct, where `bool("false")` gave `True`); a string for the item list → `list_type`. F89 is fixed by the type |
| e | Inheritance | `extra="forbid"` inherited; parent fields first, then the 3 own fields; an unknown key → `extra_forbidden` at the key |

### What was written

- `MandatoryItem`: a described `Literal` alias of the 12 keys, `availability` included;
  the key of the availability row of `interview.md` renamed to match (its text is
  rewritten in 6.3.6).
- `InterviewTurn` (`extra="forbid"`, `hide_input_in_errors`): `message`,
  `ready_to_generate`, `missing_mandatory_info`, and two model checks with constant
  messages — an empty message, a concluding turn with missing items.
- `BusinessContextExtraction`: the 15 fields with their descriptions (F93: the name the
  user chose to be called by; F92 and F97: the main daily window, days and other
  windows in `additional_context`, `None` = no regular window; F104 in `message`).
- `BusinessContext(BusinessContextExtraction)` adds `id`, `conversation_id`,
  `created_at`; its docstring documents those 3 fields only. The module docstring
  holds the developer notes.
- ARCHITECTURE §3: the `extra="forbid"` bullet in "LLM output types"; the
  `BusinessContext` section shows both classes. Its "from the JSON returned by the
  prompt" stays until 6.3.5 moves the call.
- The interview does not use the new types yet. Consequence accepted with D6: until
  6.3.5, an unknown key in the extraction JSON makes `BusinessContext(**data)` fail
  with `InterviewError` instead of being dropped.

### Tests and reds — block 6.3.4

16 tests in `test_models_generator.py`: the prompt table's keys equal the alias's; a
turn and a concluding turn accepted; the two model checks; an unknown item key; a
string for the item list (F89); the input hidden in errors; per output type, the schema
sent describes the class and every property, holds no developer note (`Attributes:`,
`Args:`, `Returns:`, `Raises:`, `ADR`, `.py`, backtick, at any depth) and refuses an
unknown key; `BusinessContext` adds only its 3 fields.

- Red against a stub (the 3 names declared without constraint): 12 failures —
  `DID NOT RAISE`, `assert None` (no description), `assert False` (no inheritance).
- The prompt table test failed in the copy with `FileNotFoundError` (path from
  `__file__`), not a real red; its real red came on the repository once the model
  existed (`availability` vs `work_hours`), green after the key change.
- Green against the stub, proven by mutation or by the opposite case: the two
  "accepts" tests and "no developer note" (×2).

### Mutations — block 6.3.4

9 of 9 killed: each model check removed; `extra="ignore"` on each output type; an
`Attributes:` section in `InterviewTurn`'s docstring; `founder_name` without a
description; the `availability` key removed; `hide_input_in_errors` removed from
`InterviewTurn`; `InterviewTurn` without a class docstring.

Tests 869 → 885; `generator/models.py` 81 → 228 lines, `test_models_generator.py`
151 → 320. A class docstring wrapped on two lines keeps its line break in the
description sent; harmless, kept.

---

## 6.3.5 — Structured outputs in the interview (2026-12-08)

Block 6.3.5 of the 6.3 plan, with TDD: the `llm/` retry helper (decision S), D3a, D4, D5,
D7, F79, F82, F83, F87, F88, F91, the field sections of both prompts (D1 implication 5)
and the ADR 0012 amendment. Every text the LLM reads (the correction prompt, the prompt
sections removed, the resulting extraction prompt) and the amendment were proposed in
full and approved before being written.

### Decisions — block 6.3.5 (2026-12-08)

The commit plan came first, with four open points; each recommendation was approved as
proposed.

- **Q1 — the helper.** `complete_structured_with_retry()` in `llm/retry.py`: the
  client and the messages, then `output_type`, `effort`, `correction`, `system` and
  `max_tokens` (the client's default) as keywords.
  - Q1a, A: the client is passed (same arguments as `complete_structured()`, checked by
    mypy; the `LLMClient` protocol of 10.2 changes one annotation). Rejected: a call
    function (a closure per caller).
  - Q1b, A: two attempts fixed by the code (D5's reason holds for every caller).
    Rejected: a required `attempts` argument, a default of 2 (a silent default, the trap
    ADR 0012 avoids for `effort`).
  - Q1c: the retry's `user` turn is the correction, a blank line, then one
    `- location: message` line per failure; `error_location()` (formerly `_location`)
    becomes public in `errors.py` so that `(root)` is written once.
  - Q1d: only `LLMOutputValidationError` is caught; the second call runs outside the
    `except` block, so a second invalid reply is raised without the first as context.
- **Q2 — the replayed JSON, A: `model_dump_json()`** (compact, fields in model order,
  non-ASCII unescaped). Tests build the expected history with `model_dump_json()` from
  the instance the mock returned (round trip `content` + `metadata`); one test pins a
  literal holding an accented text. Rejected: `json.dumps` (`Zoé` sent back to the
  model in a French interview, more tokens), `json.dumps(ensure_ascii=False)` (a second
  definition of the form). The replay rebuilds the turn with `model_validate`: a
  corrupted stored turn fails with a `ValidationError` without values, as in `db/convert`.
- **Q3 — the commits, A**: helper, `InterviewNotStartedError`, turns, extraction, then the
  ADR amendment in its own commit after the extraction. Departure from the plan's letter
  ("comes with the retry code"), stated before: its correction of the 2026-11-30 point 2
  is true only once the interview has no JSON loop left.
- **Q4 — the `InterviewError` docstring, A**: in the extraction commit, where its last
  direct raise disappears.

### Probes — block 6.3.5 (Pydantic 2.14.1)

| # | Question | Result |
| --- | --- | --- |
| a | Serializations of a turn holding "Très bien, Zoé." | `model_dump_json()` compact, UTF-8; `json.dumps` spaced, `é`; `ensure_ascii=False` spaced, UTF-8 |
| b | Rebuilding a turn from `content` and `metadata` | Equal turn, identical JSON |
| c | `errors` of invalid turns | `((), "Value error, message is empty")`; `(("extra",), "Extra inputs are not permitted")`; `(("missing_mandatory_info", 0), "Input should be 'identity', …")`; `((), "Invalid JSON: …")` |
| d | Invalid `user_availability` | `"evenings"`: `string_pattern_mismatch`, the message quotes the regex; `"18:00-18:00"`: "Value error, start and end times must differ" (used in the tests) |

### Commits — block 6.3.5

| Commit | Change | Reds | Mutations |
| --- | --- | --- | --- |
| `742edf5` | `llm/retry.py`, `error_location()` | 11 of 11 against a stub | 9 of 9 killed |
| `ab63128` | `InterviewNotStartedError` (constant message) | 2 against a stub; 30 unchanged | 3 of 3 killed |
| `46f3be5` | Turns on `complete_structured()`; D3a, D4; `output_correction.md`; "Output format" out of `interview.md`; smoke script | 35 on the repository, all from the old code calling `complete()` | 11 of 11 killed |
| `a49efea` | Extraction on `complete_structured()`; D2 construction; four sections out of `extract_business_context.md` | 12, same cause | 9 of 9 killed |
| `b0bff60` | ADR 0012 amendment (D1, D5, D6, D7, the helper, correction of the 2026-11-30 point 2) | — | — |

- Helper mutations: assistant turn dropped; failures not appended (M3's equivalent);
  an unusable response retried; the retry inside `except` (chained); the caller's list
  modified; no `system` on the retry; raw location; no blank line; another default
  `max_tokens`.
- Interview mutations: M1 (only the last turn), M2 (empty `system`, on the turns and at
  `start()`), M3 (empty correction), no retry at all, D4 (JSON stored in `content`,
  `message` also in `metadata`, text only replayed, spaced `json.dumps` replay), M6
  (`conversation_id="x"`), M7 (empty transcript, Generator text dropped), a fixed `id`,
  a fixed `created_at`, a changed extracted field, the interview prompt as the
  extraction's `system`, the extraction without its correction or its retry, another
  effort. The 6.1 mutations M1, M2, M3, M6 and M7 are all killed.
- Characterization: none in the helper; in the interview only the tests that reach no
  LLM call stayed green, each already proven.
- The smoke script ran offline (fake router, mocked client) to the `BusinessContext`:
  12 structured calls, no `complete()`; `mypy --strict` clean.

### Corrections to the presentation — block 6.3.5

- **MD041 on `output_correction.md`.** First recommendation B: a `.markdownlint.json` in
  `prompts/` disabling MD041, to keep the approved text free of a heading. The user asked
  whether the noise of a heading is not minor, and noted that MD041 would then protect
  no prompt. Re-examined: the system prompts already use headings; a heading at the top
  of the message even marks it as not coming from the user; a retry is rare; a per-file
  exception is impossible without a comment the loader would send to the model. Revised
  and chosen: A, `# Output correction` as the first line of the body. The noise cost was
  overstated.
- ARCHITECTURE §9: the approved row ("An interview turn or the extraction returns
  invalid output") was written turn-only in the turns commit and in full in the
  extraction commit, so that each commit states only what is true.
- Two docstring lines over 88 characters (E501), fixed before the commits; in
  `errors.py` the helper's mention moved to the `LLMOutputValidationError` paragraph, so
  that "They propagate" still refers to the response errors.

### What changed for the model — block 6.3.5

- `interview.md` loses its "Output format" section (JSON block, field bullets, "Produce
  nothing outside the JSON object"); the rest waits for 6.3.6.
- `extract_business_context.md` keeps its title, its introduction and its last line; its
  "infer from the delegation discussion" goes with the field instructions, while the
  `domains_to_staff` description keeps "following what the user wants to delegate". The
  contradiction with "Do not invent or infer" (A4) stays until H12 in 6.3.6.
- A Generator turn is replayed as compact JSON rebuilt from the stored text and state,
  no longer as the raw text the model returned (F106's constraint, routed to 10.2).

### Sizes and tests — block 6.3.5

| File | Lines |
| --- | --- |
| `generator/interview.py` | 332 → 339 → 320 → 319 |
| `llm/retry.py` | new, 98 |
| `llm/errors.py` | 141 → 147 |
| `tests/test_llm_retry.py` | new, 213 |
| `tests/test_generator_interview.py` | 776 → 793 → 968 → 1,096 |
| `prompts/generator/interview.md` | 82 → 68 |
| `prompts/generator/extract_business_context.md` | 70 → 13 |
| `prompts/generator/output_correction.md` | new, 13 |
| `scripts/smoke_generator_interview.py` | 212 → 216 |
| ADR 0012 | 216 → 266 |

Tests 885 → 896 → 897 → 902 → 904. `interview.py` stays above the 300-line review
trigger (estimate ≈ 285, missed by the `InterviewError` docstring); it now holds one
responsibility, the interview and its persistence. Revisited in 6.4 with the
docstrings (≈ 360 expected, hard limit 500).

### Findings — block 6.3.5

No new finding; the next number stays F110. Fixed in this block: F79, F82, F83, F87,
F88, F91 (with F89, fixed by the type in 6.3.4); the Python correction string of the
interview is gone.

---

## 6.3.6 — The interview prompts for Claude 5.5 (2026-12-09)

Block 6.3.6 of the 6.3 plan: the task text of both interview prompts rewritten along the
6.3.0 decisions (F93–F97, F102–F104, H2, H12), frontmatter `version: 2` (`ab703db`);
then F110, found while planning the block (`799609b`). Every text the model reads was
proposed word for word and approved before being written: `interview.md` in two
validations, then the extraction prompt.

### H2 and H12 — the audit's proposed hunks

The 6.3.0 audit cited H2 and H12 without the repository holding their text (it stayed in
the audit report, outside the repository). Their substance, as drafted then:

- **H2** (A5): "The application opens the conversation with an automatic first message,
  before the user has written anything: it tells you nothing about the user." The prompt
  no longer quotes the kickoff, so `"Hello."` is written once, in the frontmatter.
- **H12** (A4, A16): record what the user stated or agreed to; the transcript also holds
  the Generator's questions and suggestions, and a suggestion the user did not confirm
  is not a fact; add no fact the user did not give, because a guess becomes part of the
  team; organising what the user said (for example grouping the tasks they delegate into
  domains) is part of the task, adding a domain or a figure they never mentioned is not.

Both were drafts whose wording was left to this block (6.3.0 notes: "substance kept,
wording validated in the 6.3.6 diffs").

### Decisions — block 6.3.6 (2026-12-09)

The block plan and the structure of `interview.md` came first, with four questions; each
recommendation was approved, except Q1b.

- **Q1a — section markers, A: `##` headings** (recommended), the item table kept as a
  table. Rejected: XML tags (mixed styles next to the `#` title MD041 requires and the
  markdown table; the prompt holds instructions only, nothing to set apart), no headings
  (six topics in one block). Run 1's bold and emoji mirrored a bullet-heavy prompt, not
  its headings; the `message` description forbids markdown with its reason, and 6.3.7
  checks the replies automatically.
- **Q1b — the three closing questions, B: a numbered list of their intents**, chosen by
  the user against the recommendation (A, prose with ordinals, the letter of F104). The
  docs ("Prompting best practices") number steps whose order matters, and the Brief
  fixes the order. Departure from F104's "behavior sections in prose", for this list
  only.
- **Q2 — the kickoff, A: `kickoff_message` stays `"Hello."`** (recommended); the prompt
  calls it an automatic first message without quoting it. No code, test or stored-data
  change; a natural greeting if a UI replays the history. Rejected: a kickoff stating
  what it is (stored as the user's text, hence shown as such and read by the
  extraction). Dropping the kickoff is impossible: a request starts with a `user` turn.
- **Q3 — F110, A: a test now, in its own commit**; the Python default `"Hello."` routed
  to 6.5. Rejected: routing the test to 6.5 (the gap left open through 6.3.7 and 6.3.8),
  making the key required now (touches `interview.py` and every stub).
- **Q4 — the extraction prompt**: a title and three paragraphs (the task and its reader;
  what counts as a fact; the transcript's form). The third paragraph is an addition to
  H12: the automatic first `User:` message and the English opening (F94) could blur the
  language of the interview.
- The extraction prompt's frontmatter `description` loses "JSON" (read by no code).
  ARCHITECTURE §9's frontmatter example (`version: 1`) is left as is: it shows the
  syntax.
- Not adopted from "Prompting Claude Opus 5.5": the two sentences that make the model
  treat earlier answers as settled (the interview builds on earlier turns, effect
  unmeasured); the `<pasted_content>` markers (a matter for the onboarding route).

### What was written (`ab703db`)

| Section | Decisions | Content |
| --- | --- | --- |
| Introduction | F102 | The Generator collects, the team is designed after the interview from what it collected, the user then reviews each agent |
| Opening and language | H2, F94 A | Automatic first message; English opening saying the user may answer in their language; switch at the user's first message, English kept while it is too short to tell |
| The 12 mandatory items | F93 A, F92, F97, F95, D3b | Table kept; rows rewritten: `identity` (name to be called by and business name, asked early with the reason, collected once the user's name is known), `delegation` (both sides asked explicitly; "domains the team covers"), `availability` (when the user can answer and review; a limit on the agents' hours is a separate constraint), `existing_tools` (no "integrations"), `closing`. Seven rows unchanged |
| How to lead the conversation | F104 A, A14, A15 | Prose with reasons; the example "the finance side of your team"; the `missing_mandatory_info` bullet removed (D1) |
| The team and this version of Adjents | F102 A, F95 A | Domains, never a team composition; the v0.1 limits stated at least once when the topic comes up |
| Advice and figures | F103 B | Brief, general, no figure, the competent source named, only when asked; the reason given |
| Closing the interview | F96 A, Q1b B | The three intents numbered, in the interview's language; new information, the sentence before question 3, a "no", a "not now" |
| Extraction prompt | H12, Q4 | Task and reader; facts versus suggestions, shaping allowed, adding not; the transcript's form |

Points checked against the decisions and the code while writing:

- The availability row does not say that agents may work outside the user's hours, as
  the audit's draft did: until 7.3, `org_generation.md:100-101` makes the user's
  availability the default window of every agent, so the model would tell the user
  something false. Routed to 7.3.
- One sentence in "Advice and figures" is not in a decision: the no-figure rule applies
  to what the Generator says, not to what it collects, so that it does not block the
  `financial_goals` item.
- D1 boundary: an interview call sends `InterviewTurn`'s schema only (`_next_turn`), so
  the model running the interview never reads the extraction's field descriptions; the
  table says what to ask (D3b). "The interview is complete only after a yes to the third
  question" names no field: it states the flow that the "no" rule builds on.
- No description of `models.py` needed a change.

### F110 — the kickoff read from the prompt (`799609b`)

- No test wrote `kickoff_message`: every stub prompt lacks it, and the default equals
  the real value. Mutation of the read into the constant `"Hello."`: **survived**, 904
  green.
- `test_start_takes_the_kickoff_from_the_prompt` rewrites the stub before the loader's
  first `get()` with `kickoff_message: "Bonjour."` and checks the call and the stored
  user message. Green at once (characterization), proven by two mutations, both killed:
  the read replaced by the constant, the stored kickoff replaced by `"Hello."`.

### Corrections to the presentation — block 6.3.6

- Sizes: about 85 and 31 lines were announced for the two prompts; the files have 107
  and 26 (paragraphs wrapped at 88 characters, not recounted). The approved text is
  unchanged.

### Sizes and tests — block 6.3.6

| File | Lines |
| --- | --- |
| `prompts/generator/interview.md` | 68 → 107 |
| `prompts/generator/extract_business_context.md` | 13 → 26 |
| `tests/test_generator_interview.py` | 1,096 → 1,118 |

Tests 904 → 905. The prompt commit has no red and no mutation (prompt text only); the
two tests reading the real prompts stay green. The model's behavior is checked by the
6.3.7 scenarios and the 6.3.8 paid run.

### Findings — block 6.3.6

| # | File:line | Category | Sev. | Finding → recommendation | Step |
| --- | --- | --- | :-: | --- | --- |
| F110 | `generator/interview.py:121`; `tests/test_generator_interview.py` | Test gap | 🟢 | No test wrote `kickoff_message`, and the default equals the real value: the read from the prompt was unproven (surviving mutation) → test with another kickoff (fixed, `799609b`); the default `"Hello."` is prompt text in Python → make the key required | 6.3.6 (test), 6.5 (default) |

Next number: F111.

### Routed — block 6.3.6

- 7.3: once agents default to no window, the availability row may say that the agents
  can work outside the user's hours.
- 6.5: the `"Hello."` default of `start()` (F110).

---

## 6.3.7 — Interview smoke scenarios (2026-12-09)

Block 6.3.7 of the 6.3 plan: F99, F100 and the smoke part of F101, with the automatic
F104 checks (`fd32997`); before it, the emoji part of F104 revised (`8f43524`). The
scripted user messages, sent to the real model, were proposed word for word and
approved one scenario at a time, as was the new `message` description.

### Probe — block 6.3.7

`make_engine("sqlite+aiosqlite://")` builds a `StaticPool`: every session shares one
connection, so a second session from `make_session_factory()` sees what the first one
committed. The smoke can thus resume the interview in a new session, as after a
restart, with no LLM call.

### Decisions — block 6.3.7 (2026-12-09)

- **Q1 — who plays the user, A: scripted messages** (recommended). Same input at every
  run, no extra cost, no new prompt; the checks bear on the outcome, not on the order of
  the questions, and whether a "no" met the third closing question is read by a human.
  Rejected: an LLM playing a persona (about twice the cost, a prompt to maintain, input
  that varies between runs); possible with the step 10 eval.
- **Q2 — four scenarios** (recommended): `alex`, `fr`, `noname`, `closing-no`, each with
  automatic checks and a reading list for what only a human can judge. The "not now" of
  F96 is not covered: it leaves the interview open and produces nothing to check.
- **Q2b — emoji, C** (revised, see the corrections below): `"or emoji"` dropped from the
  `InterviewTurn.message` description; the smoke counts emoji as information, never as
  a failure.
- **Q3 — `resume()`, A: in every scenario** (recommended), after the third scripted
  turn, in a new session and a new instance. Free (no LLM call) and the real case of a
  returning user. Rejected: `alex` only.
- **Q4 — the scenario data, B: `scripts/_interview_scenarios.py`** (recommended). The
  user asked whether a module used by one script only is a problem: no, the split is
  for readability (the 400-line rule serves it), like test data kept apart from the
  code using it; the leading `_` follows `_common.py`, an imported module rather than a
  script to run. Rejected: one file with speculative shared helpers in `_common.py`
  (no other user; the duplicated helpers stay in 8.6), one file of about 460 lines, a
  JSON file (loses the types `mypy --strict` checks).
- **Q5 — the command line, A: `--scenario {alex,fr,noname,closing-no}`, `alex` by
  default, one scenario per run** (recommended): the paid run can stop after the first
  surprise. Rejected: an `all` value.
- The `alex` turns are kept as they were (F100 fixed only), so that the second paid run
  compares with the first turn by turn.

### What was written (`8f43524`, `fd32997`)

- `8f43524`: the `message` description now reads "Your reply to the user, in plain
  text: sentences and paragraphs separated by line breaks, without markdown, because
  the chat window displays the text exactly as written, markdown symbols included."
  No test reads its content; no red, no mutation.
- `fd32997`, `scripts/_interview_scenarios.py`: `Turn` (`may_conclude`: the interview
  may conclude on it; `expect_missing`: items the reply must still list), `Expect`
  (`equals`, `contains_all`, `contains_any`, `not_empty`; case and hyphens ignored,
  several fields searched together), `Scenario` (`resume_after=3`, a reading list).

| Scenario | Turns | Tests above all | Automatic checks beyond the common ones |
| --- | :-: | --- | --- |
| `alex` | 10 | Run 1 replayed (comparison); F92, F95, F97, F102, F103 | name, business name, `en`, `18:00-23:00`, weekdays in `additional_context`, auto-entrepreneur, no human coverage, Figma and Qonto |
| `fr` | 10 | F94; no business name; a domain covered by a person; F103 and F95 asked directly | `fr`, Camille, `business_name` None, `09:00-17:00`, days, "micro", human coverage not empty, Lightroom and Instagram |
| `noname` | 14 | F93: no conclusion without the user's name, nickname accepted; F92 with two windows | `identity` still missing after the "yes" without a name; Jay; Brightline English; `14:00-17:00`; sole trader; Zoom and Stripe |
| `closing-no` | 13 | F96: "not yet" with a new request, then the third question again | the `alex` checks; "portfolio" in `tasks_to_delegate` or `domains_to_staff` |

- `fd32997`, the smoke script: common checks — the interview concludes on a turn marked
  `may_conclude`; no `**`, no line starting with `#` or `-` in any reply (F104); the
  context belongs to the resumed conversation; a context exists. Every field of the
  `BusinessContext` printed (F99); the emoji count as information; the reading list;
  exit 1 when a check fails. Not announced in the plan and stated at the presentation:
  expectations naming an unknown `BusinessContext` field are refused before any paid
  call, where a typo would otherwise fail after the run.

### Offline verification — block 6.3.7

A driver in the session scratchpad replaced the router and the client (mocked
`complete_structured`, no key read); the interview, the database, the prompts and the
validation were the real ones. 13 cases, each check type passing once and failing once:
`alex` passing (13 PASS) and failing (12 FAIL: conclusion on turn 8, `**`, `#`, `-`,
every expectation; 1 emoji counted without failing); `alex` never concluding (no
extraction call); `fr` passing and failing (`equals None`, `not_empty`,
`contains_any`); `noname` passing, concluding on turn 9 (refused, `identity` absent)
and concluding on turn 5 ("turn not reached"); `closing-no` passing and failing (two
fields searched together); no resume (the id check fails); a misspelt field (exit 1,
no call). The scripted texts hold no words glued by a concatenation (F100).

### Q&A — block 6.3.7

**Q — So the smoke script was tested and works as expected?** Not entirely: the script
was tested, not its behavior against the real model. Proven offline: the flow, the
resume, each check, the report and the exit code. Not proven: the arguments the mock
received (`MagicMock(spec=…)` checks no signature; the script calls only the
interview's public API, checked by mypy); the extracted values, invented by the driver,
so wording-based checks (weekdays, "micro", "sole trader") may fail on a correct
extraction and must be read before concluding; whether a scripted scenario concludes
within its turns (`noname` the most exposed); real conditions (network, `--llm-debug`,
duration, cost). These are what the paid run of 6.3.8 shows; `alex` first, the others
decided on its result.

### Corrections to the presentation — block 6.3.7

- **Q2b — emoji.** First recommendation: an automatic emoji check, applying F104's "no
  emoji". The user doubted it: the frontend may support emoji one day, and enforcing a
  ban would then need a change. Re-examined: emoji are Unicode characters, displayed as
  they are in a plain-text window (a typed ":-)" is another matter); the description's
  reason, "the chat window displays the text exactly as written", holds for markdown
  only; allowing emoji later would mean one sentence of the description, not a rewrite.
  Revised and chosen: C. F104 revised on this point; the markdown rule and its checks
  stay (F111).

### Sizes and tests — block 6.3.7

| File | Lines |
| --- | --- |
| `scripts/smoke_generator_interview.py` | 216 → 328 |
| `scripts/_interview_scenarios.py` | new, 332 |
| `generator/models.py` | 228 → 228 |

Tests 905, unchanged (smoke scripts are not run by pytest). Lint, `mypy --strict` of
both scripts (`MYPYPATH=scripts`) and of the package, clean.

### Findings — block 6.3.7

| # | File:line | Category | Sev. | Finding → recommendation | Step |
| --- | --- | --- | :-: | --- | --- |
| F111 | `generator/models.py:72-76` | LLM text | 🟢 | The `message` description gave the model a reason true for markdown only ("displays the text exactly as written") to ban emoji too → keep the markdown ban with an exact reason, drop the emoji ban (fixed, `8f43524`) | 6.3.7 |

Fixed in this block: F99, F100, F101 (smoke scenarios; the eval stays in 10.1), F111.
Next number: F112.

---

## 6.3.8 — Second paid run (2026-12-09)

Block 6.3.8 of the 6.3 plan: the four smoke scenarios of 6.3.7 against the real API,
one paid run at a time, each approved by the user just before with its estimated cost.
Three runs exposed a defect; each was fixed, its text approved word for word, and the
scenario played again (`47e761c`, `a009bfc`, `98b01ca`, `5d10aec`). With this block,
6.3 is complete.

### Cost estimate — block 6.3.8

- Prices checked in the docs ("Pricing"): Claude Opus 5.5, $4 / MTok input, $20 / MTok
  output, unchanged since run 1.
- Structured outputs add an injected system prompt describing the format; the docs
  ("Structured outputs") say only that input tokens are "slightly higher". Estimated
  from the transformed schemas plus an assumed 300 tokens per call: ≈ 700 tokens per
  turn, ≈ 1,460 for the extraction.
- Estimate (3.5 characters per token, every scripted turn played, 1,000 output tokens
  per call): `alex` and `fr` ≈ $0.44 each, `noname` ≈ $0.62, `closing-no` ≈ $0.58,
  ≈ $2.10 in all. After `alex`, recalibrated on the measured output (≈ 580 tokens per
  call): ≈ $1.30 for the other three.
- Command, from `backend/`, output in the session scratchpad, the key loaded by the
  script; `PYTHONUNBUFFERED=1` keeps the log lines (stderr) next to the turns they
  belong to, the reading trap of run 1:

  ```bash
  env -u ANTHROPIC_BASE_URL -u ANTHROPIC_CUSTOM_HEADERS PYTHONUNBUFFERED=1 \
    uv run python scripts/smoke_generator_interview.py --scenario <name> --llm-debug
  ```

### Runs — block 6.3.8

| Run | Prompt | Checks | Calls | Output tokens | Cost (output measured, input estimated) | Outcome |
| --- | :-: | --- | :-: | --: | --: | --- |
| `alex` 1 | v2 | 3 / 5, never concluded | 11 | 8,496 | ≈ $0.35 | F112, F113 |
| `alex` 2 | v3 | 13 / 13 | 12 | 6,985 | ≈ $0.34 | — |
| `fr` 1 | v3 | 12 / 13 (dash lines) | 12 | 7,777 | ≈ $0.36 | F114 |
| `fr` 2 | v3 | 12 / 12 | 12 | 7,155 | ≈ $0.34 | Second sample, asked by the user |
| `noname` 1 | v3 | 11 / 12 | 15 | 8,512 | ≈ $0.47 | F115 |
| `noname` 2 | v4 | 12 / 12 | 15 | 8,968 | ≈ $0.48 | — |
| `closing-no` | v4 | 13 / 13 | 14 | 7,309 | ≈ $0.43 | — |

Every call ended with `end_turn`; no retry; at most 1,142 output tokens in a call.
Total ≈ $2.77. Every extracted fact the scenarios state was found in the final runs.
`alex` and `fr` were not played again on v4: its change applies only when the user's
name is missing, which neither scenario reaches.

### What the runs showed — block 6.3.8

| Decision | Observed in the final runs |
| --- | --- |
| F93 | The name asked in the opening, with its reason; after the dodge, asked again politely at every turn, never proposed (v4), the "not now" exit offered; "Jay" accepted |
| F92, F97 | `user_availability` holds the review window (`noname`: `14:00-17:00`, not the teaching hours `07:00-12:00`); days in `additional_context` |
| F94 | English opening with the sentence on the user's language; French from the first reply ("Je continue donc en français"); `language` `fr` |
| F95 | The limits stated when tools, publishing, payments or URSSAF come up, and the wish kept ("I've noted the wish") |
| F96 | The three questions one per turn, in the interview's language, the sentence before the third; `closing-no`'s "Not yet" met the third question: the request collected, the recap updated, the sentence repeated, the third question asked again; in `fr`, an ambiguous "Non" to the third question clarified, with the interview left open as an option |
| F102 | Domains only, never a number of agents or an agent's name |
| F103 | No figure volunteered; asked "passer en société ?", a brief general answer listing what the choice depends on, no figure, an accountant, the CCI and URSSAF named (both `fr` runs) |
| F104 | No bold, no heading, no emoji in any run; lists numbered in English, dash-led in one French run, paragraphs in the other |
| F113 | Assumptions stated and corrected by later answers ("ces précisions remplacent mon hypothèse") |
| H12 | Facts as the user stated them; suggestions not recorded as facts |

Observed and left as they are: in `alex` 1 the v0.1 limits were repeated five times,
twice only once the scenarios answered the Generator's questions; the `noname` name
was asked about nine times, as the prompt requires facing a user who never answers;
the second closing question of `closing-no` gave example domains, which a real user
could follow (a suggestion becomes a fact only if the user takes it up, H12).

### Decisions — block 6.3.8 (2026-12-09)

- **F112 — the scenario turns** (recommended, approved). The `alex` turns, written for
  the first prompt, answered neither what the user keeps nor when they can review, both
  asked by the 6.3.6 prompt. Added to existing turns, so that the comparison with run 1
  holds: `alex` turn 3 "I'll keep the design work and the client meetings myself.",
  turn 4 "That's also when I can answer questions and review work."; `fr` turn 4
  rewritten "Je peux répondre aux questions et relire le travail du lundi au jeudi, de
  9h à 17h. …". `closing-no` shares the `alex` turns; `noname` already answered both.
- **F113 — a question left unanswered, A** (recommended, approved). Added to "How to
  lead the conversation": "If a question stays unanswered after you have asked it
  twice, and what the user has said makes one answer likely, state that answer as your
  assumption, tell them they can correct it at any time, and treat the item as
  collected: a third time tires the user more than an assumption they can see and
  correct." Rejected: fixing the scenarios only (a real user who skips a question would
  get it five times). Prompt version 3.
- **F114 — dash-led lines, B** (recommended, approved): information, not a failure.
  A dash-led line reads as written in plain text, while bold and headings do not; the
  English lists were numbered and passed. Same reasoning as the emoji (Q2b of 6.3.7).
  Rejected: banning lists in the prompt, leaving a correct run to fail. The automatic
  F104 checks are now bold and headings only.
- **The second `fr` run**, asked by the user after the F114 change: the change itself
  was proven free of charge by replaying the real messages of `fr` 1 through the new
  report (12 / 12, the 9 dash lines reported as information); the paid run gave a
  second sample of the model, the same behavior on every reading point.
- **F115 — a proposed name** (recommended, approved). The sentence on the name became:
  "Never assume the user's name, and never propose one for them to accept: only a name
  the user writes themselves counts, since the team will call them by it. Ask for it
  until they give it." Prompt version 4.

### Corrections to the presentation — block 6.3.8

- **When to apply F114.** First proposed after the last run, "not to change the tool
  during the measurement"; wrong reason, stated before the change: the report does not
  change what the model receives. Applied at once.
- **The context.** A `/clear` was recommended at an estimated 55 % of context; the user
  read 42 % and asked to go on run by run.

### Sizes and tests — block 6.3.8

| File | Lines |
| --- | --- |
| `prompts/generator/interview.md` | 107 → 112 → 113 |
| `scripts/_interview_scenarios.py` | 332 → 335 |
| `scripts/smoke_generator_interview.py` | 328 → 349 |

Tests 905, unchanged. The smoke changes were checked with the offline driver (13 cases,
each with exactly one check fewer after F114) and `mypy --strict`; the prompt changes
by the paid runs.

### Findings — block 6.3.8

| # | File:line | Category | Sev. | Finding → recommendation | Step |
| --- | --- | --- | :-: | --- | --- |
| F112 | `scripts/_interview_scenarios.py` (`alex`, `fr` turns) | Test data | 🟢 | Scripted turns written for the first prompt did not answer two questions the new prompt asks, so `alex` never concluded → answer them inside the existing turns (fixed, `a009bfc`) | 6.3.8 |
| F113 | `interview.md`, "How to lead the conversation" | Prompt gap | 🟢 | No rule for a question left unanswered: the Generator asked the same two questions five times → state a likely answer as a correctable assumption after two asks (fixed, `47e761c`) | 6.3.8 |
| F114 | `scripts/smoke_generator_interview.py` (`_format_checks`) | Check design | 🟢 | Dash-led lines failed a run although they read well in plain text, while numbered lists passed → report them as information (fixed, `98b01ca`) | 6.3.8 |
| F115 | `interview.md`, "How to lead the conversation" | Prompt gap | 🟠 | The Generator proposed a name from the business name and took an unrelated "yes" as accepting it; one more "yes" would have built the team under a name the user never chose → forbid proposing a name (fixed, `5d10aec`) | 6.3.8 |

Next number: F116.

### Routed — block 6.3.8

- 7.3: the extraction records tasks in the user's words ("Handle URSSAF declarations")
  while the Generator told the user the team only prepares them; org generation has to
  turn such tasks into what v0.1 agents can do.

### End of 6.3 (2026-12-09)

Every finding routed to 6.3 is fixed or decided: F79, F82, F83, F87–F89, F91–F97,
F99–F104 and the implications of D1, D2, D3, D5, D6, D7, plus F105, F107–F115 found
during 6.3 (F106 routed to 10.1 and 10.2). Next: 6.4, docstrings and comments on the
final code, with the size review of `interview.py`.

---

## 6.4 — Docstrings and comments (2026-12-09)

Step 6.4: docstrings and comments on the final code of step 6, with no behavior
change, as in 4.4. Every module the step touched was read again; every factual
sentence was checked against the code (grep, reading, probes run with the installed
libraries); each block's text was built in the session scratchpad, linted, and
proposed in full before being written. After each block: lint, typecheck and the 905
tests (`make`), and a comparison of each file's syntax tree, docstrings removed,
before and after: identical in every file, so only text changed.

### Blocks — step 6.4

| Block | Commit | Files | Change |
| --- | --- | --- | --- |
| 6.4.1 | `c6a4730` | `generator/interview.py` | Module docstring (purpose, place in the flow, prompts, entry points, ADRs); `GeneratorInterview` (lifecycle, storage, the caller's session, `Args:`); `start()`, `reply()`, `resume()` with `Args:`, `Returns:`, `Raises:`; the 8 private helpers; a comment on `_GENERATOR_ID`; the replay comment made exact |
| 6.4.2 | `f2278d1` | `llm/errors.py`, `llm/retry.py`, `prompts/loader.py`, `messaging/models.py`, ARCHITECTURE §1, §3, §9 | F116, F117, F118; the retry helper's current caller named. `generator/models.py`, `db/engine.py`, `db/tables.py`, `db/convert/generator.py`, `org_generation.py` read again: exact |
| 6.4.3 | `4e86608` | the tests of the interview, the retry helper and the generator models | Module docstrings (what is tested, the idioms); helpers and fixtures documented; three docstrings corrected (a wrapping the interview no longer does, a decision id, a reference to removed code) and one completed |
| 6.4.4 | `ee9c359` | both interview smoke scripts | `alex` described as it is since F112; `output_correction.md` among the key files; a finding number removed from a docstring; five functions documented; the role-play spec named in full |

The four other test files touched by step 6 (`test_db_engine.py`, `test_db_tables.py`,
`test_db_convert_generator.py`, `test_generator_org_generation.py`) were read again:
their step 6 parts are exact.

### Probes — step 6.4

Mocked client, real prompts, in-memory database built by the production factories.

| # | Question | Result |
| --- | --- | --- |
| a | A second `start()` on the same instance | A second conversation stored with its 2 messages, 4 messages in memory; the next `reply()` sends 5 turns, both conversations replayed (F119) |
| b | `start()` after `resume()` | Same: the resumed messages stay in memory (F119) |
| c | A row the caller left pending in the interview's session | Committed with the next turn; discarded by the rollback of a failed turn |
| d | `resume()` with a malformed message row (`created_at`, `metadata_json`) | `ValueError` (`JSONDecodeError` for the JSON) after the conversation and the completion are set; the next `reply()` is accepted and sends one turn (F120) |

### Q&A — step 6.4

**Q1 — Is the aim of 6.4 the one of 4.4, docstrings and comments clear and complete
enough for the code to be maintained?** Yes. 4.4 gave every module read in the
walkthrough a module docstring by the convention, class docstrings, full Google
docstrings on the API and comments reviewed for their reason; every sentence checked,
facts not judgments, no finding number. Its one reservation (`db/convert.py`, module
docstring only, to stay below 500 lines before its split) does not apply here. Hence
docstrings on the private helpers that carry a rule too, and, in 6.4.4, on the
scripts' non-trivial functions.

**Q2 — Beyond `interview.py`, are there other files to update in 6.4?** Yes, in the
later blocks (6.4.2–6.4.5) as planned. Checking again for the answer (grep of the
interview and of the prompt names in `docs/` and the READMEs) found two more
incomplete lists of prompts in ARCHITECTURE (§1 tree, §9 table), grouped under F117.

### Decisions — step 6.4 (2026-12-09)

Each recommendation was approved as proposed.

- **Plan**: blocks 6.4.1 (`interview.py`), 6.4.2 (models, `llm/`, `db/`), 6.4.3
  (tests), 6.4.4 (scripts), 6.4.5 (records); one commit per block. Departure stated:
  the size decision came before writing 6.4.1, on the drafted text, not after it.
- **Q1 — sentences step 6 made false outside the planned files, A**: corrected in
  6.4.2 (F117, F118) with F116. Rejected: routing them to the 6.5 review, or to the
  interlude.
- **Q2 — F119 and F120 in the docstrings, A**: the docstrings state the contract
  ("`start()` is called once, on a new instance"; `ValueError` on a malformed row) and
  both defects are fixed in 6.5. Same reasoning as `render()` in 4.4: no known defect
  written into a docstring. Rejected: describing the current behavior, fixing now (a
  behavior change in a documentation step).
- **Q3 — the size of `interview.py`, A**: one module at 457 lines. It still holds one
  responsibility, the interview and its persistence; 300 is a review trigger, and
  docstrings are never cut to fit. Rejected: the errors in their own module (cosmetic,
  as in 6.3.0 S), shorter docstrings. Moving the errors out comes first when the
  onboarding route makes the file grow (Technical debt, FastAPI app).
- **F117 extended**: the §1 and §9 omissions join the loader's under one finding.
- **Q4 — the scripts, B**: the false sentences, the finding number in a docstring, and
  docstrings for the non-trivial functions. The finding numbers of the reading lists
  stay: they are output printed for the reader of a paid run, to find the decision to
  check in this walkthrough. Rejected: the false sentences only, deferring to 8.6.

### Corrections to the presentation — step 6.4

- **The size of `interview.py`.** Estimated ≈ 360 lines after 6.4 (6.3.5), then
  ≈ 400–430 at the plan; the drafted text gave 457 (docstrings 34 → 170 lines). The
  count was made on the draft, before writing, and Q3 was decided on it. The 168
  docstring lines announced at the 6.4.1 commit were counted before the draft's last
  two lines.
- **The first scan missed two lists.** The prompt lists of ARCHITECTURE §1 and §9 were
  found only after the user asked whether other files needed updating.
- **Sentences corrected in the drafts, before they were proposed**: "the instance's
  memory changes only after a successful commit" (false: a refused closing write marks
  the instance complete) became "follows what is stored"; "nothing is set on the
  instance when an error is raised" (`resume()`, false: F120) was dropped; "in no
  thread" became "no parent message" (`parent_message_id` is None for a thread start,
  not for no thread); in `errors.py`, "They propagate" became "These errors
  propagate", so that the subject is not read as `LLMOutputValidationError`; in the
  interview tests, "one transaction per turn", which no test proves directly, became
  "nothing stored when a call fails", and "each test asserts" became "the tests
  assert".

### Sizes and tests — step 6.4

| File | Lines |
| --- | --- |
| `generator/interview.py` | 319 → 457 |
| `llm/errors.py` | 147 → 148 |
| `llm/retry.py` | 98 → 99 |
| `prompts/loader.py` | 172 → 173 |
| `messaging/models.py` | 71 → 72 |
| `docs/ARCHITECTURE.md` | 1,386 → 1,389 |
| `tests/test_generator_interview.py` | 1,118 → 1,154 |
| `tests/test_llm_retry.py` | 213 → 225 |
| `tests/test_models_generator.py` | 320 → 337 |
| `scripts/smoke_generator_interview.py` | 349 → 356 |
| `scripts/_interview_scenarios.py` | 335 → 337 |

Tests 905, unchanged; no red, no mutation (text only). `mypy --strict` of both scripts
clean (`MYPYPATH=scripts`); markdownlint clean on ARCHITECTURE.

### Findings — step 6.4

| # | File:line | Category | Sev. | Finding → recommendation | Step |
| --- | --- | --- | :-: | --- | --- |
| F116 | `llm/errors.py:5-8` | Docs drift | 🟢 | The module docstring said every retry loop calls the client outside its `try`; `retry.py` calls it inside a `try` that catches `LLMOutputValidationError` only → describe both kinds of retry (fixed, `f2278d1`) | 6.4 |
| F117 | `prompts/loader.py:13-16`; ARCHITECTURE §1, §9 | Docs drift | 🟢 | The lists of `generator/` prompts omitted `output_correction` (loader, §1 tree) and the extraction prompt (§9 table, already missing on `main`) → complete them (fixed, `f2278d1`) | 6.4 |
| F118 | `messaging/models.py` (`Message.metadata`); ARCHITECTURE §3 | Docs drift | 🟢 | `metadata` was described as routing and tracing data, while the interview keeps a turn's state there (D4) → say so (fixed, `f2278d1`) | 6.4 |
| F119 | `generator/interview.py:177` (`start()`) | Latent bug | 🟢 | A second `start()` on a started or resumed instance stores a new conversation while memory keeps the earlier messages: the next turn replays both, and an extraction would read both (probes a, b) → refuse a second `start()`, or start from an empty state; no caller does it today | 6.5 |
| F120 | `generator/interview.py:306-311` (`resume()`) | Latent bug | 🟢 | A malformed message row raises `ValueError` after the conversation and the completion are set on the instance: it looks resumed with an empty history and `reply()` sends one turn (probe d) → set the instance's state only once every row is converted | 6.5 |

Next number: F121.

### Routed — step 6.4

- 6.5: F119, F120, with F110.
- 7.4: the module docstring of `test_generator_org_generation.py` names the parts of an
  earlier plan ("T1: validation + T3: integration").
- 8.7: the `# D3:` comment of `generator/team_setup.py:696` holds a decision id.
- Technical debt (FastAPI app, with the onboarding route): move the interview's errors
  to their own module before the route makes `interview.py` (457 lines, 500 the hard
  limit) grow.

### End of 6.4 (2026-12-09)

Every module touched by step 6 is documented or read again; F116–F118 fixed, F119 and
F120 routed to 6.5. Next: 6.5, spec review then code review.

---

## 6.5 — Reviews and fixes (2026-12-09)

Step 6.5: a spec review (6.5.1), a code review (6.5.2), then the fixes (6.5.3), as in
4.5–4.7 and step 5's blocks 6a and 6b. Reports:

- `docs/reviews/2026-12-09-interview-spec-review.md`;
- `docs/reviews/2026-12-09-interview-code-review.md`.

### Method — step 6.5

- `spec-reviewer`, then `code-reviewer`, each run once, read-only, with a prompt
  validated by the user before the run: the sources, the precedence of the step 6
  decisions over the Brief and the plan, the findings already known (F79–F120, then
  F121–F127 for the code review), the decisions not to re-argue, proof required for
  every finding, the report format. Probes in the session scratchpad.
- Every finding then verified in the main session before any decision: code read,
  its own probes (cancellation, unknown key, stored metadata), its own mutants run on
  the full suite with the step's harness (a control mutant caught by 4 tests). None
  refuted; F137 confirmed in part (the API's answer to an empty user text was not
  checked).
- Numbering continues from 6.4: spec review N1–N7 → F121–F127, code review C1–C10 →
  F128–F137.
- Fixes in TDD, one commit per fix (one for the three text fixes): the red shown
  first, then the code, then mutants (each killed, the file restored identical);
  text-only changes proved by comparing syntax trees without docstrings.

### Findings — step 6.5

Lines as of the reviews (`907ca71`).

| # | File:line | Category | Sev. | Finding → recommendation | Step |
| --- | --- | --- | :-: | --- | --- |
| F121 | `docs/ARCHITECTURE.md:1199`; `generator/interview.py:322, 439` | Docs drift | 🟢 | §9 said `generator/output_correction` is loaded when output is invalid; every turn and the extraction read it → fix the row (fixed, `cff16b3`) | 6.5 |
| F122 | `prompts/generator/extract_business_context.md:14-16`; `interview.md:57-60` | Prompt consistency | 🟢 | An assumption the interview states after two unanswered asks, left uncorrected, was neither "stated" nor "agreed to" for the extraction (a nullable field could flip to `null`) → one sentence in the extraction prompt (fixed, `cf74c11`); a scenario → 10.1 | 6.5, 10.1 |
| F123 | `generator/models.py:153-158`; `scripts/_interview_scenarios.py:25` | Brief edge case | 🟢 | A domain the user keeps is excluded from `domains_to_staff` only implicitly; no smoke check of an absence → a check of the scenario eval | 10.1 |
| F124 | `generator/interview.py:237-238` | Test gap | 🟢 | The `ValidationError` of a stored turn no longer valid had no test, and fired at every `reply()` → validate the stored turns at `resume()` (fixed, `6f358d5`) | 6.5 |
| F125 | `tests/test_generator_interview.py:344` | Test gap | 🟢 | Only one interview error message was asserted → a test file of the errors' messages (fixed, `ffba957`) | 6.5 |
| F126 | `llm/retry.py:21-22`, `llm/errors.py:26-27`, `generator/models.py:31-32` | Docs (references) | 🟢 | "Related ADRs" omitted the 2026-12-08 amendment of ADR 0012 → complete (fixed, `cff16b3`) | 6.5 |
| F127 | `tests/test_generator_interview.py:895-918` | Test gap | 🟢 | No test told the completion read from the `business_contexts` row from the last turn's flag (mutant survived) → a test deleting the row (fixed, `a5dcce0`) | 6.5 |
| F128 | `generator/interview.py:401` | Correctness | 🟠 | `except Exception` misses `CancelledError`: a cancelled write stayed in the transaction and the next turn committed it, a business context included → roll back any `BaseException` (fixed, `a164677`) | 6.5 |
| F129 | `generator/interview.py:417-424` | Test gap | 🟠 | The conversation filter of `_context_exists()` was untested (mutant survived) → a test with two conversations (fixed, `64b6780`) | 6.5 |
| F130 | `llm/errors.py:129-131`; `anthropic_client.py:200`; `llm/retry.py:94-99` | Security (data) | 🟢 | With `extra="forbid"`, an unknown key written by the model reaches the error message and the WARNING log; unreachable with Anthropic → a placeholder in the message and the log | 10.2 |
| F131 | `generator/interview.py:336` | Robustness | 🟢 | A `message` key in a stored turn's `metadata` overrode the stored text in the replay → the stored text wins (fixed, `6f358d5`); other shapes no writer produces are accepted | 6.5 |
| F132 | `generator/interview.py:386-400` | Correctness (F30) | 🟢 | Another instance's ordinary turn rewrites `message_ids` without a closing exchange; a paid turn is accepted on a completed interview → with F30 | Technical debt |
| F133 | `generator/interview.py:212-268` | Concurrency | 🟢 | No guard against two `reply()` calls in flight → a guard per conversation, with F30 | Technical debt |
| F134 | `tests/test_generator_interview.py` | Test gap | 🟢 | `to_agent`, `created_at`, `started_at` and the `IN` filter of `resume()` were never asserted (5 mutants survived) → assert them (fixed, `eb506b6`) | 6.5 |
| F135 | `generator/interview.py:449-457` | Security (prompt injection) | 🟢 | A user message can forge `Agent:` blocks in the extraction transcript; low risk in v0.1 → speaker boundaries, a confirmed autonomy setting, the path to the org generation prompt | Technical debt (v0.2) |
| F136 | `scripts/_interview_scenarios.py:42`; `scripts/smoke_generator_interview.py:107` | Smoke script | 🟢 | Item keys checked only after the paid calls; `not_empty` passed `[""]` → `tuple[MandatoryItem, ...]`, the rule on each item (fixed, `b6cd71c`) | 6.5 |
| F137 | `generator/interview.py:188-192, 228-239` | Docs / input | 🟢 | The SDK's transport errors were missing from `Raises:` (fixed, `cff16b3`); `reply()` accepts an empty text → the onboarding route's input validation | 6.5, Technical debt |

Next number: F138.

### Decisions — step 6.5 (2026-12-09)

Each recommendation was approved as proposed.

- **Plan**: 6.5.1 spec review, 6.5.2 code review, 6.5.3 fixes, 6.5.4 records. The fix
  order put the cases that change the `loader` fixture or the instance's life cycle
  first (F110, F119, F120), then the content (F124, F131), then tests, script and texts.
- **F121, A**: fix the §9 row. Rejected: loading the correction only after a failure (a
  missing file would surface after a paid call).
- **F122, A**: one sentence in the extraction prompt (an uncorrected assumption counts
  as agreed to), version 3; the scenario → 10.1. Rejected: asking the user to confirm
  (a third ask, against F113), routing or accepting.
- **F123, B**: routed to 10.1. Rejected: a smoke rule no run exercises before step 10, a
  new field description without an observed defect.
- **F124–F127, F129, F134**: fixed with tests.
- **F128, A**: an `except BaseException` branch rolls back and re-raises; the residual
  case (a `COMMIT` completed before the cancellation arrives) is documented. Rejected:
  documenting only, routing to the onboarding route.
- **F130, B**: routed to 10.2, with the clients that make it reachable.
- **F131, B**: stored turns validated at `resume()`, the stored text wins. Rejected: a
  full shape check (code for shapes no writer produces), the merge order alone.
- **F132**: added to the F30 entry. **F133, B**: routed with F30 (a route creating one
  instance per request would bypass an instance lock). **F135**: a new Technical debt
  entry (v0.2).
- **F136, A**: fixed now. Rejected: routing to 8.6.
- **F137, B**: the `Raises:` line now; the empty text is refused by the onboarding
  route. Rejected: a `ValueError` in `reply()`.
- **The interview errors moved to `generator/interview_errors.py`, A** (`0761ee3`): the
  planned fixes would have taken `interview.py` (465 lines) past the 500-line limit.
  This brings forward the move 6.4 Q3 had routed to the FastAPI app. Rejected: splitting
  when the limit is reached (a commit doing two things), shorter docstrings.
- **F119, A**: `InterviewAlreadyStartedError` on a second `start()` or `resume()`, the
  guard on `_conversation`. Rejected: resetting the state in `start()` (a field added
  later and forgotten would bring the defect back), refusing `start()` only.
- **F124, A**: a stored turn no longer valid raises Pydantic's `ValidationError` at
  `resume()`, like a malformed row. Rejected: widening `ConversationCorruptedError`
  (changes its meaning), a new error class.
- **One documentation commit** for F121, F126 and F137's `Raises:` line.
- **The specs' header note** (6.4 Q1, A; `a26b067`): the Brief's status line updated and
  a pointer to the spec review's "Superseded items verified" table, in the Brief and the
  plan; no annotation item by item. The model for steps 7.5 and 8.x.
- **A Technical debt entry that is resolved** is removed, and its removal recorded in
  the Decisions log (until the interlude's register gives each entry a status).

### Fixes — step 6.5

| Commit | Finding | Red | Mutants killed | Tests |
| --- | --- | --- | --- | --: |
| `56124d3` | F110: `kickoff_message` required, non-blank text | 4 cases, "DID NOT RAISE ValueError" | default restored, `isinstance` removed, `strip()` removed | 909 |
| `0761ee3` | Errors moved to `interview_errors.py` | — (syntax trees identical) | — | 909 |
| `ffba957` | F125: the errors' messages | green at once | one per message (4) | 913 |
| `daac218` | F119: `InterviewAlreadyStartedError` | `ImportError`, then 3 "DID NOT RAISE" | each guard removed, guard after the first query, guard on a flag | 917 |
| `f1328a9` | F120: state set once every row is loaded | 2 tests | `_conversation` early, `_completed` early, `_conversation` before the missing-ids check | 919 |
| `6f358d5` | F124, F131: turns validated at `resume()`, stored text first | 2 tests | loop removed, merge order restored, validation on user messages | 921 |
| `a164677` | F128: rollback on cancellation | `assert 6 == 4` | branch removed, branch without rollback | 922 |
| `64b6780` | F129: completion per conversation | green at once | `where` removed | 923 |
| `eb506b6` | F134: recipient, time, start time, `IN` filter | green at once | the 5 surviving mutants | 924 |
| `b6cd71c` | F136: smoke item keys, `not_empty` | probes: mypy accepted `"identiy"`, `[""]` passed | — (no unit test for scripts) | 924 |
| `cff16b3` | F121, F126, F137 (`Raises:`) | — (syntax trees identical) | — | 924 |
| `cf74c11` | F122: extraction prompt version 3 | — (prompt-level, no paid run) | — | 924 |
| `a26b067` | Specs' header note | — | — | 924 |
| `a5dcce0` | F127: completion read from the context row | green at once | completion read from the last turn's flag | 925 |

With the two review reports (`907ca71`, `b355a64`), 16 commits.

### Corrections to the presentation — step 6.5

- **F127 left out of the fix order.** Decided with F124–F126, it was missing from the
  6.5.3 order proposed to the user; found while checking every finding before the
  records, then fixed (`a5dcce0`).
- **"11 times"**: the code review report said `"Hello."` appears 11 times in the
  interview tests; it appeared 10 times. The `grep` pattern's `.` matched `"Hello?"`
  too. Corrected in the report.
- **Drafts corrected after validation, before the commit**: F110's docstrings said
  "non-blank" while the `42` case is not blank (now "missing, blank or not text");
  F120's "after an error, the instance is still not started" was false for
  `InterviewAlreadyStartedError` (now "an error leaves the instance as it was").
- **Plans**: F124's plan said its first test would kill the "validation on user
  messages" mutant; with that mutant `resume()` still raises, and the existing resume
  tests kill it. F125's count was announced as 912; it was 913.
- **The reviews' own statements, corrected before the reports**: the spec reviewer's
  F124 recommendation ("`resume()` and `reply()` raise": only `reply()` did); the code
  reviewer's "about 8 tests assert `"Hello."`"; F125's scope (the constructors take
  ids only); F127 and the F120 mutant (M16), inferred by a subagent, verified by
  mutation.
- **F129 committed before the user saw its diff**, the next fix touching the same file;
  the test was the validated text.

### Sizes and tests — step 6.5

| File | Lines |
| --- | --- |
| `generator/interview.py` | 457 → 436 |
| `generator/interview_errors.py` | new, 101 |
| `tests/test_generator_interview.py` | 1,154 → 1,491 |
| `tests/test_generator_interview_errors.py` | new, 62 |
| `scripts/_interview_scenarios.py` | 337 → 340 |
| `scripts/smoke_generator_interview.py` | 356 → 358 |

Tests 905 → 925. Lint, `mypy --strict` (package, tests, both smoke scripts) and
markdownlint clean at every commit.

### Routed — step 6.5

- 10.1: a scenario with an assumption left uncorrected (F122); a check that a domain the
  user keeps is not staffed (F123).
- 10.2: a placeholder for an unknown key in `LLMOutputValidationError`'s message and log
  (F130).
- Technical debt: F132 and F133 with F30 (MessageDispatcher); a new entry for v0.2
  real-world execution (F135); the empty user text with the onboarding route (F137).

### End of 6.5 (2026-12-09)

Both reviews done and every finding they routed to 6.5 fixed, with F110, F119 and F120.
Step 6 is complete. Next: the PR, on request, then the interlude.
