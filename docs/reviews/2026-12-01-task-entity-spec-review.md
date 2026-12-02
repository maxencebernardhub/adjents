# Spec Compliance Review — Task Entity and Routing Inputs (step 5)

**Date**: 2026-12-02
**Branch**: `feat/task-entity` (HEAD `efb6ebd`, from `main` at `297b76f`)
**Reviewer**: spec-reviewer subagent; findings verified by the main session
**Verdict**: ⚠️ Partially compliant in the strict sense — every decision implemented
and tested, no violation; 6 findings (1 🟠, 5 🟢) and 1 deviation, all confirmed and
fixed in block 6

---

## Scope and method

Spec sources: Feature Brief `docs/specs/2026-12-01-task-entity.md` and plan
`docs/specs/2026-12-01-task-entity-plan.md` (current text, made precise during the
implementation); ADRs 0011, 0014, 0015, 0004 (amendment of 2026-12-01), and 0002,
0003, 0009 where they constrain the changes; ARCHITECTURE §1, §3, §5, §6, §8 and the
README tree; `.claude/CLAUDE.md`; the step 5 sections of `PROJECT_STATE.md`.

The subagent was given the step 4.7 conventions, the 12 decisions taken with the user
during the implementation (to be reported, if at all, as deviations with an argument)
and the items routed to later steps (agent loop, steps 7.3, 8.2 / 8.5b, 10.1,
MessageDispatcher, FastAPI app, foreign keys and indexes, transactional DDL, UTC
normalization, pickling of errors). Every finding had to be proven by code, a test
run or a probe.

It ran read-only: the full diff `main..HEAD` (32 files) and the full content of the new
modules; `ruff check`, `ruff format --check`, `mypy --strict` on `adjents/` and
`tests/` (70 files, clean) and on `scripts/smoke_team_setup.py` (clean); `pytest`
(833 passed); probes in the session scratchpad (model-check messages, `creates_cycle`
edge cases, 28 conversion functions, 14 tables, no column default, index or foreign
key; DDL and `PRAGMA` not rolled back inside `engine.begin()`); a mutation of a
model-check message on copies of the module and its tests. The working tree was clean
afterwards.

## Results by spec source

| Source | Result |
| --- | --- |
| Brief — acceptance criteria (23) | ✅ 21; ⚠️ 2: model checks "never quoting a value" untested (N1); documentation (N3–N5) |
| Brief — edge cases, dependencies, constraints (12) | ✅ all |
| Plan — blocks 1–5 | ✅ all (§6 comment added, decision 12) |
| ADR 0011 §1, §2, §4, §5, §7 | ✅ |
| ADR 0014 | ✅ |
| ADR 0015 §1, §3 | ✅ |
| ADR 0004 amendment | ✅ |
| ADRs 0002, 0003, 0009 | ✅ (`tasks/models.py` imports no database code; SQLite only; the tier is not a structural field) |

About 236 docstring, comment, ARCHITECTURE and README statements added or changed on
the branch were checked accurate; 4 were not (N2–N5).

## Findings

Each finding was verified by the main session before any fix.

### N1 🟠 — model-check messages: "never quoting a value" untested

- **Source**: Brief, acceptance criteria (model checks); Decisions log 2026-12-02.
- **Evidence**: `_assert_model_error` (`tests/test_models_tasks.py`) checked the error
  location, type and one word of the message only; the "error hides the input"
  contract test covers a type error on `description`. A message interpolating `id`
  and `title` left the 168 tests green (subagent's mutation).
- **Verified**: code read.
- **Fix**: the refusal tests pass sentinel values in `id`, `title` and `description`,
  and `_assert_model_error` asserts that neither a sentinel nor a date ("2026", the
  year of every input date) appears in `str(exc)`. Green at once; 6 mutations, one
  per message (`title`, `description`, a date, `id`, `task_id` interpolated), all
  caught. Commit `test(tasks): check that model check errors never quote the input`.

### N2 🟢 — `creates_cycle` docstring too absolute

- **Source**: Brief, edge cases (`new` already present).
- **Evidence**: "False otherwise, including when `new` is already among
  `dependencies`" holds only if the existing links are acyclic; with A→B and B→A
  present, adding A→B again returns `True`.
- **Verified**: probe in the main session (`True`).
- **Fix**: the `dependencies` argument is documented as assumed acyclic, each link
  checked by the function when it was added.

### N3 🟢 — ARCHITECTURE §3 over-generalizes the `Literal` convention

- **Evidence**: "Values an LLM produces are `Literal` aliases"; `visual_character` is
  produced by the LLM (`generator/org_generation.py:57`) and typed `VisualCharacter`,
  a `str` with an `enum` in its JSON Schema (step 4.7 decision).
- **Verified**: code read.
- **Fix**: "Values an LLM picks from a fixed set of words…", and `VisualCharacter`
  named as the `str` exception.

### N4 🟢 — "A migration tool replaces the guard"

- **Evidence**: ARCHITECTURE §3 (DB engine setup); per ADR 0014 the migration tool
  replaces drop and recreate, and the guard's version number becomes its starting
  point.
- **Verified**: ADR 0014 "Exit condition" read.
- **Fix**: sentence rewritten after the ADR.

### N5 🟢 — "Related ADRs" not updated in two changed modules

- **Evidence**: `db/convert/agents.py` listed 0002 and 0004 only (it now maps
  `reasoning_tier` with `cast`, the task link, and no task field in `AgentState`);
  `db/convert/deliverables.py` listed 0002 only.
- **Verified**: code read.
- **Fix**: 0004 (amended), 0011, 0015 added to the first; 0011 to the second.

### N6 🟢 — line count in `PROJECT_STATE.md`

- **Evidence**: block 1 records `test_models_tasks.py` "0 → 538";
  `git show 4fc8dc5:backend/tests/test_models_tasks.py | wc -l` gives 539 (ruff added
  a line when it reordered the imports, after the count).
- **Verified**: command run.
- **Fix**: corrected in the `docs(state)` commit of block 6.

### D1 — LLM-facing descriptions in Python source (deviation)

- **Source**: `.claude/CLAUDE.md`, "No prompt strings in Python source".
- **Evidence**: the descriptions of `TaskPriority`, `TaskComplexity` and
  `ReasoningTier` (`tasks/models.py`, `agents/models.py`) are read by the LLM through
  structured outputs.
- **Assessment**: justified — ADRs 0011 §1 and 0015 §1 decide that each alias carries
  its own description into the JSON Schema; loading the texts from a prompt file would
  tie a type to `PromptLoader` and to file reads at import time. The exception was
  written nowhere.
- **Decision (user)**: option B of 3 — the exception is stated in ARCHITECTURE §3 and
  in the rule of `.claude/CLAUDE.md`. Rejected: ARCHITECTURE only (the rule read first
  would still contradict the code), recording it in this report only (the finding
  would come back at every review).

## Unverified by the subagent

- That SQLModel cannot type a column as a `Literal`, and that a field description
  replaces the alias description: both were probed by the main session during the
  implementation (blocks 2a and 1, recorded in `PROJECT_STATE.md`).
- The frontend half of `make lint` / `typecheck` / `test` (no frontend file changed)
  and the smoke script run (its mock mode was run in block 2a).

## Already routed, not counted

The `AgentStatus.WAITING_FOR_HUMAN` docstring ("Blocked on a `BlockingQuestion`")
contradicts ADR 0011; its meaning is decided with the agent loop (Technical debt).

## Outcome

Fixed in block 6: N1 (test), N2–N5 and D1 (documentation), N6 (`PROJECT_STATE.md`).
No finding routed to a later step.
