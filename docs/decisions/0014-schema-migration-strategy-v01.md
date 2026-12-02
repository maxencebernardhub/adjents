# ADR 0014 — Schema Migration Strategy for v0.1

**Date**: 2026-12-01
**Status**: Accepted

---

## Context

`create_db_and_tables()` (`db/engine.py`) calls SQLModel's `create_all`, which creates
missing tables and never alters an existing one. A table that gains a column keeps its
old definition, and the first read of the new column fails with `OperationalError: no
such column` (checked, SQLAlchemy 2.1.6, SQLite 3.50.4). ADR 0002 already states that
adding a field to a domain model requires a database migration; the strategy was left
open (step 4.7 removed the "migrations (via SQLModel)" line from ARCHITECTURE §1).

Step 5 is the first schema change on existing tables: `agent_specs` gains a `NOT NULL`
column (`reasoning_tier`), `blocking_questions` and `deliverables` gain a nullable
`task_id`, and `agent_states` loses `current_task_summary`. Two new tables (`tasks`,
`task_dependencies`) need nothing: `create_all` creates a missing table in an existing
database and leaves the others untouched (checked).

Today nothing needs migrating: no database file exists, the smoke scripts use
in-memory databases, and no application code builds a file database (the FastAPI app,
which will call `create_db_and_tables()` at startup, is not written yet).

SQLite constraints on any future migration (checked): `ALTER TABLE ... ADD COLUMN ...
NOT NULL` fails without a `DEFAULT`, so a migrated table would carry a `DEFAULT` that a
new table does not have, unless the table is rebuilt; `DROP COLUMN` is supported.
`PRAGMA user_version` stores an integer reserved for the application, readable and
writable through the project's async engine.

---

## Decision

### Drop and recreate in v0.1, behind a schema version guard

A schema change is applied by deleting the database file and creating it again. No
migration code is written in v0.1.

So that an outdated database fails clearly instead of with `no such column`:

- A `SCHEMA_VERSION` constant in `db/` numbers the table definitions, starting at 1
  with the step 5 schema.
- `create_db_and_tables()` writes `SCHEMA_VERSION` into `PRAGMA user_version` when it
  creates the tables of a new database. A database that already has tables and holds
  another version — including 0, a database created before the guard — is refused
  with an error that names the version found, the version expected and the file to
  delete. Nothing is created or changed in that case.
- A test computes a fingerprint of the tables' DDL and fails when the definitions
  change while `SCHEMA_VERSION` does not, so the guard cannot be forgotten.

The guard relies on an SQLite pragma; v0.1 runs on SQLite only (ADR 0003).

### Exit condition

Drop and recreate stays acceptable while no database holds data the user cares about.
Before the first one does — at the latest when the FastAPI app makes onboarding usable
end to end, since an org costs paid LLM calls to generate — a migration tool replaces
it: Alembic or hand-written migrations keyed by `user_version`, decided then in a new
ADR that supersedes this one. The guard's version number becomes the starting point
of either.

---

## Alternatives Considered

| Option | Reason rejected |
| --- | --- |
| **Alembic now** | New dependency, migration directory and async `env.py` to write and test, with nothing to migrate yet. Its batch mode (rebuild the table, copy the rows, rename) handles SQLite's limited `ALTER`; it stays the first candidate at the exit condition. |
| **Hand-written migrations keyed by `user_version` now** | Same lack of a consumer. Adding a `NOT NULL` column needs either a `DEFAULT` in the DDL, which makes a migrated database differ from a new one, or a hand-written table rebuild — what Alembic's batch mode already provides. |
| **Drop and recreate without a guard** | An outdated database fails at the first read of a new column with `no such column`, which does not say that the file must be deleted. |
| **Automatic sync at startup** (reflect each table, add missing columns) | Cannot add a `NOT NULL` column without a default, nor drop or rename one; changes the user's database silently. |

---

## Consequences

**Positive:**

- No migration code and no dependency before there is data to keep.
- An outdated database is refused at startup with an actionable message, before any
  read or write.
- The test ties every table change to a version change, so the version is always the
  one of the code.

**Negative:**

- Every schema change in v0.1 destroys the database: the org, its conversations and
  the interview must be produced again (paid LLM calls).
- The exit condition is a commitment: the migration tool must exist before the first
  database worth keeping.
- `SCHEMA_VERSION` must be bumped by hand; the fingerprint test only reminds.

**Related:** ADR 0002 (domain models vs tables), ADR 0003 (async SQLite sessions),
ADR 0011 (`Task` entity, the first schema change), ARCHITECTURE §3 (DB engine setup).
