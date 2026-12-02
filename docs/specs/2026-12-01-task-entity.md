# Feature: Task Entity and Routing Inputs

> Spec date: 2026-12-01 | Status: Validated | Next: Implementation Plan

---

## Feature Brief

**Goal**: give the per-agent task queue of VISION §3.3 its persisted, typed shape
before the agent loop is written, and store the two routing inputs that the step 10
router will consume. Step 5 delivers data and the rules that define valid data
(ADR 0011, 0015) plus the schema version guard (ADR 0014); the behavior that reads
them is built with the agent loop.

**Users**: the agent loop (picks, switches, creates tasks), the Generator (step 7.3,
reasoning tier), team setup and reconfiguration (step 8.5b), the LLM router (step 10),
the FastAPI app (startup guard, `agent_state` messages). None exists yet: the tests
are the only callers in step 5.

---

## Acceptance criteria

### `tasks/models.py`

- `Task` has exactly the fields of ADR 0011 §1, all required, without default;
  `hide_input_in_errors=True`; every datetime is `AwareDatetime`.
- `TaskStatus` is a `StrEnum` with the 7 statuses of ADR 0011 §2.
- `TaskPriority` and `TaskComplexity` are `Literal` aliases; in the JSON Schema of
  `Task`, both appear as an inline `enum`, kept by `anthropic.transform_schema`.
- `rank` rejects a negative value.
- Model checks (`model_validator`), each one rejected with an error located at the
  model level, never quoting a value:
  - `started_at` is `None` for `QUEUED`; set for `IN_PROGRESS`, `SUSPENDED`,
    `BLOCKED`, `DONE`, `FAILED`; either for `CANCELLED`;
  - `completed_at` and `outcome` are set exactly for `DONE`, `FAILED`, `CANCELLED`;
  - `not_before` < `deadline` when both are set;
  - `parent_task_id` ≠ `id`.
- `TaskDependency(task_id, depends_on_task_id)`, both required; a self-dependency is
  rejected.
- `TASK_TRANSITIONS` holds the table of ADR 0011 §2; `can_transition(current, new)`
  answers it; terminal statuses allow none; a status to itself is not a transition.
- `creates_cycle(dependencies, new)` tells whether adding `new` to the existing links
  closes a cycle (direct, indirect, through several tasks).
- Contract tests as in every model test file: every field required (missing key →
  exactly one `missing` error), JSON-mode roundtrip, naive datetime rejected,
  validation errors without the input.

### `AgentSpec`, `AgentState`

- `ReasoningTier` is a `Literal` alias; `AgentSpec.reasoning_tier: ReasoningTier`,
  required; inline `enum` in the JSON Schema, kept by `transform_schema`.
- `AgentState.current_task_summary` no longer exists.
- Org generation gives every agent the interim tier `"medium"` (ADR 0015 §3);
  fixtures, smoke script and tests give an explicit value.

### Links

- `BlockingQuestion.task_id: str | None` and `Deliverable.task_id: str | None`,
  required like every field.

### Persistence

- `tasks` and `task_dependencies` tables (primary key `(task_id,
  depends_on_task_id)`); `agent_specs.reasoning_tier`, `blocking_questions.task_id`,
  `deliverables.task_id` columns; `agent_states.current_task_summary` removed.
- No column default except primary keys; nullable exactly where the domain accepts
  `None`; the drift test covers the 2 new pairs; one `NOT NULL` test per new
  non-key column; exactly 14 tables.
- `db/convert/tasks.py` (re-exported by the package): `task_*` and
  `task_dependency_*` `_to_table()` / `_from_table()`; enums stored as their value;
  roundtrips read back with `populate_existing=True`.

### Schema version guard (ADR 0014)

- `SCHEMA_VERSION = 1` in `db/tables.py`.
- `create_db_and_tables()` on a database without tables: creates them and writes
  `SCHEMA_VERSION` into `PRAGMA user_version`.
- On a database with tables and the same version: succeeds and creates only the
  missing tables, so a complete database is unchanged (decided in block 4).
- On a database with tables and another version (0 included): raises
  `SchemaVersionError` (`db/engine.py`) naming the version found, the version
  expected and the database file; creates and changes nothing.
- A database URL that is not SQLite is refused with `ValueError` (ADR 0003: v0.1
  runs on SQLite only), before anything is created, by `make_engine()` and by
  `create_db_and_tables()` (decided in block 4).
- A test fails when the DDL fingerprint of the tables changes while
  `SCHEMA_VERSION` does not.

### Documentation

- ARCHITECTURE §3 (new models, `AgentSpec`, `AgentState`, links, serialization
  table, DB engine setup), §5 (lifecycle, loop: iterate while a task is eligible,
  task queue section replacing the open question), §8 (router inputs).
- Module docstrings of every new and changed module.

---

## Edge cases

- A task cancelled before it started: `CANCELLED`, `started_at` `None`,
  `completed_at` and `outcome` set — valid.
- `not_before` equal to `deadline`: rejected (strictly before).
- A deadline already past at creation: valid (what to do is the loop's policy).
- A dependency on a task of another agent: valid (delegation crosses queues).
- `creates_cycle` with an empty link set: `False`; with `new` already present: no
  new cycle beyond the existing links.
- An in-memory database is always new: the guard writes the version and passes.
- A database with `user_version` set but no table (all dropped): treated as new.
- A value assigned after validation bypasses every check (ARCHITECTURE §3).

---

## Dependencies

- No new package (ADR 0014).
- Touched outside the new modules: `agents/models.py`, `deliverables/models.py`,
  `db/tables.py`, `db/engine.py`, `db/convert/{__init__,agents,deliverables}.py`,
  `generator/org_generation.py` (2 lines: no `current_task_summary`, interim tier),
  `scripts/smoke_team_setup.py`, `tests/conftest.py`, the matching test files.

---

## Constraints

- Conventions of step 4.7 (ARCHITECTURE §3, `db/tables.py` docstring); `mypy
  --strict` on `adjents/` and `tests/`; one test file per source module.
- File size: `agents/models.py` is at 276 lines and gains about 10; the `Task`
  models get their own module.
- No foreign key (Technical debt); no index (no query yet).
- No behavior of the agent loop (ADR 0011 §7).

---

## Scope boundaries — routed elsewhere

| Item | Where |
| --- | --- |
| Picking the next task, deadline threshold, switching, renumbering, sleep duration, prerequisite failure notice, objections, tasks from messages, one `IN_PROGRESS` per agent, recurrence | Agent loop (Technical debt entry) |
| Generator assigns the tier | 7.3 |
| Unvalidated `setattr` of `reasoning_tier`; tier in the agent context message | 8.2 / 8.5b |
| Combination rule, per-call complexity, per-agent model preference, task type | 10.1 |
| `requested_by` sentinel, `source_message_id` | MessageDispatcher |
| Migration tool (exit condition of ADR 0014); `agent_state` message with the task title | FastAPI app |
