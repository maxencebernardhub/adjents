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
