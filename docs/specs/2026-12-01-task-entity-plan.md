# Implementation Plan — Task Entity and Routing Inputs

> Plan date: 2026-12-01 | Feature Brief: `2026-12-01-task-entity.md` |
> ADRs: 0011, 0014, 0015, 0004 (amended)

## Method

Inline TDD, one block at a time, the user's approval before each commit (as in steps
4.7 and 4b). Per block: red tests shown (a collection error is replaced by a stubbed
copy in the scratchpad to show the red test by test); each test green at once is a
characterization test, proven able to fail by a one-line mutation (backup, `grep -c`
on the pattern, mutation, run, restore, `cmp`, `git status`); minimum code; `make lint
&& make typecheck && make test`; diff and commit message shown; commit(s), each checked
alone; then a separate `docs(state)` commit. Every commit must be green on its own,
which fixes the order: the drift test pairs each domain model with its table, so a
model and its table change in the same commit.

## Blocks

| # | Block | Commit(s) |
| --- | --- | --- |
| 1 | `tasks/models.py`: models and rules | `feat(tasks)` |
| 2a | Reasoning tier; `AgentState` without task field | `feat(agents)` |
| 2b | `task_id` on `BlockingQuestion` and `Deliverable` | `feat(agents)` |
| 3 | `tasks` / `task_dependencies` tables and conversions | `feat(db)` |
| 4 | Schema version guard | `feat(db)` |
| 5 | ARCHITECTURE §1, §3, §5, §8; README tree | `docs(architecture)`, `docs` |
| 6 | Spec review, code review (subagents), fixes | `docs(reviews)`, fixes |

### Block 1 — `tasks/models.py`

- New package `adjents/tasks/` (`__init__.py`, `models.py`), new
  `tests/test_models_tasks.py`. Pure: no database, no LLM.
- `TaskStatus` (`StrEnum`, 7 members); `TaskPriority`, `TaskComplexity` (`Literal`
  aliases with a description); `Task` (ADR 0011 §1, `hide_input_in_errors`,
  `rank` ≥ 0, one `model_validator` for the four checks of the Brief);
  `TaskDependency` (self-dependency rejected); `TASK_TRANSITIONS`,
  `can_transition()`, `creates_cycle()`.
- Tests: the 12 transition pairs allowed and every other pair refused, terminal
  statuses included; the date / outcome rule status by status (allowed and refused
  combinations); `not_before` < `deadline` (equal refused); parent ≠ id; rank bounds;
  inline `enum` for priority and complexity in the schema and after
  `transform_schema` (description kept); cycles: none, direct (A→B, B→A), indirect
  (A→B→C→A), a new link already present, an empty set; the four contract tests.
- Probe before the tests: an `Annotated[Literal[...], Field(description=...)]` alias
  — where its description lands in the field schema and after `transform_schema`.
- Expected red: collection `ImportError` → stubbed copy.

### Block 2a — reasoning tier, `AgentState`

- `agents/models.py`: `ReasoningTier` alias; `AgentSpec.reasoning_tier`;
  `AgentState.current_task_summary` removed; docstrings.
- `db/tables.py` (`AgentSpecTable.reasoning_tier`, `AgentStateTable` column removed),
  `db/convert/agents.py`.
- Callers: `generator/org_generation.py` (interim constant `"medium"` with a comment
  pointing to 7.3; `current_task_summary=None` removed), `scripts/smoke_team_setup.py`,
  `tests/conftest.py`, `test_models_agents.py`, `test_db_convert_agents.py`,
  `test_db_tables.py` (valid rows), `test_team_setup.py`.
- Tests: tier values accepted / refused; inline `enum` (+ `transform_schema`);
  `AgentState` has no task field; org generation gives every agent `"medium"`
  (`test_generator_org_generation.py`).
- Seen while planning: `AgentState` then has no free-text field, so its row leaves
  the "validation error hides the input" list in `test_models_agents.py`.

### Block 2b — task links

- `BlockingQuestion.task_id` (`agents/models.py`), `Deliverable.task_id`
  (`deliverables/models.py`); tables; `db/convert/agents.py`,
  `db/convert/deliverables.py`; their tests (`None` and set, roundtrips).

### Block 3 — tables and conversions

- `db/tables.py`: `TaskTable` (`tasks`), `TaskDependencyTable` (`task_dependencies`,
  composite primary key); docstring "12" → "14".
- New `db/convert/tasks.py` (4 functions), re-exported by `db/convert/__init__.py`
  ("24" → "28"); new `tests/test_db_convert_tasks.py` (roundtrips with every
  nullable set and unset, `populate_existing=True`; a guard test corrupting a status
  in raw SQL).
- `test_db_tables.py`: 2 mirror pairs, 2 valid rows, 14 tables;
  `test_db_engine.py`: "12" → "14" tables.

### Block 4 — schema version guard

- `db/tables.py`: `SCHEMA_VERSION = 1`. `db/engine.py`: `SchemaVersionError`;
  `make_engine()` and `create_db_and_tables()` refuse a non-SQLite URL
  (`ValueError`); the latter reads `user_version` and the table list, then decides
  before writing (the driver applies DDL and `PRAGMA` at once, even inside
  `engine.begin()`, checked): no table → create + write the version; same version →
  create the missing tables; other version → raise, no change.
- Tests (`test_db_engine.py`, file databases in `tmp_path`): new database gets the
  version; second call passes; version 0 with tables and version 2 refused, nothing
  changed (table list and version read back); version set but no table → treated as
  new; the error names both versions and the file, never a row; non-SQLite refused
  before any connection. `test_db_tables.py`: DDL fingerprint (sha256 of the sorted
  `CREATE TABLE` statements compiled for SQLite) pinned with `SCHEMA_VERSION`.
- Open point checked by probe first: a non-SQLite engine cannot be built without its
  driver (`asyncpg` is not installed); the test may need a stand-in engine, or the
  check moves to `make_engine()`.

### Block 5 — documentation

- ARCHITECTURE §1 tree (`tasks/`; `projects/` comment), §3 (`Task`,
  `TaskDependency`, `AgentSpec`, `AgentState`, `BlockingQuestion`, `Deliverable`,
  serialization table, DB engine setup with the guard), §5 (lifecycle with tasks;
  loop iterates while a task is eligible and sleeps until the next wake-up or
  `not_before`; task queue section replacing the open question), §8 (router inputs).
  README tree. Every sentence re-read against the code.

### Block 6 — reviews

- `spec-reviewer` then `code-reviewer` subagents, each with a full prompt shown to
  the user first (branch, Brief, plan, ADRs, conventions, decisions and their
  reasons, routed items, proof required for each finding). Reports in
  `docs/reviews/2026-12-01-task-entity-{spec,code}-review.md`; findings discussed,
  fixes in TDD.

## Out of scope

The routing table of the Brief ("Scope boundaries").
