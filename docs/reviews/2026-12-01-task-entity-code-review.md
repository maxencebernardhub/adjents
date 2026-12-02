# Code Review — Task Entity and Routing Inputs (step 5)

**Date**: 2026-12-02
**Branch**: `feat/task-entity` (HEAD `abf1af0`, from `main` at `297b76f`)
**Reviewer**: code-reviewer subagent; issues verified by the main session
**Static analysis**: `ruff` ✅ | `mypy --strict` ✅ | 833 tests ✅ (837 after the fixes)
**Verdict**: ✅ Approved with minor fixes — no blocking issue; 2 warnings (C1, C2), 7
suggestions (C3–C9), 1 unverified point (U1); all confirmed; 8 fixed in block 6, C5
left as is, 1 pre-existing point routed

---

## Scope and method

The subagent ran read-only on the branch diff `main..HEAD` and on the full content of
the new and changed modules (`tasks/models.py`, `agents/models.py`,
`deliverables/models.py`, `db/tables.py`, `db/engine.py`, `db/convert/`) and of their
tests. It was given the conventions of step 4.7, the 13 decisions taken with the user
(to be challenged, if at all, as suggestions), the items routed to later steps, and
the spec review findings already fixed (N1–N6, D1). Every issue had to be proven by
code, a test run or a probe.

It ran `ruff check`, `ruff format --check`, `mypy --strict` (70 files, and the smoke
script), `pytest` (833 passed; each changed test file alone; slowest test 0.18 s), the
frontend checks, and probes in the session scratchpad: mutants of `tasks/models.py`
loaded by a pytest plugin (with a control mutant caught), the schema guard on foreign,
relative-path, `file:` URI and negative-version databases, URL forms and password
leaks, `creates_cycle` on large and branching graphs, and the offset roundtrip. The
working tree was clean afterwards.

Found correct: the model checks (28 closure and 14 start combinations, with count
tests guarding against an empty parametrization); all 49 transition pairs;
`creates_cycle` (100k-link chain in 0.03 s, duplicates, generator input); every
conversion field; no password in any message; the guard on a second call, a relative
path, a `file:` URI on disk, an older, newer or negative version; the only SQL built
from a string is the `PRAGMA` write of an int constant.

## Issues

Each issue was verified by the main session (code read or probe) before any fix.

### C1 🟠 — a model-check message quoting `outcome` passed every test

- **Evidence**: the refusal tests set `outcome="Done."`; the sentinels of the spec
  review fix (N1) covered `title` and `description` only, while the closure rule reads
  `outcome`, the free text an agent writes. A mutant quoting `outcome` in the closure
  message left 168 tests green; mutants quoting `id` or `requested_by` survived too.
- **Verified**: code read (`tests/test_models_tasks.py`).
- **Fix**: `outcome` and every id (`id`, `agent_id`, `requested_by`,
  `parent_task_id`, `project_id`) hold sentinels in the refusal tests. The three
  surviving mutants are now caught.

### C2 🟠 — `SchemaVersionError` advised deleting a file that may not be Adjents's

- **Evidence**: a database created by another application (one `invoices` table,
  `user_version` 0) was refused with "delete the file and restart"; a relative URL
  was reported as given (`rel/a.db`), although it depends on the working directory.
- **Verified**: probe in the main session (both cases reproduced).
- **Decision (user)**: option B of 3 — see C3.
- **Fix**: a database with tables, none of them an Adjents table, raises a new
  `ForeignDatabaseError` ("not an Adjents database, check `DATABASE_URL`; nothing was
  changed") whatever its version; both errors name the file by its absolute path.
  Three tests, red first (foreign database at version 0 and at the current version,
  relative path).

### C3 🟢 — a foreign database at the current version was accepted

- **Evidence**: the same foreign database with `user_version = 1` was accepted and
  received the 14 Adjents tables.
- **Verified**: probe (15 tables afterwards, `invoices` kept).
- **Decision (user)**: option B — refuse a database holding no Adjents table, whatever
  its version (covers C2 and C3 for the realistic case of a wrong `DATABASE_URL`).
  Rejected: deferring both to the FastAPI app (the deletion advice would stay wrong);
  adding `PRAGMA application_id` now (it changes how the guard identifies a database,
  an ADR 0014 matter for the migration tool). Residual case: a foreign database that
  happens to hold a table named like an Adjents table; `application_id` is routed to
  the ADR 0014 exit condition.

### C4 🟢 — no test checked that conversions keep the UTC offset

- **Evidence**: every date in the conversion tests is UTC, and `==` on aware datetimes
  compares instants; yet `db/tables.py` states that ISO strings keep the offset.
- **Verified**: `grep` (no non-UTC date in the conversion tests).
- **Fix**: a `+02:00` roundtrip of `created_at` and `deadline` comparing
  `isoformat()`. Green at once; two mutations normalizing to UTC on write (the direct
  field and the nullable-date helper) caught.

### C5 🟢 — nothing pins the `seen` set of `creates_cycle`

- **Evidence**: without `seen`, the search stays correct but explores every path:
  exponential on graphs with shared prerequisites (main session probe: ×4 every two
  layers on a 2-wide ladder; the subagent measured ×16 on a 4-wide one); the tests
  still pass.
- **Decision (user)**: no change. A timing test would be flaky, and a graph large
  enough to fail would hang the suite; the code comment states why `seen` exists.

### C6 🟢 — schema test ids held the whole `TypeAdapter` text

- **Fix**: ids are the field names (`priority`, `complexity`).

### C7 🟢 — readability of `test_models_tasks.py`

- **Evidence**: `_SECRET` defined after its first use; the literal repeated in the
  contract test; two near-identical id helpers.
- **Fix**: `_SECRET` defined with the module constants and used everywhere; one id
  helper.

### C8 🟢 — the `"2026"` date check depended silently on the fixture year

- **Fix**: `_INPUT_YEAR = str(_CREATED_AT.year)`, with a comment stating that every
  input date of the module is in that year.

### C9 🟢 — an unreachable branch in `_create_parent_directory`

- **Evidence**: its only caller now refuses a non-SQLite URL first.
- **Fix**: removed, while factoring the file-path logic into `_database_file()`, used
  by the directory creation and by the error messages.

### U1 — the fingerprint test's advice after a library upgrade (unverified)

- **Evidence**: the assertion message prescribed bumping `SCHEMA_VERSION` whenever the
  DDL hash changes; an upgrade that only changes how SQLAlchemy renders the DDL would
  then refuse every existing database although no table changed. Not observed.
- **Fix**: the message now says to update the hash alone in that case.

### Pre-existing, routed

The `_create_parent_directory` logic (unchanged in substance by this branch) treats
every `file:` URI as in-memory: a `file:` URI pointing at a file on disk gets no
parent directory. Routed to Technical debt (engine factory, FastAPI app).

## Outcome

Fixed in block 6: C1, C6, C7, C8 (tests), C2, C3, C9 (guard and engine), C4, U1
(tests). C5 left as is. 837 tests; lint, typecheck green.
