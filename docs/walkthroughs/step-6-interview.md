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
