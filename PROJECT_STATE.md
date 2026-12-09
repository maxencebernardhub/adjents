# Project State

> Updated: 2026-12-09 | Branch: refactor/walkthrough-interview | Milestone: v0.1 — MVP

---

## Milestone progress — v0.1

Legend: ✅ done · ⏳ in progress · ⚠️ done with open findings · — to do · n/a not applicable.
"TDD" = tests and code written together in red → green cycles. "Step N" refers to
the Next steps plan below.

| Feature | Feature Brief | Implementation Plan | TDD (tests → code) | Smoke Test | Spec Review | Code Review | Merged |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Project scaffold | n/a | n/a | n/a | n/a | n/a | n/a | ✅ |
| Core Pydantic models (`AgentSpec`, `AgentState`, `Message`, etc.) | n/a | n/a | ✅ | n/a | ✅ ² | ✅ ² | ✅ |
| Database layer (SQLModel + SQLite) | n/a | n/a | ✅ | n/a | ✅ ² | ✅ ² | ✅ |
| Generator Agent — interview | ✅ | ✅ | ✅ | ✅ | ✅ ³ | ✅ ³ | ✅ |
| Generator Agent — org generation | ✅ | ✅ | ✅ | ✅ | — (step 7) | ✅ ¹ | ✅ |
| Post-generation team setup (user ↔ agents) | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ (step 8) | ✅ |
| Task entity (per-agent task queue) + routing inputs | ✅ | ✅ | ✅ | n/a | ✅ | ✅ | ✅ |
| LLM router | — (step 10) | — | ⏳ (Anthropic only) | — | — | — | — |
| LLM clients (Ollama, Anthropic, OpenAI, Google) | — (step 10) | — | ⏳ (Anthropic only) | — | — | — | — |
| Async message dispatcher | — | — | — | — | — | — | — |
| Agent loop (asyncio, pause/resume, work hours) | — | — | — | — | — | — | — |
| Memory layer (Chroma — per-agent + global KB) | — | — | — | — | — | — | — |
| Deliverables output (`data/outputs/`) | — | — | — | — | — | — | — |
| FastAPI app + REST routes | — | — | — | — | — | — | — |
| WebSocket handler (real-time agent state) | — | — | — | — | — | — | — |
| Onboarding view (React) | — | — | — | — | — | — | — |
| 2D workspace (PixiJS) | — | — | — | — | — | — | — |
| Org chart view (React) | — | — | — | — | — | — | — |
| Blocking questions UI | — | — | — | — | — | — | — |
| Deliverables view (React) | — | — | — | — | — | — | — |

¹ Informal subagent review in May 2026, no written report. A full written code review
is re-run during the walkthrough step, since the code will change significantly
(SDK upgrade, Claude 5.5 migration, file splits).

² Reviewed in step 4.5 (spec) and 4.6 (code); step 4.7 fixed every finding routed to
it. Findings routed to other steps (6–8, Technical debt) are tracked there.

³ Reviewed in step 6.5 (spec and code); step 6.5 fixed every finding routed to it.
Findings routed to other steps (10.1, 10.2, Technical debt) are tracked there.

---

## Environment

| Step | Status |
| --- | :---: |
| `.env` created from `.env.example` | ✅ |
| `git init` + scaffold commit | ✅ |
| `uv sync` (backend deps) | ✅ |
| `pnpm install` (frontend deps) | ✅ |
| Ollama running + model pulled (`qwen3.5:9b`) | ✅ |
| `backend/.venv` rebuilt after project move out of Dropbox (2026-10-16) | ✅ |
| VS Code workspace settings: interpreter pinned, terminal venv activation off (2026-10-16) | ✅ |
| pnpm 12.15.0 used in `frontend/` via `packageManager` (auto-switch, global pnpm untouched) (2026-10-22) | ✅ |
| Ollama update + local model review | — (step 10) |

---

## Last session — 2026-05-20

- Ollama model pulled (`qwen3.5:9b`) — local inference ready
- Core Pydantic models implemented (TDD, 44 tests, ruff + mypy --strict clean):
  - `agents/models.py` — `AgentSpec`, `AgentState`, `AgentStatus` (`StrEnum`), `Skill`, `BlockingQuestion`
  - `messaging/models.py` — `Message`, `Conversation`
  - `memory/models.py` — `Memory`
  - `projects/models.py` — `Project`, `ProjectStatus` (`StrEnum`)
  - `deliverables/models.py` — `Deliverable`
- Database layer implemented (TDD, 80 tests total, ruff + mypy --strict clean):
  - `db/tables.py` — 9 SQLModel table classes (one per domain model)
  - `db/engine.py` — async engine (`aiosqlite`), `create_db_and_tables`, `get_session`
  - `db/convert.py` — 18 `to_table`/`from_table` functions; JSON + ISO 8601 serialization
  - `tests/conftest.py` — shared async in-memory fixture for DB tests
- ADR 0002 (séparation Pydantic/SQLModel), ADR 0003 (sessions async), ADR 0004 (BlockingQuestion) documentés
- `feat/core-pydantic-models` mergé dans main, branche locale supprimée

**Stopped at:** merge complete — ready for Generator Agent feature spec

---

## Last session — 2026-05-20 (continued)

- Feature spec written and validated: Generator Agent — interview
  - `docs/specs/2026-05-20-generator-agent-interview.md` — full Feature Brief
  - `docs/specs/2026-05-20-generator-agent-interview-roleplay.md` — annotated interview flow example
    (reference for writing the interview prompt)
- Key design decisions:
  - Interview = structured (12 mandatory items) + conversational (adaptive order)
  - End condition: `ready_to_generate: true` flag in the LLM JSON payload
  - Feature 1 output: SQLite transcript + structured `BusinessContext` Pydantic model
  - Skills: intent-level in Feature 1; details co-constructed per agent post-onboarding (dedicated future feature)
  - LLM routing: driven by configured API keys — no forced provider order, Ollama valid for fully local setups

**Stopped at:** Feature Brief validated — ready for implementation plan (Phase 2 of /feature)

---

## Last session — 2026-05-21

- Implementation plan written and saved: `docs/specs/2026-05-20-generator-agent-interview-plan.md`
- Full TDD implementation of Generator Agent — interview (T1–T7):
  - `generator/models.py` — `BusinessContext` Pydantic model
  - `db/tables.py` + `db/convert.py` — `BusinessContextTable` + convert functions
  - `prompts/loader.py` — `PromptLoader` (.md files, YAML frontmatter, `{variable}` rendering)
  - `llm/anthropic_client.py` — async `AnthropicClient` wrapper
  - `router/router.py` — minimal `LLMRouter` (Anthropic-only, reads `ANTHROPIC_API_KEY`)
  - `prompts/generator/interview.md` — real interview prompt (12 mandatory items, closing sequence)
  - `prompts/generator/extract_business_context.md` — extraction prompt (transcript → BusinessContext JSON)
  - `generator/interview.py` — `GeneratorInterview` orchestration (multi-turn, retry, persist, resume)
  - `scripts/smoke_generator_interview.py` — end-to-end smoke test (real API, in-memory SQLite)
- 128 tests passing, ruff + mypy --strict clean
- Smoke test validated: `BusinessContext` correctly produced for Alex Chen / Luminescence scenario
- Code review (subagent) identified 1 blocking + 4 warnings + 1 spec gap → all fixed:
  - `ValidationError` from LLM extraction now wrapped in `InterviewError`
  - `_completed` flag prevents duplicate `BusinessContext` on repeated `reply()` calls
  - `LLMRouter` no longer stores the raw API key in memory
  - Kickoff string moved from Python source to `interview.md` frontmatter
  - `assert` guards replaced with explicit `InterviewError` raises
  - `existing_tools` added as 12th mandatory item
- 130 tests passing after fixes

**Stopped at:** code review fixes committed — ready for merge to main

---

## Last session — 2026-05-22

- `feat/generator-agent-interview` merged into `main`, local branch deleted
- Branch `feat/generator-org-generation` created
- Full brainstorming + design for Generator Agent — org generation:
  - Single LLM call (global coherence over per-domain generation)
  - `visual_character` from predefined list injected into prompt
  - `AgentState` created in `generate()` alongside `AgentSpec` (no orphan invariant)
  - `prompts/agent/intro.md` deferred to post-generation team setup feature
  - Validation: structural invariants extracted as pure function + retry with LLM feedback
- ADR 0005 created: org restructuring deferred to v0.2; Generator Agent orchestrates
  with N-1/N-2 consultation; micro-adjustments via parent agent (v0.2); upsert-safe `generate()`
- ADR 0006 created: post-generation team setup; agents start `is_paused=True`;
  N-1 agents (not Generator Agent) conduct introduction conversations; skippable
- `docs/VISION.md` updated: post-gen validation flow, restructuring flow, micro-adjustments,
  updated roadmap and scope
- `docs/ARCHITECTURE.md` updated: lifecycle diagram, AgentState invariant, visual_character
  constraint, restructuring safety note
- Feature Brief validated: `docs/specs/2026-05-22-generator-agent-org-generation.md`

**Stopped at:** Feature Brief validated — ready for implementation plan (Phase 2 of /feature)

---

## Last session — 2026-05-25

- Implementation plan written, reviewed, and finalised:
  `docs/specs/2026-05-25-generator-agent-org-generation-plan.md`
- Plan covers 4 tasks (T1 → T4) with full TDD detail:
  - T1 — `RawAgentData`, `OrgGenerationResult`, `OrgGenerationError`, `_validate_structure`
    (8 validation rules, 16 unit tests)
  - T2 — `prompts/generator/org_generation.md` (full prompt: JSON schema, org design
    rules, visual character list, scheduler guidance)
  - T3 — `GeneratorOrgGeneration` class + helpers (`_build_context_message`,
    `_parse_raw_agents`, `_resolve_and_build`, `_persist`) + 15 integration tests
  - T4 — `scripts/smoke_generator_org.py` (Sophie Dubois persona, ≥ 10 N-1,
    ≥ 15 N-2, ≥ 40 skills)
- Key design decisions documented in the plan:
  - `prompt.content` used instead of `prompt.render()` to avoid `str.format_map()`
    breakage on user-supplied curly braces; prompt still lives in the `.md` file
  - `work_hours` current format (`"HH:MM-HH:MM"`) is a known v0.1 simplification:
    per-agent schedules ✅ supported; day-of-week granularity → v0.2
  - Validation rule added for `scheduler_interval_seconds` range (300–3600)
  - Edge case documented: `level=0` with non-null `parent_temp_id` is an explicit
    validation failure (separate from the "exactly one COO" rule)

**Stopped at:** implementation plan finalised — ready for TDD implementation (Phase 4)

---

## Last session — 2026-05-25 (continued)

- Full TDD implementation of Generator Agent — org generation (T1 → T4):
  - T1 — `generator/org_generation.py`: `VALID_VISUAL_CHARACTERS`, `RawAgentData`,
    `OrgGenerationResult`, `OrgGenerationError`, `_validate_structure` (8 rules)
    → 16 unit tests, all pure (no DB, no LLM)
  - T2 — `prompts/generator/org_generation.md`: full prompt written (JSON schema,
    field rules, visual character list, org design rules)
  - T3 — `generator/org_generation.py` extended with `_build_context_message`,
    `_parse_raw_agents`, `_resolve_and_build`, `GeneratorOrgGeneration` class
    (generate + _call_llm retry loop + _persist)
    → 15 integration tests with mocked `AnthropicClient` and in-memory SQLite
  - T4 — `scripts/smoke_generator_org.py`: Sophie Dubois Creations persona,
    verifies ≥ 10 N-1, ≥ 15 N-2, ≥ 40 skills, all states paused
- 161 tests passing (130 existing + 31 new), ruff + mypy --strict clean
- Design decision: file kept at ~350 lines (docstrings + comments preserved);
  the 300-line guideline is a soft constraint — coherence > arbitrary split

**Stopped at:** TDD complete — ready for smoke test (requires real ANTHROPIC_API_KEY),
then code review + merge to main

---

## Last session — 2026-05-25 (session 3)

Smoke test debugging, architecture decisions, and smoke script enrichment for
Generator Agent — org generation.

### `AnthropicClient` rewritten to stream unconditionally (ADR 0007)

The Anthropic SDK raises `ValueError` for `messages.create()` with
`max_tokens > 8192` on Opus 4+ models (`MODEL_NONSTREAMING_TOKENS` threshold).
`GeneratorOrgGeneration` requires `_MAX_TOKENS = 32000` → first smoke run crashed.

Fix: `AnthropicClient.complete()` now always uses `messages.stream()` +
`get_final_text()`. Caller API unchanged. `tests/test_llm_anthropic.py`
rewritten with `_FakeStream` async context manager helper.

### Prompt design decisions (org_generation.md)

After analysis of multiple smoke runs, three prompt rules were revised through
discussion:

- **Rule #2 (domain merging)**: one N-1 per listed domain; if two domains truly
  overlap, the LLM may create one N-1 with a merged scope — not a hard ban.
- **Rule #3 (N-2 agents)**: N-2s created when the context shows ≥ 2 distinct task
  clusters; N-1 leaf nodes are explicitly valid. No fixed min or max. N-1 interviews
  will refine the org post-generation (consistent with ADR 0006).
- **Skills**: removed the arbitrary 1–5 cap. "At least 1 skill per agent, as many
  as needed to cover responsibilities; quality over quantity."

### Smoke script enrichment (smoke_generator_org.py)

- **Domains**: disambiguated overlapping entries — `"Content & Social Media"` +
  `"Social Media"` → `"Content Creation & Publishing"` + `"Social Media Management"`
- **Tasks**: split bundled entries into distinct sub-tasks per domain (B2B Sales,
  Content, Social Media, Customer Service, Finance) to give the LLM clear signals
  for N-2 creation
- **Thresholds revised**:
  - N-1: `≥ len(domains) - 1` (±1 tolerance for legitimate merges)
  - N-2: check removed — N-1 leaf nodes valid; count displayed as informational
  - Skills: proportional `≥ floor(1.5 × total_agents)` (robust to org size variance)

### `on_agent_ready` progress callback added to `generate()`

`GeneratorOrgGeneration.generate()` accepts an optional
`on_agent_ready: Callable[[str, int], None] | None = None` parameter, forwarded
to `_resolve_and_build()`. Called with `(name, level)` after each `AgentSpec` is
built. Used by `smoke_generator_org.py` to print live progress; designed for future
WebSocket streaming of org generation progress to the frontend.

### `_print_agent_details` added to smoke script

After the org tree summary, the smoke script now prints a detailed card per agent:
role, schedule (interval + work hours), responsibilities, skills (inputs/outputs/
review flag), and escalation rules. Sorted by level then name.

### Final state

- 31 tests passing (unchanged), ruff + mypy --strict clean
- Smoke test passes reliably: 10 N-1 agents, proportional skills, all states paused
- ADR 0007 created, ARCHITECTURE.md §2 updated, backend/README.md Scripts updated

**Stopped at:** smoke test validated manually — ready for code review + merge to main

---

## Last session — 2026-05-27

Code review of `feat/generator-org-generation` + two fixes applied:

- **Point 1** (`generator/org_generation.py` — `_parse_raw_agents`): `parent_temp_id`
  now explicitly cast via `str(raw_parent) if raw_parent is not None else None`,
  consistent with the `temp_id` field treatment. Guards against malformed LLM output
  (e.g. integer instead of string).
- **Point 2** (`generator/org_generation.py` — `_call_llm`): comment added above
  `messages` initialisation documenting the progressive-context retry strategy and
  the maximum history size (1 + 2×_MAX_RETRIES = 7 messages).
- 31 tests passing, ruff + mypy --strict clean after fixes.
- `feat/generator-org-generation` merged into `main`, local branch deleted.

**Stopped at:** merge complete — ready for next feature

---

## Last session — 2026-05-27 (continued)

Feature Brief written and validated for Post-generation team setup (user ↔ agents).

### Key design decisions

- **Two modes**: `TeamSetupOrchestrator` (sequential, all N-1s, depth-first) +
  `AgentReconfiguration` (any agent, any time, both in v0.1)
- **Conversation + extraction pattern** (ADR 0008): natural language turns, no per-turn JSON;
  single LLM extraction call at validation time
- **Direct reconfiguration in v0.1** (ADR 0009): all non-structural fields modifiable directly;
  `work_hours`, `responsibilities`, `role_description` get parent-mediated governance in v0.2
- **Depth-first traversal** + `navigation_stack` (`list[str]`): enables resume at any depth
  (N-2, N-3, etc.) after interruption
- **Frozen fields**: `domain`, `level`, `parent_id` (restructuring deferred to v0.2)
- **New models**: `ValidationSession`, `AgentValidationRecord` (Pydantic + SQLModel tables)
- **AgentState.status**: `PAUSED → IN_MEETING_1ON1` during conversation; `→ IDLE` at go-live
- **LLM**: `claude-sonnet-4-6` for conversations and extraction (to revisit after LLM Router feature)

### Artefacts

- `docs/specs/2026-05-27-post-generation-team-setup.md` — Feature Brief

**Stopped at:** Feature Brief validated — ready for implementation plan (Phase 2 of /feature)

---

## Last session — 2026-05-28

Implementation plan written and validated for Post-generation team setup.

### Plan design decisions (2026-05-28)

- **`complete_current_agent()` → always `str` (Option B)**: never returns `None`;
  when the subtree is exhausted, makes one final LLM call on the root agent for its
  team summary; caller detects completion via `record.navigation_stack == []`
- **`_advance_traversal` pure helper**: replaces the `_get_next_agent` pseudocode from
  the spec; handles backtracking internally via `while True` loop; takes
  `children_by_parent: dict[str, list[AgentSpec]]` (pre-loaded) — fully testable without DB
- **LLM client**: `AnthropicClient(api_key, model="claude-sonnet-4-6")` constructed
  directly by the caller — NOT via `LLMRouter.get_generator_client()` which returns
  `claude-opus-4-7`
- **`team_setup.py` line count exception**: file will exceed 300-line soft limit;
  splitting artificially would harm cohesion — documented as deliberate exception
- **`_call_extraction_llm` + `_apply_agent_updates` duplication**: ~70 lines duplicated
  between `TeamSetupOrchestrator` and `AgentReconfiguration`; accepted for v0.1

### Plan coverage

- 7 tasks (T1–T7), TDD order T1 → T2 → T3 → T4 → T5 → T6 → T7
- ~52 tests: T1 (9) + T2 (12) + T4 (49, including COO-only + resume + state revert) +
  T5 (7)
- `mini_org` + `coo_only_org` fixtures defined; mock LLM call ordering documented
- `stub_prompt_loader` fixture defined for T4 tests (T3 prompts not required for pytest)
- T7 (documentation updates) runs last, as part of phase 4

### Artefacts (2026-05-28)

- `docs/specs/2026-05-28-post-generation-team-setup-plan.md` — Implementation Plan
- `docs/specs/2026-05-27-post-generation-team-setup.md` — updated (Option B spec)

**Stopped at:** Implementation plan finalised — ready for TDD implementation (Phase 4 of /feature)

---

## Last session — 2026-05-28 (session 2)

Full TDD implementation of Post-generation team setup (T1 → T7, all complete).

### Files created

- `backend/adjents/db/tables.py` — `ValidationSessionTable`, `AgentValidationRecordTable`
- `backend/adjents/db/convert.py` — 4 new convert functions (session + record roundtrip)
- `backend/adjents/generator/team_setup.py` — `AgentValidationStatus`, `ValidationSession`,
  `AgentValidationRecord`, `TeamSetupError`, `_advance_traversal`, `_build_agent_context_message`,
  `TeamSetupOrchestrator` (full Mode 1 orchestration)
- `backend/adjents/agents/reconfiguration.py` — `AgentReconfiguration` (Mode 2 direct reconfiguration)
- `backend/adjents/prompts/agent/intro.md` — agent introduction + adjustment conversation
- `backend/adjents/prompts/agent/extract_agent_adjustments.md` — extraction prompt (JSON output)
- `backend/scripts/smoke_team_setup.py` — mock mode (automated assertions) + real mode
- `backend/tests/test_team_setup_models.py` — 9 pure roundtrip tests
- `backend/tests/test_team_setup.py` — 49 orchestrator tests (traversal, conversation, go-live, skip)
- `backend/tests/test_agent_reconfiguration.py` — 7 reconfiguration tests
- `docs/decisions/0008-team-setup-natural-conversation-extraction.md` — ADR
- `docs/decisions/0009-direct-agent-reconfiguration-v01.md` — ADR

### Test counts

- 238 tests passing (161 existing + 77 new), ruff + mypy --strict clean
- Smoke test: mock mode fully automated and passing

### Key decisions made during implementation

- `_advance_traversal` pure function handles backtracking via `while True` loop; takes
  `children_by_parent: dict` pre-loaded by caller — fully testable without DB
- `complete_current_agent()` always returns `str` (Option B); caller detects subtree
  completion via `record.navigation_stack == []`
- `sqlmodel.select` required (not `sqlalchemy.select`) for SQLModel's `exec()` to
  return typed model instances rather than `Row` tuples
- `_call_extraction_llm` + `_apply_agent_updates` (~70 lines) intentionally duplicated
  between `TeamSetupOrchestrator` and `AgentReconfiguration` — avoids cross-direction
  dependency between `generator/` and `agents/` for v0.1
- `team_setup.py` exceeds 300-line soft limit deliberately — splitting would harm
  cohesion; documented exception

**Stopped at:** T7 complete — feature ready for code review (Phase 5 of /feature)

---

## Last session — 2026-05-28 (session 3)

Bugfix: agent context injection for team setup was incomplete.

### Problem

`_build_agent_context_message` accepted a `direct_reports` parameter and built a
"Direct reports" block, but both call sites in `TeamSetupOrchestrator` passed empty
lists (`[], {}`), so agents never received information about their sub-agents. Additionally,
the direct reports block itself only projected name + role + skill names — omitting
responsibilities, work_hours, scheduler_interval_seconds, and escalation_rules.

Discovered via real-mode smoke test: Jordan (COO) never mentioned Alex, Maya, Felix;
Alex said "no direct reports" despite having Sam.

### Changes

- `backend/adjents/generator/team_setup.py`:
  - `_build_agent_context_message`: extended direct reports block to include
    responsibilities, work_hours, scheduler_interval_seconds, escalation_rules,
    and skill `requires_human_review` flag
  - `TeamSetupOrchestrator._load_direct_reports()`: new helper (SELECT by `parent_id`)
  - `start_agent_conversation()`: calls `_load_direct_reports` and passes result to context builder
  - `complete_current_agent()`: same fix for sub-agents opened during DFS traversal
  - Summary request message: reworded to explicitly ask the agent to present its team
- `backend/adjents/prompts/agent/intro.md`: added instruction to present direct reports
  in the opening message
- `backend/tests/test_team_setup.py`: added `test_build_agent_context_message_direct_reports_full_config`
  covering responsibilities, work_hours, scheduler_interval, escalation_rules, requires_human_review

`AgentReconfiguration` was already correct — it called its own `_load_direct_reports` and
passed the result to `_build_agent_context_message` (imported from `team_setup.py`).

**Tests:** 20/20 passing, ruff + mypy --strict clean.

**Stopped at:** bugfix complete — feature ready for code review (Phase 5 of /feature)

---

## Last session — 2026-05-28 (session 4)

Spec compliance review (Phase 5 of /feature) completed by spec-reviewer subagent.

### Process additions

- Created `~/.claude/agents/spec-reviewer.md` — new specialized subagent for spec
  compliance review (distinct from code-reviewer: checks "was the right thing built?"
  vs "was it built right?")
- Updated `~/.claude/skills/feature/SKILL.md` — inserted Phase 5 (Spec Compliance
  Review) between TDD and Code Review; renumbered Code Review → Phase 6, Commit/PR → Phase 7
- Created `docs/reviews/` directory for storing spec-reviewer and code-reviewer reports

### Spec compliance review results

Full report: `docs/reviews/2026-05-28-post-generation-team-setup-spec-compliance.md`

**Verdict: ⚠️ Partially compliant.** 3 violations, 5 gaps, 3 deviations identified.

Items to address before code review:

| # | Type | Description |
| --- | --- | --- |
| V1 | Violation | `active_agent_id = None` instead of `root_agent_id` after subtree exhaustion (`team_setup.py:451`) |
| V2 | Violation | Feature Brief text outdated vs ADR 0006 — fix by updating Feature Brief, not reverting `intro.md` |
| V3 | Violation | `AgentReconfiguration` raises `ValueError` instead of `TeamSetupError` on retry exhaustion |
| G1 | Gap | No `_log.warning()` when frozen fields are dropped in `_apply_agent_updates` |
| G2 | Gap | No `_log.warning()` when skill name not found (remove/update) |
| G3 | Gap | `skip_agent()` returns `str` instead of `dict[str, Any]` per spec |
| G4 | Gap | `skip_all()` returns `None` instead of `dict[str, Any]` per spec |
| G5 | Gap | `get_subtree_summary()` doesn't handle `agent_id=None` (full-org case) |

Deviations (non-blocking, noted as tech debt):

- D1: `_MAX_RETRIES` module-level vs class attribute
- D2: `_build_agent_context_message` imported from `generator/` into `agents/` (cross-direction dep)
- D3: `_call_extraction_llm` signatures diverge between the two classes

**Stopped at:** spec compliance review complete — next: address V1/V2/V3/G1-G5, then Phase 6 (code review)

---

## Last session — 2026-05-29

Spec compliance corrections applied to `feat/post-generation-team-setup`.

### All 11 findings resolved (3 violations, 5 gaps, 3 deviations)

**New shared modules created:**

- `backend/adjents/errors.py` — `TeamSetupError` moved here from `team_setup.py`
  (breaks the `generator/ → agents/` import direction V3+D2 required)
- `backend/adjents/utils/__init__.py` + `backend/adjents/utils/agent_context.py` —
  `_build_agent_context_message` moved here from `team_setup.py` (D2: no more
  cross-direction import)

**Code changes:**

- V1: `complete_current_agent()` now sets `record.active_agent_id = root_agent_id`
  (not `None`) before delivering the final team summary
- V3: `AgentReconfiguration._call_extraction_llm` now raises `TeamSetupError` instead
  of `ValueError` on retry exhaustion
- G1: `_log.warning("Dropping frozen field %r for agent %s", ...)` added to both
  `_apply_agent_updates` copies
- G2: `_log.warning(...)` added for skill-not-found (remove and update paths) in both files
- G3: `skip_agent()` returns `dict[str, Any]` with `"summary"` and `"warning"` keys;
  warning includes agent name and ID
- G4: `skip_all()` returns `dict[str, Any]` with `"summary"` and `"warning"` keys
- G5: `get_subtree_summary(agent_id: str | None)` — `None` now returns full org
- D1: `_MAX_RETRIES: int = 3` as class attribute in both `TeamSetupOrchestrator` and
  `AgentReconfiguration` (was module-level)
- D3: `_call_extraction_llm(conversations: list[str])` signature harmonized

**Documentation updated:**

- `docs/specs/2026-05-27-post-generation-team-setup.md` — V2: COO intro rule corrected
  to reflect ADR 0006 (agents present direct reports); new shared modules added
- `docs/reviews/2026-05-28-post-generation-team-setup-spec-compliance.md` — all findings
  updated to ✅, verdict changed to "Fully compliant (post-corrections)"

**Test count:** 244 tests passing (238 → +6 new), ruff + mypy --strict clean.

**Stopped at:** all spec compliance corrections done — ready for Phase 6 (code review)

---

## Last session — 2026-06-02 (logged retroactively)

- Phase 6 code review run by the `code-reviewer` subagent:
  `docs/reviews/2026-05-29-post-generation-team-setup-code-review.md`
  — verdict **changes requested**: 2 blockers (B1 silent JSON corruption of
  `responsibilities` / `escalation_rules` in `_apply_agent_updates`; B2
  `team_setup.py` at 839 lines), 5 warnings (A1–A5), 3 notes (N1–N3). Not addressed yet.
- `fc90cb3`: frontend lint fix (non-null assertion removed, `vite.config.ts` excluded
  from ESLint).

**Stopped at:** code review written, findings not addressed, branch not merged.

---

## Last session — 2026-10-16

Re-entry session after a ~4.5-month break. Goal: restore context, audit the repo state,
and agree on a detailed, step-by-step action plan.

### Findings

- `PROJECT_STATE.md` was stale: the 2026-06-02 code review and its open findings were
  not recorded (now logged above).
- **Broken local environment**: the project was moved from Dropbox to `~/dev/adjents`.
  Python venvs are not relocatable — entry-point scripts in `backend/.venv/bin/` kept
  absolute shebangs to the old path → `uv run pytest` failed and mypy reported 57
  import errors. In addition, the VS Code Python extension and the Claude Code
  extension injected a stale `VIRTUAL_ENV` into integrated terminals.
- **Pre-existing frontend check failures** (present on main since scaffold `af912bc`):
  Prettier flags `pnpm-lock.yaml` / `pnpm-workspace.yaml` (no `.prettierignore`);
  `vitest run` fails with "No test files found"; `tsc --noEmit` fails on the
  `./index.css` side-effect import (missing Vite client types under TypeScript 6).
- **Architecture gap**: VISION §3.3 and ARCHITECTURE §5 (agent loop step 4) rely on a
  per-agent task queue, but no `Task` entity exists in the models, tables or
  ARCHITECTURE §3.
- **ADR 0007 rationale inaccurate**: in the installed SDK (`anthropic` 0.103.1),
  `MODEL_NONSTREAMING_TOKENS` only lists Opus 4.0 / 4.1. The constraint that actually
  applies to every model is the SDK's expected-duration check (`3600 × max_tokens /
  128000` s > 600 s ⇒ `ValueError`, i.e. non-streaming fails above ~21,333
  `max_tokens`). The decision (always stream) stays valid; the rationale must be fixed.
- Hard-coded model IDs (`claude-opus-4-7`, `claude-sonnet-4-6`) are a generation behind
  (current: Opus 5.5 / Sonnet 5.5). Dependencies are ~5 months old.

### Done

- `backend/.venv` deleted and rebuilt from `uv.lock` (`uv sync --all-groups`).
- VS Code workspace settings (`.vscode/settings.json`, git-ignored):
  `python.defaultInterpreterPath` pinned to `backend/.venv`,
  `python.terminal.activateEnvironment: false`, `claudeCode.usePythonEnvironment: false`
  — `uv run` is the single way to run Python tools.
- Backend checks green on `feat/post-generation-team-setup`: ruff ✅, mypy --strict ✅,
  244 tests ✅.
- Milestone table restructured (Feature Brief / Implementation Plan / TDD / Smoke Test /
  Spec Review / Code Review / Merged).
- Detailed action plan agreed (see Next steps).

### Decisions

- **One branch open at a time**: each step = branch from up-to-date main → work → PR →
  merge → delete branch. No parallel branches ⇒ no merge conflicts by construction.
- **Merges via GitHub PRs** ("Create a merge commit", consistent with earlier merges).
- `feat/post-generation-team-setup` is merged with its known review findings documented
  in the PR (no runtime caller exists yet — only the smoke script); fixes in step 8.
- **File size rule** (to be written into CLAUDE.md in step 1): source modules — 300
  lines = review trigger ("more than one responsibility?"), 500 lines = hard limit,
  docstrings included; tests — one test file per source module; smoke scripts — no cap,
  but shared helpers extracted to `scripts/_common.py` beyond 400 lines; docs — no limit.
- **No retroactive Feature Brief / Implementation Plan** for core models + DB layer —
  their decisions already live in ARCHITECTURE §3 and ADRs 0002–0004.
- **Retroactive spec + code reviews** for core models, DB layer, interview and org
  generation (steps 4, 6, 7).
- **Docstrings**: Google style; module docstring = purpose + place in the flow + entry
  points + related ADRs; comments explain *why*, not *what*. Written by Claude,
  explained to and validated by the user.
- Technical explanations (agents as data, message passing, scheduler choice, frontend
  tooling) are documented in ARCHITECTURE.md / READMEs / config comments — CLAUDE.md
  only gets one-line pointers to keep the context window small.
- Local model choice (Ollama) is revisited in step 10, with fresh research and a mini
  benchmark on the target machine (Apple M4 Pro, 24 GB RAM).

- PR #1 opened; its frontend CI job failed on the pre-existing Prettier issue. The
  GitHub Actions CI (`.github/workflows/ci.yml`, from the scaffold) had in fact been
  red on main since 2026-06-02 (ESLint, fixed by `fc90cb3`). Step 2.4 was moved to
  step 0.5b so that main is green before the step-by-step workflow starts: the 4 CI
  frontend commands (`pnpm lint`, `format:check`, `typecheck`, `test --run`) now
  pass locally.

**Stopped at:** step 0 complete — PR #1 merged on 2026-10-16 (merge commit `897b6fe`),
branch deleted, CI green on main. Next: step 1.

---

## Last session — 2026-10-22

Step 1 — architecture rationale documented (branch `docs/architecture-rationale`).
Documentation only, no code change.

### Done (2026-10-22)

- Step 0.6 confirmed: PR #1 merged (`897b6fe`), CI green on main.
- ARCHITECTURE §3: new subsection "Agents are data, not code" (what agents-as-code
  would mean, why it is impossible, what an agent is instead, impact, trade-offs).
  Placed inside §3 rather than as a new top-level section, so that the §-numbers
  referenced by ADRs and specs stay valid.
- **ADR 0010** — Agents are data, not code (recorded retroactively: the decision is
  structural, hard to reverse, had real alternatives, and will be challenged by
  executable skills in v0.2). The planned `Task` ADR becomes **ADR 0011**.
- ARCHITECTURE §4 rewritten: "Status: not implemented yet" for the
  `MessageDispatcher`; typed message passing explained (mailbox / email analogy,
  Pydantic `Message`); why not direct calls (blocking, deadlocks, no trace);
  trade-offs (indirection, manual correlation via `parent_message_id`, async
  debugging, persist messages before enqueuing); Redis path for a hosted version.
- ARCHITECTURE §5: "Status: not implemented yet" for the agent loop; open-question
  pointer for the missing `Task` entity (ADR 0011); "Why asyncio tasks and not
  APScheduler or Celery" rewritten (definitions, impact, trade-offs including the
  shared event loop, multi-tenant outlook).
- ARCHITECTURE §2: "Each module is 100–300 lines" aligned with the new file size rule.
- `.claude/CLAUDE.md`: one-line "Why:" pointer per architecture rule; "prompt file"
  → "shared prompt templates" (matches the code); file size rule + docstring
  convention (replace "No >300-line files"); `@` imports of VISION / ARCHITECTURE /
  PROJECT_STATE replaced by plain paths (an `@path` import loads the whole file into
  the context — ~2,400 lines); pre-commit command aligned to
  `make lint && make typecheck && make test`.

### Decisions (2026-10-22)

- Placement of "Agents are data, not code" inside §3 (no renumbering).
- "SQLite is the source of truth" to be promoted to a cross-cutting principle →
  step 9 (see Technical debt).
- Outdated `google-generativeai` name → fixed in step 2.1.

**Stopped at:** step 1 complete — PR #2 merged on 2026-10-22 (merge commit `84dbdbd`),
branch deleted. Next: step 2.

---

## Last session — 2026-10-22 (step 2)

Step 2 — dependency update (branch `chore/deps-update`). Versions checked on PyPI / npm /
GitHub, not from memory; every major bump reviewed against its changelog or migration
guide before upgrading.

### Backend (2026-10-22)

- `pyproject.toml` lower bounds raised to the latest stable releases, then
  `uv lock --upgrade` and `uv sync --all-groups` (72 locked packages updated, 14
  transitive added, none removed).
- Major bumps: `anthropic` 0.103.1 → 2.1.0, `openai` 2.37.0 → 3.36.1 (not imported yet).
  Notable minors: `sqlalchemy` 2.0 → 2.1, `fastapi` 0.136 → 0.159, `ruff` 0.15 → 0.17,
  `mypy` 2.1 → 2.4.
- `anthropic` 1.x: transport moved from `httpx` to `httpx2` (Pydantic-maintained fork;
  `httpx` described upstream as no longer actively maintained); sampling parameters,
  Text Completions and legacy aliases removed. 2.x: API version `2026-10-21`, API key
  sent as `Authorization: Bearer`, one credential per client. **No code change needed**
  — `AnthropicClient` only uses `AsyncAnthropic(api_key=...)`, `messages.stream()` and
  `get_final_text()`.
- ruff, mypy --strict, 244 tests green with no code change; `smoke_team_setup.py` mock
  mode green.
- `google-generativeai` → `google-genai` in `.claude/CLAUDE.md` rule 6 and ARCHITECTURE
  §2; ADR 0001 amended (dated "Amendments" section, original text kept). ARCHITECTURE
  §12: mypy command aligned with the Makefile, `tsc` row added.

### Frontend and CI (2026-10-22)

- All dependencies bumped with pnpm (zustand held at 5.0.15 by pnpm's default
  `minimumReleaseAge`). Major bump: vitest 4 → 5 (no frontend tests yet,
  `--passWithNoTests` kept). TypeScript kept at 6.0.3 (see Technical debt).
- pnpm pinned to 12.15.0 via `packageManager` in `frontend/package.json`: pnpm switches
  to it automatically inside the project, the global pnpm (11.1.3) is untouched; CI
  reads the same field. Stale `minimumReleaseAgeExclude` entry removed.
- ESLint 10 debt resolved: `tseslint.config()` (deprecated) → `defineConfig()` from
  `eslint/config`; `parserOptions.project` → `projectService` (now also lints
  `vite.config.ts` instead of ignoring it); react-hooks flat preset; `ecmaVersion` 2022.
  Resolved rule set unchanged (164 rules, identical before/after).
- Vite 8 debt resolved: `vite.config.ts` type-checks against Vite 8.3.5, `pnpm build` OK,
  no change needed.
- `dist` added to `frontend/.prettierignore` (`pnpm build` then `make lint` failed).
- CI: `actions/checkout` v4 → v7, `astral-sh/setup-uv` v4 → v10.3.2 (full version: no
  floating major tags since v8), `pnpm/action-setup` v4 → v6, `actions/setup-node`
  v4 → v7, frontend job on Node 24.

### Smoke tests (2026-10-22, real API calls)

- `smoke_generator_org.py` (Opus 4.7) ✅ — 13 agents (10 N-1, 2 N-2), 36 skills.
- `smoke_team_setup.py --real` (Sonnet 4.6) ✅ — modes 1 and 2.
- `smoke_generator_interview.py` (Opus 4.7) ❌ — all 11 API calls succeeded, but the
  interview never reached `ready_to_generate`: the agent keeps asking for the daily
  rate (`financial_goals`) and the email / banking tools (`existing_tools`), which the
  scripted Alex Chen scenario never provides. Model behavior against an incomplete
  scenario, not an SDK regression → fixed in step 3 (3.4b).
- Confirms that `anthropic` 2.x (API version `2026-10-21`) works with the current
  `claude-opus-4-7` / `claude-sonnet-4-6` IDs.

### Open points

- pnpm 12 reports "Agent skills awaiting approval: pixi.js" — not approved; install works
  without it. Decision left to the user.
- Vite's type declarations reference `Buffer` (needs `@types/node`); hidden by
  `skipLibCheck: true`, so no package added.

**Stopped at:** step 2 complete — PR #3 merged on 2026-10-22 (merge commit `53d4bd5`),
branch deleted, CI green on main. Next: step 3.

---

## Last session — 2026-10-22 (step 3)

Step 3 — migration to the Claude 5.5 generation (branch `chore/claude-5-5-migration`).
Design session first: every LLM call, breaking change and SDK behavior reviewed against
the `claude-api` skill and the installed SDK sources (`anthropic` 2.1.0), then each
decision agreed one by one (see Decisions log, 2026-10-22, step 3).

### Findings (2026-10-22, step 3)

- Our calls never sent `thinking`, so Opus 4.7 / Sonnet 4.6 ran **without** thinking.
  On Opus 5.5 / Sonnet 5.5 thinking is always on and counts toward `max_tokens`.
- `get_final_text()` ignores `stop_reason`: a truncated or mid-stream-refused response
  is returned as if complete (the JSON retry loops then feed it back to the model), and
  a response with no text block (pre-output refusal, truncation during thinking)
  raises an uncaught `RuntimeError`.
- No assistant prefill, no `temperature` / `top_p` / `top_k`, no `tool_choice` are sent
  (all would return 400). ARCHITECTURE §8 still sketches `RouterDecision.temperature`.
- SDK non-streaming threshold re-verified in 2.1.0: `MODEL_NONSTREAMING_TOKENS` only
  lists Opus 4.0 / 4.1; the expected-duration check (`3600 × max_tokens / 128000` s >
  600 s ⇒ `ValueError`, i.e. > ~21,333) applies to every model, only for non-streaming
  `create()` without an explicit timeout — so ADR 0007's "no workaround exists" is
  also inaccurate (an explicit timeout bypasses the check).
- Server-side `fallbacks` only exist on `client.beta.messages`, and only trigger on
  refusals (not on overload / 5xx / rate limits).
- `model_hint` in prompt frontmatter is read by no code; model IDs were duplicated in
  the router, a smoke script literal, smoke docstrings / prints, prompts and docs.
- VISION §1.2 lists a per-agent *complexity threshold* produced by the Generator; it
  is missing from `AgentSpec`.

### Done (2026-10-22, step 3)

- ADR 0012 (provider-neutral LLM call contract) written; ADR 0007 and 0008 amended.
- `AnthropicClient` rewritten (TDD): `Effort` type in `llm/types.py`, required `effort`,
  explicit adaptive thinking with summarized display, `stop_reason` checked before
  the text, typed errors in `llm/errors.py`, DEBUG usage log, opt-in
  `adjents.llm.thinking` logger, `model` property. Callers pass their effort
  constants (done in 3.2: a required `effort` needs them to type-check); org
  generation `max_tokens` 32000 → 64000 at `high` effort.
- `LLMRouter`: Claude 5.5 IDs + `get_team_setup_client()`; no model ID hard-coded
  outside the router. Smoke scripts print the router's model, catch
  `LLMResponseError`, and accept `--llm-debug` (new `scripts/_common.py`).
- Docs: ARCHITECTURE §2 (streaming rationale, call contract), §8 (router status,
  `RouterDecision.temperature` → `effort`, Claude 5.5 IDs), §9 (`model_hint`
  informational); `backend/README.md`; `model_hint` in the 5 prompts.
- 282 tests (244 → 282), ruff + mypy --strict + frontend checks green.

### Smoke tests (2026-10-22, step 3, real API calls, `--llm-debug`)

| Smoke | Model | Result | Calls | Output tokens (max per call) | Duration |
| --- | --- | --- | --- | --- | --- |
| `smoke_team_setup.py --real` | `claude-sonnet-5-5` | ✅ modes 1 and 2, `work_hours` change applied | 13 | 2,157 (383) | 28 s |
| `smoke_generator_interview.py` | `claude-opus-5-5` | ✅ `ready_to_generate` reached, `BusinessContext` complete | 12 | 10,689 (1,863) | 1 min 52 s |
| `smoke_generator_org.py` | `claude-opus-5-5` | ✅ all assertions | 1 | 28,256 | 3 min 53 s |

- Cost: about $0.80 of output tokens (measured) plus an estimated ~$0.30 of input
  (input tokens are not logged) — about $1.1, within the ~$1.5–2 estimate.
- `max_tokens` caps confirmed with margin: 16000 vs 1,863 max; 64000 vs 28,256.
- Sonnet 5.5 at `medium` produced no thinking summaries on team setup conversations
  (12–383 output tokens per call): it barely thinks on these simple turns.
- **Behavior shift on org generation**: Opus 5.5 at `high` generated a much larger org
  for the same Sophie Dubois scenario — 29 agents (10 N-1, 18 N-2), 88 skills — vs
  13 agents (10 N-1, 2 N-2), 36 skills with Opus 4.7 in step 2. Its thinking summary
  shows deliberate choices (two specialists per lead, one leaf N-1). Not a failure
  (prompt rule #3: N-2 when ≥ 2 task clusters); whether this size is desirable is
  decided in the prompt audit (step 7.3).

**Stopped at:** step 3 complete — PR #4 merged on 2026-10-22 (merge commit `307795e`),
branch deleted, CI green on main. Next: step 4.

---

## Last session — 2026-10-23 (step 4, part 1 — complete)

Step 4 — walkthrough of the foundations (branch `refactor/walkthrough-foundations`).
Part 1 = setup + commented reading 4.1 → 4.3 (no code change); part 2 = 4.4 → 4.7.
Full notes (explanations, Q&A, findings, decisions) in
`docs/walkthroughs/step-4-foundations.md`. Every library / SDK behavior stated was
checked by running code against the installed versions (Pydantic, SQLAlchemy,
SQLModel, aiosqlite, pytest-asyncio, `anthropic` 2.1.0 sources), not from memory.

### Done (2026-10-23)

- 4.0: branch created from `main` (`307795e`); step 3 "Stopped at" corrected; base
  green (282 tests).
- 4.1: domain models walked through (6 modules + tests). 12 findings (F1–F12), no
  runtime bug; decisions Q1–Q3 (see Decisions log, 2026-10-23).
- `docs/walkthroughs/` created; `docs/reviews/` and `docs/walkthroughs/` added to the
  repository trees of `README.md` and ARCHITECTURE §1.
- 4.2: database layer walked through (`tables.py`, `convert.py`, `engine.py` +
  `conftest.py` and the 2 DB test files). 19 findings (F13–F31), no active bug —
  `engine.py` has no caller yet, but its relative DB path (F13), the missing engine
  tests (F14) and `expire_on_commit=True` (F15) break as soon as the FastAPI app uses
  it; decisions Q4–Q6 (see Decisions log, 2026-10-23).
- 4.3: prompts, LLM client and router walked through (`claude-api` skill loaded, SDK
  sources read). 11 findings (F32–F42), no active bug; the client conforms to ADR 0012
  and ADR 0007 (amended). Notable: `PromptLoader.render()` fails on 3 of the 5
  production prompts (F32); the client tests mock the whole SDK (F37); a mid-stream
  overload surfaces as `APIStatusError(status_code=200)` without retry (F38, input
  for step 10); decisions Q7–Q8 (see Decisions log, 2026-10-23).

### Findings consolidated (part 1)

42 findings, no active bug; F13–F15 become bugs as soon as the FastAPI app uses
`db/engine.py`. Routing (details and severities in the walkthrough file):

| Target | Findings |
| --- | --- |
| 4.4 (docstrings) | F8, F11, F41 |
| 4.7 (fixes, TDD) | F1, F2, F3, F4, F5, F7, F9, F12, F13, F14, F15, F17, F18, F19, F21, F23, F25, F26, F27 (decorators), F32, F33, F34, F35, F36, F37, F40; F10 accepted as is |
| 5.1b | F22 (schema migration strategy, ADR) |
| 6.2 | note on F30 (same code, out of scope) |
| 7.2 / 8.3 | F3 (callers rewired) |
| 8.2 | direct `setattr` writes routed through `AgentSpec` (4.1 out of scope) |
| 8.3 | F20, F24, F27 (fixtures move), F28, F31 |
| 10.1 | F38 |
| Technical debt | F6, F16, F29, F30, F39, F42; `Message` sentinels; `Deliverable.file_path`; templating (Q7); `make dev` / `api.main` |

**Stopped at:** 4.3 complete — step 4 part 1 done. Next: 4.4 (docstrings + comments).

---

## Last session — 2026-10-29 (step 4, part 2 — 4.4)

Step 4.4 — docstrings and comments for every module read in 4.1 → 4.3 (branch
`refactor/walkthrough-foundations`). No behavior change. Details (files, decisions,
corrections, `llm/` review, findings) in `docs/walkthroughs/step-4-foundations.md`,
section "4.4 — Docstrings".

### Done (2026-10-29)

- 4.1 block (`9469392`): module docstrings per the convention and class docstrings
  with `Attributes:` sections for the 6 domain model modules (F8); the
  `Message.from_agent` comment corrected (`"generator"` sentinel, `"system"` unused);
  `test_models_agents.py` module docstring lists `BlockingQuestion` (F11).
- 4.2 block (`5019475`): module docstrings for `db/tables.py`, `db/convert.py` (shared
  contract of the 24 functions, errors on a malformed row), `db/engine.py`; one-line
  docstring per table class; docstrings for `_async_url`, `create_db_and_tables`,
  `get_session`.
- 4.3 block (`a8f7db0`): `LLMRouter` (API key resolution order) and `LLMConfigError`;
  `prompts/loader.py` module docstring + `PromptLoader`, `LoadedPrompt`,
  `_parse_frontmatter` (F41). `llm/anthropic_client.py`, `types.py`, `errors.py`
  reviewed against the `claude-api` skill and the `anthropic` 2.1.0 sources: accurate,
  unchanged.
- Every statement checked against the code (grep, probes); three first-draft
  statements corrected before review (async expiry raises `MissingGreenlet`,
  `get()` cache replaced by `load_all()`, WebSocket behavior described as implemented).
- No module crossed 300 lines; `db/convert.py` (428) was already above it (F19, 4.7).
- `make lint && make typecheck && make test` green after each block (282 tests).

### New findings (4.4) and routing

| # | Finding | Target |
| --- | --- | --- |
| F43 | `LLMConfigError` points to `.env`, but the router only reads the process environment; only the smoke scripts load the dotenv file (same for `DATABASE_URL`) | Technical debt — FastAPI app |
| F44 | `_parse_frontmatter` raises `ValueError` on a value like `²` (`isdigit()` true, `int()` fails) | 4.7, with F33 |
| F45 | Two ways to group messages: interview → `Conversation` row; team setup / reconfiguration → no `Conversation` row, `metadata["conv_id"]` | 8.1 (observe) + Technical debt — MessageDispatcher |
| F46 | `create_db_and_tables()` creates no table unless `adjents.db.tables` was imported first; `engine.py` does not import it | 4.7, with F14 |
| F47 | `load_all()` keys use the OS path separator (`str(Path)`): cache miss on Windows | 4.7, with F33 / F34 |

**Stopped at:** 4.4 complete. Next: 4.5 (spec review, `spec-reviewer` subagent).

---

## Last session — 2026-10-29 (step 4, part 2 — 4.5)

Step 4.5 — spec review of the foundations (branch `refactor/walkthrough-foundations`).
No code change. Report: `docs/reviews/2026-10-29-foundations-spec-compliance.md`;
method, findings and decisions in `docs/walkthroughs/step-4-foundations.md`, section
"4.5 — Spec review".

### Done (2026-10-29, 4.5)

- `spec-reviewer` subagent run once, read-only, against ARCHITECTURE §1 / §2 / §3 /
  §8 / §9, ADRs 0002, 0003, 0004, 0007 (amended), 0010, 0012 and the CLAUDE.md
  conventions (no Feature Brief / Implementation Plan for the foundations); full
  module content, not the branch diff; F1–F47 given as known.
- Verdict ⚠️ partially compliant: ADR 0004 fully conformant, ADR 0010 in substance;
  12 new findings (F48–F59), all 🟢, no runtime bug; 25 checklist items fail on
  known findings. About 175 docstring statements of 4.4 checked accurate.
- Every finding verified in the main session (code read, grep, probes; `claude-api`
  skill loaded for `llm/`): 11 confirmed, 1 partly refuted (F58 part 2).
- Milestone table: "Spec Review" ⚠️ (4.7) for the models and database rows.

### New findings (4.5) and routing

| # | Finding | Target |
| --- | --- | --- |
| F48 | `interview.py:197` serializes `message_ids` with `json.dumps` outside `db/` (ADR 0002) | 6.2 |
| F49 | ARCHITECTURE §3 and ADR 0010 say prompts are "rendered with the agent's fields" (fixed system prompts + context message in fact) | 4.7, with F35 (Q7 scope extended: ADR 0010 amendment) |
| F50 | `PromptLoader` reads files synchronously from async callers (`load_all()` never called) | Technical debt — FastAPI app |
| F51 | Truncation WARNING untested (ADR 0012 §4) | 4.7 |
| F52 | `llm/types.py`, `llm/errors.py`, `router/router.py` module docstrings without entry points | 4.7 |
| F53–F55 | Inaccurate 4.4 docstrings: skill creators (`agents/models.py:8`), status setters (`:31`), in-place row writers (`db/tables.py:18`) | 4.7 |
| F56 | "retry loops only cover invalid JSON" (`llm/errors.py:5`, ADR 0012 §4): org generation also retries on schema / structure errors | 4.7 (docstring), 4b.2 (ADR 0012 amendment) |
| F57 | ARCHITECTURE §3 `Message` sketch lists `"system"`; code uses `"generator"` | 4.7, with F21 / F7 |
| F58 | `_parse_frontmatter` docstring vs empty frontmatter (part 2 refuted) | 4.7, with F33 / F44 |
| F59 | `_async_url`: substring test on the whole URL, redundant clause | 4.7, with F14 |

**Stopped at:** 4.5 complete. Next: 4.6 (code review, `code-reviewer` subagent).

---

## Last session — 2026-10-29 (step 4, part 2 — 4.6)

Step 4.6 — code review of the foundations (branch `refactor/walkthrough-foundations`).
No code change. Report: `docs/reviews/2026-10-29-foundations-code-review.md`; method,
findings and decisions in `docs/walkthroughs/step-4-foundations.md`, section
"4.6 — Code review".

### Done (2026-10-29, 4.6)

- `code-reviewer` subagent run once, read-only, report in English: full content of the
  14 foundation modules and their tests (not the branch diff); F1–F59 and decisions
  Q1–Q8 / 4.4 / 4.5 given as known; findings on code that 4.7 rewrites reported
  separately, tied to the planned fix.
- Verdict ✅ approved with minor fixes: 13 new findings (3 🟠, 10 🟢), no 🔴, no
  active bug. Every finding verified in the main session (code read, grep, probes;
  `claude-api` skill loaded and `anthropic` 2.1.0 sources read for `llm/`): 13
  confirmed; the one disagreement (4.3 note on `MagicMock` and `async with`) partly
  confirmed and corrected in the walkthrough.
- Milestone table: "Code Review" ⚠️ (4.7) for the models and database rows.

### New findings (4.6) and routing

| # | Finding | Target |
| --- | --- | --- |
| F60 | API key with surrounding whitespace accepted; leaks in clear text through the exception chain (🟠) | 4.7, with F40 |
| F61 | `metadata: dict[str, Any]`: `datetime` / `UUID` / `set` crash `to_table`, tuples become lists, `NaN` stored as invalid JSON | 4.7, with F9 |
| F62 | `ValidationError` text holds user business data (input values) | 4.7; `InterviewError` message: 6.3 |
| F63 | `PromptLoader.get()` resolves `..` and absolute keys outside the prompts directory | 4.7, with F33 / F34 |
| F64 | The 3 LLM errors cannot be pickled / deep-copied | Technical debt |
| F65 | Effort tests parametrized as `str` + ignore; a test name promises a prefill check | 4.7, with F2 |
| F66 | `expire_on_commit=False` turns the DB roundtrip reads into identity-map reads (🟠) | 4.7, with F15 / F14 / F26 |
| F67 | `DATABASE_URL=` and `sqlite://` fail at import | 4.7, with F14 / F59 |
| F68 | DB directory creation must skip in-memory URLs | 4.7, with F13 |
| F69 | File engine: second writer fails after 5 s (`journal_mode=delete`, `busy_timeout=5000`) (🟠) | Technical debt, merged with Q4 / F16 |
| F70 | Parser: UTF-8 BOM, unterminated block closed by a `---` rule, lone `"` | 4.7, with F33 / F44 / F58 |
| F71 | Key passed to the SDK never asserted; SDK reads `ANTHROPIC_BASE_URL` / `ANTHROPIC_CUSTOM_HEADERS` | 4.7, with F37 |
| F72 | `work_hours`: ranges unchecked, overnight undefined, `BusinessContext` unconstrained | 4.7, with Q1 / F3 (Q1 scope extended) |

Out of scope: `interview.py` (`InterviewError` embeds `str(ValidationError)`;
non-object extraction JSON raises `TypeError` / `AttributeError`) → 6.3; smoke scripts
without a transport-error handler → 8.6.

**Stopped at:** 4.6 complete. Next: 4.7 (review findings together, fix with TDD —
F60 and F66 first).

---

## Last session — 2026-11-10 (interlude — public release)

Interlude between 4.6 and 4.7: license decision, repository made public, GitHub
settings hardened. Two short branches from main, merged through PRs #5 and #6; main
then merged into `refactor/walkthrough-foundations` (no conflict; lint, typecheck,
282 tests green).

### Done (2026-11-10)

- **Secret scan of the full history** (60 commits, all refs) before going public: no
  real key or password; only fake test keys in `tests/test_router.py`; the
  environment template holds placeholders only. Confirmed after going public by
  GitHub secret scanning (0 alert).
- **ADR 0013** — MIT kept for the public release, with three guardrails: no external
  code contributions without a CLA, the Adjents name / logo / `adjents.com` not
  licensed, review trigger for the license of future versions (FSL-1.1-ALv2 as the
  default candidate). VISION §6 amended ("open-source forever" contradicted the
  review trigger).
- **README aligned with the actual state** (PR #5): v0.1 scope split into "working
  today" / "in progress", smoke scripts instead of `make dev` (no FastAPI app yet),
  Anthropic key required today, Node.js 24, Ollama model aligned with the environment
  template (`qwen3.5:4b`), new "Engineering practices" section, roadmap aligned with
  VISION §4.3, contribution policy and trademark notice.
- **CI token read-only** (PR #6): `permissions: contents: read` at the workflow level
  in `ci.yml`; closed the two CodeQL `actions/missing-workflow-permissions` alerts.
- **Repository made public** and configured on GitHub (by the user, checked through
  the API):
  - General: merge commits only, head branches auto-deleted, Wiki / Discussions /
    Projects off, pull request creation restricted to collaborators, commit comments
    off, release immutability on; description and 15 topics set
  - Security: private vulnerability reporting, Dependabot alerts + grouped security
    updates (version updates off), CodeQL default setup (Python, JS/TS, Actions),
    secret scanning + push protection
  - Ruleset `protect-main` (default branch): pull request required (0 approvals,
    merge method `merge` only), required checks "Backend — Lint, Typecheck & Test" +
    "Frontend — Lint, Typecheck & Test", signed commits, no force push, no deletion;
    bypass: repository admin, pull requests only
  - Actions: default workflow token read-only, Actions cannot create or approve pull
    requests, approval required for all external contributors' fork workflows
- **Commit attribution**: merge commits of PRs #1–#4 carried the Gmail address
  because a server-side merge (`gh pr merge` or the web button) uses the GitHub
  primary email, not the local git config. The primary email is now
  `maxence@maxencebernardhub.com`; history not rewritten (checked on PRs #5 and #6).

### Findings (2026-11-10)

- A **classic branch protection rule** on `main` (created by mistake while exploring
  Settings → Branches) required 1 approval with "enforce admins": PR #6 stayed
  `BLOCKED` / `REVIEW_REQUIRED` although the ruleset asks for 0 approvals — the two
  systems stack and a solo maintainer cannot approve their own PR. Deleted; the
  ruleset is the only protection. The ruleset option "Require an additional approval
  for unattributed Copilot pull requests" (`require_extra_approval_for_unattributed_changes`)
  was not the cause and stays at its default.
- Every commit since 2026-10-16 is SSH-signed and "Verified" on GitHub; the 22
  commits of May–June 2026 are unsigned (the ruleset only checks new commits).

**Stopped at:** interlude complete. Next: 4.7 (review findings together, fix with
TDD — F60 and F66 first).

---

## Last session — 2026-11-12 (step 4, part 2 — 4.7)

Step 4.7 — fix the walkthrough, 4.5 and 4.6 findings with TDD (branch
`refactor/walkthrough-foundations`), one block at a time, one commit (or more) per
block, then a `docs(state)` commit so a `/clear` is possible between blocks. Item
list: Next steps → Step 4 → 4.7.

### Plan (validated 2026-11-12)

| # | Block | Items | Status |
| --- | --- | --- | --- |
| 1 | Router: API key | F60, F40, F52 (router) | ✅ `2928e43` |
| 2 | mypy on `tests/` | F2, F65 | ✅ `4eb0d2a`, `e0508ff` |
| 3 | `db/convert.py` → `db/convert/` package | F19, F26 (imports) | ✅ `ebaf327` |
| 4 | Engine factories | F14, F15, F46, F59, F67, F13, F68 | ✅ `dac9168` |
| 5 | `conftest` on the factory + F66 guard | F66, F27, F26 (corrupt JSON, unknown enum) | ✅ `ccff431` |
| 6 | Tables | F17, F18, F23, F25, F55 | ✅ `6ed7c78` |
| 7 | `AgentSpec` constraints | F3, F72, F53, F54 | ✅ `eadf81a` |
| 8 | Other model contracts | F4, F5, F61, F62, F1, F9, F12, F26 (naive date) | ✅ `0737b88` |
| 9 | `PromptLoader` | F32, F33, F44, F47, F34, F63, F70, F58 | ✅ `62adcb9` |
| 10 | LLM client | F37 + F71, then F36; F51, F52, F56 | ✅ `a65a60f`, `dee49e4`, `6ed84a3`, `c3d11f2` |
| 11 | Docs | F7, F21, F35, F49 (ADR 0010 amendment), F57; walkthrough "4.7 — Fixes" | ✅ `0c1500f`, `9a6244f`, `31eae2e`, `361c854` |

Order: F60 first (🟠, isolated); F2 next so mypy checks every test written
afterwards; the `convert` split and the engine factories before F66, whose tests
depend on them; F25 (block 6) removes the `test_db_tables` roundtrips, so F66 only
concerns the `convert` tests. Docstring findings (F52–F56, F58) go with their
module's block.

Decisions taken with the plan (to copy into the Decisions log at the end of 4.7):

- A — `httpx2` declared as a dev dependency (block 10): `MockTransport` is imported
  from it; already in the lock as a transitive dependency of `anthropic`.
- B — `convert` tests split flat, one file per module: `test_db_convert_<domain>.py`.
- C — `visual_character` stays `str`, checked by an `AfterValidator` against a
  `frozenset` reference constant (no type change for callers; JSON Schema exposure
  decided in 4b). `Literal` rejected: it would force a change in
  `org_generation.py:284` (step 7 module).
- D — `WorkHours`: start == end rejected (ambiguous), `24:00` rejected; type defined
  in `agents/models.py`, imported by `generator/models.py`.
- E — explicit engine factories: `make_engine(url)`, `make_session_factory(engine)`
  (`expire_on_commit=False`), `create_db_and_tables(engine)`, `get_session(factory)`
  (signatures change; no caller). The FastAPI app wires them.
- F — `hide_input_in_errors=True` on every domain model, not only the 5 listed.
- G — `BlockingQuestion`: `answered=True` ⇔ `answer` and `answered_at` not None;
  `answered=False` ⇔ both None.
- H — the environment template sets `DATABASE_URL=sqlite:///./data/adjents.db`
  (relative to the working directory), which would override the anchored default
  of F13 → handled in block 4. Also: `.gitignore` gets `data/*.db` (only
  `data/chroma/` and `data/outputs/` are ignored today). **Corrected in block 4**:
  `*.db` was already ignored (the check grepped "data" only); the template line was
  commented out instead (option (a), see block 4).
- I — F2 as block 2, before F66.

Checked while planning: `mypy --strict adjents/ tests/` → 53 errors in 5 files (40
`unused-ignore`, 13 `comparison-overlap`); no naive `datetime(` in `adjents/`,
`tests/`, `scripts/`; the direct table writers of steps 6–8 (`SkillTable`,
`MessageTable`) pass every field, so removing table defaults (F17) breaks none;
removing `default=None` on nullable columns probably changes nothing in SQL (to
check in block 6).

### Block 1 — router (`2928e43`)

- F60: the key is stripped whatever its source; blank once stripped, or holding a
  space, control or non-ASCII character → `LLMConfigError` naming no value, no
  `__cause__`. A whitespace-only direct key is rejected, not a fallback to the
  environment (`None` / `""` still fall back). Stricter than the 4.6
  recommendation (non-ASCII rejected too): probe against a local HTTP server — only
  a newline in the key makes the HTTP layer quote it in the exception chain; `é`,
  `\x7f`, `\xa0`, `\x01` are sent to the server as is (an auth failure, no leak).
- F40: tests patch `AnthropicClient` and assert the `api_key` each client receives
  (environment key, direct over environment, `""` falls back); tautological
  assertions removed. These 3 tests passed at once (characterization); the 10 F60
  tests were red first.
- F52 (router part): module docstring names its entry points and its builders (the
  smoke scripts; orchestrators get the client injected).
- `router.py` 67 → 92 lines; 292 tests; lint, typecheck green.

### Block 2 — mypy on `tests/` (`4eb0d2a`, `e0508ff`)

- Red: `mypy --strict adjents/ tests/` → 53 errors in 5 files, as counted in Q2.
- F2, `4eb0d2a` (`test:`): 27 `# type: ignore[call-overload]` on
  `session.exec(select(...))` in `test_team_setup_orchestrator.py` and 13
  `# type: ignore[assignment]` on `session = async_session` in
  `test_generator_org_generation.py` removed (unused: SQLModel now types the call);
  13 `StrEnum == "str"` comparisons → `.value == "str"` (`test_models_agents`,
  `test_models_projects`, `test_team_setup_models`). The `[arg-type]` ignores on
  `GeneratorOrgGeneration(...)` are used (mocked client) and stay. No logic change.
- F65 (same commit): effort tests parametrized with `get_args(Effort)` and typed
  `Effort` (ignore removed); `test_complete_sends_no_sampling_prefill_or_tool_parameters`
  renamed `…_no_sampling_or_tool_parameters`, docstring corrected (only a *forced*
  `tool_choice` returns a 400, per the `claude-api` skill).
- F2, `e0508ff` (`chore:`): Makefile and CI run `mypy --strict adjents/ tests/` (53
  source files, clean).
- Tooling note: an Edit `replace_all` with an empty replacement merged each line
  with the next (syntax errors caught by mypy); both files restored from HEAD and
  the comments removed with an end-anchored `sed` (diff checked: 27 and 13 lines
  changed one for one).
- Noted for later steps: 7.2 (`async_session: object` indirection in
  `test_generator_org_generation.py`), 8.6 (`scripts/` not checked by mypy).
- 292 tests; lint, typecheck green.

### Block 3 — `db/convert/` package (`ebaf327`)

- F19: `db/convert.py` (428 lines) → `db/convert/` package: `__init__` (shared
  conventions docstring, the 24 re-exports, `__all__` — needed under
  `mypy --strict`, 92 lines), `agents` (151), `generator` (146: `BusinessContext` +
  the 2 team setup models), `messaging` (67), `projects` (49), `deliverables`
  (39), `memory` (38). Callers unchanged (they import from `adjents.db.convert`).
  Pure refactor, checked: the 24 function ASTs are identical to the original;
  imports work in both orders (`team_setup` first or `convert` first).
- Tests (decision B): `test_db_convert.py` → `test_db_convert_{agents,messaging,
  memory,projects,deliverables,generator}.py`, each importing its submodule; the
  18 tests identical to the original (AST compared, local imports aside). F26
  (imports part): table imports at module level.
- References updated: the 6 model module docstrings point to their submodule,
  `db/tables.py` to the package, ARCHITECTURE §3 (persistence layer). Specs,
  reviews, walkthrough and earlier PROJECT_STATE entries left as is (past state);
  ADR 0002 already says "`convert.py` (or equivalent)".
- Deviation from the plan: no `_json.py` helper (pure move); F61's `allow_nan=False`
  only concerns the 2 dict `json.dumps` (`messaging`, `memory`) → decided in
  block 8.
- 292 tests; lint, typecheck green.

### Block 4 — engine factories (`dac9168`)

- Decision H settled with the user: option (a) — the environment template's
  `DATABASE_URL=sqlite:///./data/adjents.db` line is commented out (edited by the
  user, as was their local copy), so the anchored default applies; an explicit
  URL keeps SQLAlchemy's meaning (a relative path stays relative to the working
  directory). Rejected: (b) anchoring user-given relative paths on the repository
  root (non-standard meaning), (c) documenting the trap.
- `db/engine.py` 73 → 132 lines (decision E): `make_engine(url=None)` (url, then
  `DATABASE_URL` — empty counts as unset —, then the absolute
  `<repo>/data/adjents.db` computed from `Path(__file__).parents[3]`, valid since
  `uv sync` installs the package editable, checked), `make_session_factory(engine)`
  (`expire_on_commit=False`), `create_db_and_tables(engine)` (creates the parent
  directory except for no database name, `:memory:` and `file:` URIs; then
  `create_all`), `get_session(factory)`; `import adjents.db.tables` in the module.
  No engine at import. `_async_url` returns a `URL`, not a string (checked:
  `str(URL)` masks the password and percent-encodes `:memory:`).
- Items: F14, F15, F46, F59, F67, F13, F68.
- New `test_db_engine.py` (18 tests): `_async_url` (6 cases), default anchored on
  the repository root whatever the working directory, empty / set `DATABASE_URL`,
  `url` over the environment, no engine at import (fresh process with an empty
  `DATABASE_URL`), 12 tables created in a fresh process (F46), parent directories
  created, no directory for the 3 in-memory forms, attribute readable after commit
  (F15), `get_session`. Red: collection error (the decision E API did not exist);
  the old behaviors had been reproduced by probes in 4.5 / 4.6. One SQLAlchemy
  deprecation warning (pool choice for a `mode=memory` URI) filtered on that test
  case only.
- `.gitignore`: `*.db-journal`, `*.db-wal`, `*.db-shm` added (SQLite companion
  files hold database pages; `*.db` was already ignored).
- ARCHITECTURE §3 "DB engine setup": the sketch showed an engine created at import
  with the relative path; it now shows the 4 factories.
- `conftest.py` still builds its own engine: it moves to the factory in block 5
  (with F66).
- 310 tests; lint, typecheck green.

### Block 5 — `conftest` on the factories + F66 guard (`ccff431`)

- F14 (end): `async_session` built with `make_engine("sqlite+aiosqlite://")`,
  `create_db_and_tables`, `make_session_factory` — tests now run the production
  session configuration (`expire_on_commit=False`). F27: `@pytest.fixture` only
  (`asyncio_mode = "auto"`), `pytest_asyncio` import removed.
- F66 refined by probe: with `expire_on_commit=False`, `session.get()` after commit
  issues no `SELECT` and returns stale data **only while the test holds a
  reference to the row** (the identity map holds unmodified objects weakly) —
  the roundtrips do (`row = ..._to_table(...)`). `populate_existing=True` and
  `expunge_all()` both reload from SQLite; `populate_existing=True` chosen
  (explicit at the call site).
- The `conftest` switch alone left all 310 tests green, the 18 convert roundtrips
  included — they could no longer fail (the F66 risk). Two guard tests (F26 + F66,
  `test_db_convert_agents.py`) corrupt a committed row in raw SQL through
  `session.connection()` (`skills.inputs = 'not json'` → `JSONDecodeError`;
  `agent_states.status = 'flying'` → `ValueError`). Red: `DID NOT RAISE` on both (a
  first red was a false one — `NameError`: the formatter hook had removed imports
  added before their use). Green: `populate_existing=True` on the 20 reads (2
  guards + 18 roundtrips, 6 files).
- Known gap until block 6: the 15 `session.get()` reads of `test_db_tables.py` are
  now served from the session too; F25 (block 6) replaces those SQLAlchemy-only
  roundtrips with constraint tests.
- No other test depended on objects expiring at commit (interview, org generation,
  team setup, reconfiguration tests unchanged and green).
- 312 tests; lint, typecheck green.

### Block 6 — tables (`6ed7c78`)

- Probe first: SQLModel table defaults are Python-side only — the DDL is identical
  with or without them (no SQL `DEFAULT`), so no existing database is affected.
  With a default, an omitted field gets a silent value; without, an omitted
  `NOT NULL` column fails at commit (`IntegrityError`) and mypy reports any omitted
  field at construction, nullable ones included (`Missing named argument`).
- F17: every default removed except primary keys (25 `NOT NULL` columns with
  `"[]"` / `"{}"` / `False`, and every `default=None`); `Field(...)` kept only for
  `primary_key=True` (a bare annotation is equivalent to an empty `Field()`; column
  type and nullability come from the annotation). mypy stayed clean: the direct
  table writes of steps 6–8 already pass every field.
- F55 + docstring: the interview also updates loaded rows in place (checked:
  `interview.py:197`); new rule stated — no column default, nullable exactly where
  the domain field accepts `None`; `db/engine.py` (not `conftest.py`) imports the
  module.
- `test_db_tables.py` rewritten (384 → 265 lines): F23 exact set of 12 tables by
  introspection (no `# type: ignore`); F18 schema drift over the 12 pairs — names
  (`metadata` → `metadata_json`) **and nullability** (beyond F18's names-only
  recommendation: what guarantees the docstring rule); one complete valid row per
  table; F25 one test per `NOT NULL` non-key column (64) omitting it →
  `IntegrityError`. Red: exactly the 25 defaulted columns (`DID NOT RAISE`); the
  drift, table-set, complete-row and 39 other `NOT NULL` tests passed at once
  (characterization). The 15 SQLAlchemy-only roundtrips (tautological since block
  5) and the dead `test_unused_import_unused` removed.
- 384 tests; lint, typecheck green.

### Block 7 — `AgentSpec` constraints (`eadf81a`)

- Callers of steps 6–8 settled with the user before the tests (an invalid value,
  stored silently until now, raises from block 7 on). Accepted and routed, no step
  6–8 module touched: org generation — `_validate_structure` checks neither
  `level ≥ 0` nor `work_hours`, so such LLM output leaves `generate()` as a raw
  `ValidationError` after the paid call, without retry (→ 7.2); team setup /
  reconfiguration — `_apply_agent_updates` writes `work_hours` unchecked through
  `setattr`, then every `agent_spec_from_table` of that agent raises (→ 8.2);
  interview — an off-format `work_hours` raises `InterviewError` (→ 6.3).
- `WorkHours`, option 1 of 2 (chosen with the user): `StringConstraints(pattern=...)`
  holding the ranges, plus an `AfterValidator` rejecting equal bounds. Rejected: one
  parsing `AfterValidator` (readable messages, but nothing in the JSON Schema and
  more code to test). Probes: pydantic-core's `\d` matches any Unicode digit
  (Arabic-Indic digits accepted) → `[0-9]`; its `$` rejects a trailing newline.
  Checked in the `anthropic` 2.1.0 sources (`lib/_parse/_transform.py`): structured
  outputs do not enforce `pattern` / `minimum` / `maximum` — the SDK moves them into
  the field description, validation stays client-side (→ noted in 4b.1).
- F3, F72 (decisions C, D): `agents/models.py` gets `VISUAL_CHARACTERS`,
  `SCHEDULER_INTERVAL_MIN` / `_MAX` and `WorkHours`; `AgentSpec.level` `ge=0`,
  interval in [300, 3600], `visual_character` checked by an `AfterValidator` (type
  stays `str`), `work_hours: WorkHours | None`; `BusinessContext.work_hours` uses
  the same type. Callers keep their local copies until 7.2 / 8.3; a guard test
  checks that org generation's `VALID_VISUAL_CHARACTERS` equals the reference set
  (remove it in 7.2).
- F53, F54: module and `AgentStatus` docstrings (checked: `org_generation.py:436`,
  `team_setup.py:598`, `reconfiguration.py:189`). `AgentSpec` docstring: the
  constraints define valid data, reacting to invalid LLM output stays the writer's
  policy; assignment and direct table writes bypass them.
- Red: collection `ImportError`; a stubbed copy (no constraint) showed the 24
  rejection cases `DID NOT RAISE`, the acceptance cases green at once
  (characterization). Fixtures with now-invalid values fixed
  (`test_models_agents.py`, `test_db_convert_agents.py`). The block 6 drift test
  then failed wrongly: `Annotated[...] | None` is a `typing.Union`, not a
  `types.UnionType` → `_is_nullable` handles both.
- Seen, not done (outside 4.7): lax mode accepts `level="1"` and `level=True`.
- `agents/models.py` 163 → 231 lines; 430 tests; lint, typecheck green.

### Block 8 — other model contracts (`0737b88`)

- Caller impact checked before the tests (grep + probes): no naive datetime in
  `adjents/`, `tests/`, `scripts/` (every writer uses `datetime.now(UTC)` or
  `tzinfo=UTC`; the interview drops any `created_at` from the LLM JSON); no
  `ORDER BY`; only the interview builds a `Message` (`metadata={}`) and nothing
  reads `metadata` → no caller of steps 6–8 changes.
- Decided with the user: `model_config` per class (no shared base class, no new
  module); NaN / infinity rejected in the model and by `json.dumps` as a backstop;
  `AwareDatetime` without UTC normalization (→ Technical debt); the two team setup
  domain models (`ValidationSession`, `AgentValidationRecord`) included in F4 / F62.
- Probes: `AwareDatetime` accepts `Z` and `+02:00`, rejects a naive value or ISO
  string (`timezone_aware`) and keeps the offset as given; `JsonValue` rejects
  datetime, tuple and set but accepts NaN; `ConfigDict(allow_inf_nan=False)`
  rejects NaN / ±inf at any depth of a `JsonValue` (`finite_number`); by default
  `model_dump_json()` turns NaN into `null` silently.
- F4 + F62 (decision F): the 12 domain models get
  `ConfigDict(hide_input_in_errors=True)` and `AwareDatetime` fields (16).
  F61: `Message` / `Memory` — `metadata: dict[str, JsonValue]`,
  `allow_inf_nan=False`; `allow_nan=False` in the 2 `metadata` dumps of
  `db/convert` (a value assigned after validation is not checked). F5 (decision G):
  `BlockingQuestion` `@model_validator` (`answered` ⇔ `answer` and `answered_at`
  set). `db/convert` docstring: a naive date stored in a row now fails at
  `*_from_table()` (it came back naive before).
- Tests: F9 + F12 merged — per model, one parametrized test over every field
  (key removed → exactly `[((field,), "missing")]`), replacing the 9 imprecise
  `missing_required_field` tests; a JSON-mode roundtrip per model; F1: the
  `model_copy` tests go through `model_validate` (`level_no_cap` removed, covered
  by block 7); F12: locations asserted on the invalid type / status tests; F26:
  naive date in a row → `message_from_table` raises.
- Red: 46 — 32 `DID NOT RAISE ValidationError` (naive datetimes, 6 inconsistent
  answer states, 11 non-JSON `metadata` values, naive stored date), 12 input values
  found in `str(exc)`, 2 `DID NOT RAISE ValueError` (backstop). Green at once
  (characterization): the missing-field and JSON roundtrip contracts, the F1
  rewrites, the 2 consistent answer states.
- Contract tests are written out in each model test file (~40 similar lines per
  file, one test file per module); a shared test helper module was not created.
  The missing-field contract was not added for the team setup models (not in F9).
- `agents/models.py` 231 → 265 lines; `team_setup.py` 851 → 855 (split in 8.3);
  563 tests; lint, typecheck green.

### Block 9 — `PromptLoader` (`62adcb9`)

- Probe of the current parser first: CRLF, BOM, empty block and unterminated block
  → `({}, text)` (frontmatter sent to the LLM); `²` → uncaught `ValueError`; a
  non-`key: value` line skipped silently; a duplicate key overwrites; a lone `"` →
  `""`. Callers: `.content`, `frontmatter.get("kickoff_message")` (interview), the
  `LoadedPrompt(...)` constructor (one test); nothing calls `render()`.
- Decided with the user: `ValueError` (no dedicated class) naming the file and the
  line number, never the line; beyond the findings, duplicate keys, a lone or
  unbalanced quote and non-identifier keys are rejected; frontmatter typed
  `dict[str, str | int]` (one `Any` less); line endings normalized on the whole
  text.
- Line endings were already normalized: `Path.read_text()` opens in universal
  newlines mode (`\r\n`, `\r` → `\n`, checked); F33's probe called
  `_parse_frontmatter` directly. No normalization code added; documented in the
  `PromptLoader` docstring.
- F33 / F70 / F44 / F58: line-based parser — block opened by a first line exactly
  `---`, closed by the next such line (empty block recognised), unterminated →
  error; every non-blank line in the block must be `key: value` with an identifier
  key (catches a block closed by a `---` rule in the body); `[0-9]+` → `int`;
  `utf-8-sig` drops the BOM; docstrings rewritten (`get()` `Raises:` included).
  F63: `resolve()` + `is_relative_to` → `ValueError` for `..` and absolute keys
  (a symlink leaving the directory would be rejected too; none exists). F47:
  `as_posix()` keys. F32: `render()` and its 2 tests removed.
- F34: `test_prompts_loader.py` rewritten on `tmp_path` files (29 tests replace 9);
  the cache tests delete or modify the file after loading; no assertion on a real
  prompt's content, except one test that the 8 real prompts all parse.
- Red: 14 — 11 `DID NOT RAISE ValueError` (7 malformed frontmatters, the line
  quoted in the message, 3 keys outside the directory), 2 assertions (empty block,
  BOM), the `²` `ValueError`. Green at once (characterization): CRLF / CR (see
  above), `as_posix()` keys (cannot fail on macOS), cache, real prompts.
- `loader.py` 146 → 172 lines; 583 tests; lint, typecheck green.

### Block 10 — LLM client (`a65a60f`, `dee49e4`, `6ed84a3`, `c3d11f2`)

- Checked in the `anthropic` 2.1.0 sources and by probes through
  `AnthropicClient.complete()` (real SDK over `httpx2.MockTransport`): the key is
  sent as `Authorization: Bearer` (`_client.py:819-823`), never `x-api-key`; with an
  explicit key no credential variable is read, but `ANTHROPIC_BASE_URL` and
  `ANTHROPIC_CUSTOM_HEADERS` are — a custom `Authorization` header replaces the key
  (probe: `Bearer other` sent) and the base URL sends the request, key included, to
  another host; the SDK rejects an `http_client` that is not an `httpx2.AsyncClient`
  (`_base_client.py:1877`), so `httpx`'s `MockTransport` cannot be used;
  `MessageParam` is a union of three roles, `system` included (mid-conversation
  system messages).
- Decided with the user, after a pros / cons review of each point: decision A
  applied (`uv add --dev "httpx2>=2.16.0"`, locked version unchanged); transport
  injected by patching `AsyncAnthropic` in the client module with a factory calling
  the real SDK — no `http_client` parameter on `AnthropicClient` (public API change
  during a walkthrough; client lifecycle belongs to the FastAPI app, F39); only the
  `user` / `assistant` roles, `ValueError` otherwise, `system` included (no system
  role in the neutral contract; Anthropic-specific), naming the role and its index,
  never the content; the mocked `test_complete_without_system_omits_key` removed
  (the transport test asserts the exact body); SDK environment variables → Technical
  debt (FastAPI app).
- F37 + F71 (`a65a60f`, `test:`): `transport` fixture (`delenv` of both variables),
  4 tests — body and auth header with / without `system`, refusal read from the
  stream, mid-stream error event → generic `APIStatusError`, `status_code == 200`,
  one request. Green at once by design (they had to pass before F36); mutations
  caught (altered key, `"summarised"`).
- F36 (`dee49e4`, `refactor:`): typed `messages.stream(...)` call, `anthropic.omit`
  for `system`, `_to_message_params()` (one branch per role so mypy narrows each
  literal). Caller impact checked: 33 literal roles, all `user` / `assistant`; the
  13 `complete()` calls sit outside any `try`, so the `ValueError` is never retried;
  `complete()` signature unchanged (`Raises: ValueError` added). Red: 4
  `DID NOT RAISE ValueError` (`system`, `tool`, `User`, `""`); the multi-turn
  transport test green at once. mypy now rejects `"summarised"` / `"asistant"`
  (mutation).
- F51 (`6ed84a3`, `test:`): truncation WARNING over both stop reasons (model,
  `stop_reason`, output tokens, `max_tokens`, no content); green at once
  (characterization); swapping the two token fields is caught.
- F52 (`llm/` part) + F56 (`c3d11f2`, `docs:`): module docstrings name their entry
  points; retry loops cover invalid output (unparsable JSON; org generation also
  schema and structure) and call the client outside the `try`. Checked: the
  interview, team setup and reconfiguration loops catch `JSONDecodeError` only;
  `interview.py:150` wraps, does not retry.
- No change needed in ADR 0007, ADR 0012, ARCHITECTURE §2 / §8 (ADR 0007's
  `**kwargs` sketch belongs to the historical Option C). Routed: `ValueError` on an
  unknown role → ADR 0012 §1, in the 4b.2 amendment.
- Commits split non-interactively (intermediate versions of the test file), each
  one checked with lint, mypy and tests.
- `anthropic_client.py` 159 → 188 lines, `errors.py` 75 → 81, `types.py` 16 → 18,
  `test_llm_anthropic.py` 342 → 562; 593 tests; lint, typecheck green.

### Block 11 — docs and 4.7 closure (`0c1500f`, `9a6244f`, `31eae2e`, `361c854`)

- §3 sketches checked against the code after blocks 7–8 and reported first: 6
  inaccuracies (constraints, `WorkHours`, `AwareDatetime`, `JsonValue`,
  `BlockingQuestion` rule, `hide_input_in_errors`; "injected" sprite list).
- Decided with the user, after a pros / cons review: sketches show types and rules in
  comments, plus one paragraph of conventions shared by every model (option b;
  rejected: exact copies of the declarations, no change); ADR 0010 amendment text
  validated as drafted; `Message` docstring and the sentinels Technical debt entry
  drop `"system"`; §9's last templating traces removed ("render with test variables"
  bullet, "YAML frontmatter" heading); Milestone ✅ with a footnote.
- `0c1500f` (`docs(architecture)`): F21 (§1 without migrations; §3 dates), F7
  (`BusinessContext` section and serialization row, 6 list fields), F49 (§3), F57
  (also in the copy of the `Message` sketch found in §4, fixed for consistency), F35
  (§9 rewritten), sketches updated. `9a6244f` (`docs(adr)`): ADR 0010 amendment.
  `31eae2e` (`docs(models)`): `Message` docstring. `361c854` (`docs(walkthrough)`):
  section "4.7 — Fixes".
- Probes: a SQLAlchemy `DateTime` column on SQLite drops the offset, even with
  `timezone=True` (async engine from `make_engine`); `PromptLoader.get()` keeps
  `[1, 2]` as a string, rejects an indented or `- item` line, keeps single quotes.
  Checked: the sprite list in `org_generation.md` equals `VISUAL_CHARACTERS`; no
  domain model field has a default; only `"user"`, agent ids and `"generator"` are
  written to `from_agent` / `to_agent`.
- Draft statements corrected before review: org generation does not copy
  `work_hours` by code (the prompt makes it the default); frontmatter lists are not
  rejected; `reconfiguration.py` (310) and `org_generation.py` (442) are also above
  300 lines (step 7–8 modules, untouched by 4.7).
- Closure check: the 51 findings routed to 4.7 in the walkthrough tables are all
  handled (F10 accepted with no action); sub-parts checked in the code and tests,
  not in the reports. Decisions log: 28 rows (plan with I, A–H, blocks 1–11).
- 593 tests; lint, typecheck, markdownlint green.

**Stopped at:** step 4.7 done (11 blocks) — PR #8 merged on 2026-11-12 (merge commit
`c000e25`, signed by GitHub), branch deleted, CI green on main. Next: step 4b.

---

## Last session — 2026-11-30 (step 4b — structured outputs)

Branch `feat/structured-outputs`, created from `main` (`c000e25`, PR #8 merged on
2026-11-12). Workflow: the 4b.1–4b.4 split with a plan in blocks, as in 4.7 (no
`/feature` spec).

### Design (4b.1, validated 2026-11-30)

- Checked in the `anthropic` 2.1.0 sources and by probes (real SDK over
  `httpx2.MockTransport`, `ANTHROPIC_BASE_URL` / `ANTHROPIC_CUSTOM_HEADERS` removed):
  - `messages.stream(output_format=Model)` validates each text block on
    `content_block_stop`, before the `message_delta` carrying the stop reason
    (`lib/streaming/_messages.py`): a refusal or a `max_tokens` truncation with
    partial JSON in a closed block surfaces as a Pydantic `ValidationError`
    (`json_invalid`) — a `ValueError` subclass. With `output_config.format` sent
    directly, the SDK parses nothing and the stop reason stays readable in every case.
  - `messages.parse()` does not stream (non-streaming timeout check): excluded by ADR
    0007.
  - `anthropic.transform_schema` (public export) moves `pattern`, `minimum` /
    `maximum`, `minLength` / `maxLength`, `maxItems`, `minItems` above 1, `const` and
    `default` into the field description; keeps `enum`, `anyOf`, `$defs` / `$ref`,
    `required`, `title`, `format: date-time`; drops a `description` next to a `$ref`;
    raises `ValueError` on an empty schema (`JsonValue`, `Any`); turns a
    `dict[str, str]` field into an object without properties (only `{}` fits). The
    model docstring and field descriptions reach the LLM through the schema.
  - `visual_character` with `Field(json_schema_extra={"enum": ...})`: the enum
    survives the transform, the `AfterValidator` still applies.
  - Adaptive thinking + structured outputs + streaming: documented as compatible
    (`claude-api` skill), not checked against the live API (probe at the end of 2b).
  - OpenAI (Context7, docs only): `responses.parse` / `stream(text_format=Model)` →
    `output_parsed`; strict mode accepts `pattern`, `format`, `minimum` / `maximum`,
    `enum`, and requires `additionalProperties: false` and every field in `required`.
    Gemini (Context7, docs only): `response_schema=Model` → `response.parsed`;
    documents `enum`, `minimum` / `maximum`, `minItems` / `maxItems`,
    `additionalProperties`; `pattern` not found in what was read.
- Decided with the user (pros / cons per question, every recommendation accepted):
  `complete_structured(messages, *, output_type, effort, system=None,
  max_tokens=16000) -> T` (PEP 695 generic bound to `BaseModel`); one call, no retry;
  `output_config.format` from `transform_schema`, stop reason checked before the
  Pydantic validation; `LLMOutputValidationError(Exception)`, outside the
  `LLMResponseError` family; `visual_character` exposed through a `VisualCharacter`
  alias carrying the enum (decision C); ADR 0012 amendment text validated as drafted;
  "LLM clients" Milestone row unchanged; no dependency added; real API probe at the
  end of block 2b; inline code review, report in `docs/reviews/`.
- Plan: 1 error class · 2a `refactor(llm)` (streamed request shared by both methods)
  · 2b `complete_structured()` + 9 transport tests · 3 `VisualCharacter` · 4 ADR 0012
  amendment + ARCHITECTURE §2 · 5 code review, fixes. One `docs(state)` per block.
- Routed (step notes added below): extraction output model distinct from
  `BusinessContext`, schema text reaching the LLM, required fields without defaults
  (6.3, 7.3, 8.5b); `$ref` descriptions dropped (7.3); `dict` fields (8.5b); JSON
  Schema keywords per provider (10.2).

### Block 1 — `LLMOutputValidationError` (`fdea89a`)

- Built from the Pydantic `ValidationError` instead of a list of error details:
  `pydantic` does not re-export `ErrorDetails` and `pydantic_core` is not declared.
  The class calls `errors(include_input=False, include_url=False,
  include_context=False)` itself, so no caller can leak an input value. Attributes
  `model`, `output_type` (name), `output`, `errors`; the message gives the type, the
  error count and `loc: type` per error (`(root)` for unparsable JSON), never a value.
- Red: collection `ImportError`; a stubbed copy showed 4 failures and 2 new tests
  green at once (characterization: base class, no value in message or repr).
  Mutations caught: `ValueError` base, `LLMResponseError` base, output appended to the
  message. Checked: the class cannot be pickled either (Technical debt entry updated).
- `errors.py` 81 → 140 lines, `test_llm_errors.py` 42 → 138; 599 tests; lint,
  typecheck green.

### Block 2a — shared streamed request (`9adfa03`)

- `AnthropicClient._request(messages, *, output_config, system, max_tokens)`: the
  streamed call followed by `_extract_text`; `complete()` passes
  `output_config={"effort": effort}`, `complete_structured()` will add `format`.
  `output_config` typed `OutputConfigParam`; the unknown-role `ValueError` still comes
  before any request.
- No new test: the 36 client tests, green before and after, are the
  characterization. Mutations caught: no effort in `complete()` (3 effort tests + 2
  exact-body transport tests), `system` dropped in `_request()` (2 tests), `max_tokens`
  ignored in `_request()` (1 test).
- `anthropic_client.py` 188 → 214 lines; 599 tests; lint, typecheck green.

### Block 2b — `complete_structured()` (`bbe5e46`)

- `complete_structured[T: BaseModel](messages, *, output_type, effort, system=None,
  max_tokens=16000) -> T`: `anthropic.transform_schema(output_type)` in
  `output_config.format` next to the effort, through `_request()`; Pydantic
  `model_validate_json` after the stop reason check; `LLMOutputValidationError`
  raised `from None` (the chained `ValidationError` text can quote the output and a
  logged traceback would print it); `model` attribute from the client's model.
- Red: the 9 transport tests (12 cases) failed on the missing method, none green at
  once. Expected schema written out literally (what is actually sent). Mutations
  caught: SDK `output_format` helper (refusal, truncation, invalid and non-JSON
  output, no-retry: 5 tests), `from exc` (1), raw Pydantic schema without
  `transform_schema` (3).
- Real API probes through `LLMRouter` → `complete_structured()` (Sonnet 5.5; key
  loaded by `load_dotenv` in the probe process, `ANTHROPIC_BASE_URL` /
  `ANTHROPIC_CUSTOM_HEADERS` removed; about $0.005 in all, approved by the user):
  - the SDK-transformed schema is accepted next to adaptive thinking and effort on a
    streamed call; every structured reply came as a single `text` block and validated;
  - effort `low` and `high` on easy questions: no thinking block (adaptive thinking
    chose not to think);
  - control, same prompt at effort `high` (count of integers in [1, 1000] divisible by
    3 or 5, not by 7): `complete()` → `['text']`, reasoning written in the visible
    text, 50 input / 215 output tokens; `complete_structured()` →
    `['thinking', 'text']`, 258 input / 124 output tokens; both correct (401). A
    structured output coexists with a thinking block; the schema added about 208 input
    tokens for a one-field model (measured on one call → step 10 traces).
- `anthropic_client.py` 214 → 288 lines (single responsibility; close to the 300-line
  trigger, to look at in the block 5 review), `test_llm_anthropic.py` 562 → 759; 611
  tests; lint, typecheck green. Module docstring "Related ADRs" line updated in block 4
  with the amendment.

### Block 3 — `VisualCharacter` (`a0bf0b3`)

- `agents/models.py`: `VisualCharacter = Annotated[str,
  AfterValidator(_check_visual_character), Field(json_schema_extra={"enum":
  sorted(VISUAL_CHARACTERS)})]`, used by `AgentSpec.visual_character` (type stays
  `str`, decision C); module docstring lists it among the rules and entry points.
- Red: collection `ImportError`; a stubbed copy (`VisualCharacter = str`) showed the 3
  new tests failing (alias validates on its own, exact `AgentSpec` schema, enum kept
  by `anthropic.transform_schema`) and the 13 existing `visual_character` cases green
  (characterization of the annotation change). Mutations caught: alias without its
  validator (5 tests), without the enum (2).
- Seen for block 4: ARCHITECTURE §3 still sketches `visual_character: str` and does
  not mention the enum → updated with §2 in the `docs(architecture)` commit.
- `agents/models.py` 265 → 276 lines, `test_models_agents.py` 521 → 553; 614 tests;
  lint, typecheck green.

### Block 4 — docs (`38250ae`, `b715312`, `5bd56dc`)

- `38250ae` (`docs(adr)`): ADR 0012 amendment (2026-11-30), placed as in ADR 0007.
  Text validated in 4b.1, each sentence re-read against the committed code; three
  additions approved by the user, all checked: the output type's docstring and field
  descriptions reach the model; the error is raised without chaining the Pydantic
  error and names the error types; the schema is accepted next to adaptive thinking
  and a reply can carry a thinking block (block 2b probes). Probe: an `Any` field
  raises `ValueError` in `transform_schema` like `JsonValue`.
- `b715312` (`docs(architecture)`): §2 — both methods always stream; the LLM call
  contract covers `complete_structured()`, `LLMOutputValidationError` and the two
  roles. §3 — `AgentSpec` sketch shows `VisualCharacter`; the enum in the JSON Schema
  is explained.
- `5bd56dc` (`docs(llm)`): "Related ADRs" of `anthropic_client.py`, `errors.py`,
  `types.py` name the amendment; `types.py` names `complete_structured()` as a user of
  `Effort`.
- Each commit checked alone (other files stashed): lint, typecheck, 614 tests,
  markdownlint green.

### Block 5 — code review and fixes (`3d59ef9`, `7f5980f`, `c6fcc48`)

- Inline review of `c000e25..HEAD` (code and docs, each source file read in full),
  report `docs/reviews/2026-11-30-structured-outputs-code-review.md`: 6 findings, all
  🟢, each confirmed in the code or by a probe. Checked without finding: a mistaken
  `exc.errors()` call is rejected by mypy (probe); `transform_schema` does not mutate
  the Pydantic schema; error locations cannot carry dictionary keys.
- Decided with the user (pros / cons per finding, every recommendation accepted):
  F73 (invalid output not logged) and F74 (suppressed `ValidationError` still reachable
  through `__context__`, probe: its text held the input) fixed, F76 (no transport test
  with a thinking block before the structured text) fixed; F75 (`model` from the
  client, not the response) → 10.1; F77 (`anthropic_client.py` size) → 10.2; F78 (SDK's
  generic `ValueError` for an unsendable type) accepted.
- `3d59ef9` (`fix(llm)`): the error is built in the `except` block, logged at WARNING
  (`Invalid LLM output (model=...): <error message>`, never a value), raised after the
  block. Red: the `__context__` assertion (its failure message itself showed
  `input_value=-1`) and the WARNING test; the thinking-block test green at once
  (characterization). Mutations caught: thinking text joined with the reply (2 tests),
  output in the log line (1), raise back inside the `except` (2).
- `7f5980f` (`docs(adr)`): the ADR 0012 amendment states the WARNING (ADR §4 lists
  what is logged). `c6fcc48` (`docs(reviews)`): the report with its routing table.
- `anthropic_client.py` 288 → 290 lines, `test_llm_anthropic.py` 759 → 823; 616
  tests; lint, typecheck, markdownlint green.

**Stopped at:** step 4b complete (blocks 1–5) — PR #9 merged on 2026-11-30 (merge commit
`292db86`, signed by GitHub), branch deleted, CI green on main. Next: step 5 (Task entity).

---

## Last session — 2026-12-01 (step 5 — design)

Branch `feat/task-entity`, created from `main` (`297b76f`; PR #9 merged on 2026-11-30,
merge commit `292db86`). Base green: lint, typecheck, 616 tests. Workflow: `/feature`
adapted, decided with the user — inline TDD block by block with the user's approval
at each commit; spec and code reviews by the `spec-reviewer` / `code-reviewer`
subagents, their full prompts shown first, reports in `docs/reviews/`; Feature Brief
and plan in two files; ADRs in `docs/decisions/`; no `make install` (locks unchanged).

### Checked (2026-12-01)

- Code: `AgentState.current_task_summary` is only ever written as `None`
  (`org_generation.py:437`, `conftest.py`, `smoke_team_setup.py`) and read by nothing
  but `db/convert` and tests, absent from the frontend; `BlockingQuestion` and
  `Deliverable` reference an agent by `agent_id: str` (no task link, no foreign key);
  `RouterRequest.complexity` exists only in the ARCHITECTURE §8 sketch; no database
  file on disk, smoke scripts on `:memory:`; Alembic not in `uv.lock`.
- Probes (SQLAlchemy 2.1.6, SQLModel 0.0.48, SQLite 3.50.4, `anthropic` 2.1.0):
  - `create_all` leaves a table that gained a column unchanged and the first read
    fails with `no such column`; a new table is created in an existing database,
    the others untouched;
  - `ADD COLUMN ... NOT NULL` fails without a `DEFAULT`; with one, existing rows get
    it, but an ORM insert omitting the field still fails (SQLAlchemy sends `NULL`);
    `DROP COLUMN` works;
  - `PRAGMA user_version` is written and read back through the async engine
    (`create_all` leaves it at 0);
  - a `StrEnum` field becomes a `$ref` whose description `transform_schema` drops; a
    `Literal` stays an inline `enum` with its description; `ge` / `le` move into the
    description;
  - priority levels sort as `high, low, normal, urgent` as text; float midpoint ranks
    allow about 52 insertions at one spot (integer ranks chosen instead).
- Alembic batch mode (official docs via Context7, not installed): move and copy for
  SQLite, `render_as_batch=True` for autogenerate.

### Decided with the user (pros / cons per question)

- Step 4.7 "Stopped at" corrected in the same commit as step 4b's (`443f3a2`).
- Lifecycle: a question blocks the task, not the agent; statuses `QUEUED`,
  `IN_PROGRESS`, `SUSPENDED`, `BLOCKED`, `DONE`, `FAILED`, `CANCELLED`; a transition
  table and function; status / date / `outcome` checks in the model (refined while
  drafting the ADR: a `CANCELLED` task may have no `started_at`).
- Order: priority level (`low` / `normal` / `high` / `urgent`), then an integer rank
  within the level (the user's proposal, over float ranks); `not_before`; `deadline`
  (the user's proposal); effective order computed at pick time (close deadline
  first), never written back; switching between loop iterations (`SUSPENDED`), on a
  higher level or a close deadline only (the user's question).
- An agent works through its eligible tasks without sleeping in between (the user's
  point: ARCHITECTURE §5 sleeps after every iteration → fixed in 5.5).
- Dependencies: `TaskDependency` association table in step 5 (the user: part of the
  feature), plus a cycle check function.
- Links point from child to parent (`BlockingQuestion.task_id`, `Deliverable.task_id`,
  both nullable; `parent_task_id`; `project_id`); `AgentState.current_task_summary`
  removed — the current task is the agent's `IN_PROGRESS` task.
- One writer per queue: the receiving agent creates its tasks; a change requested by
  the user or a manager is applied after at most one justified objection, the user
  having the last word (the user's proposal); a peer's request is weighed.
- `outcome` (the user: why not now), set exactly for terminal statuses.
- `requested_by: str` with the `"user"` sentinel; `StrEnum` for statuses, `Literal`
  aliases for values an LLM produces.
- Routing inputs: `TaskComplexity`, `ReasoningTier` = `Literal["low", "medium",
  "high"]`; the tier is a floor; complexity set by the receiving agent; interim tier
  `"medium"` in org generation until 7.3.
- Migration: drop and recreate behind a `user_version` guard (`SchemaVersionError`,
  non-SQLite URL refused) and a DDL fingerprint test; a migration tool before the
  first database worth keeping.
- New package `adjents/tasks/`; ARCHITECTURE §1 and README trees fixed in 5.5.

### Artefacts (2026-12-01)

- `2054c7e` ADR 0014, `8c8ad69` ADR 0011, `628f983` ADR 0015, `011fd28` ADR 0004
  amendment, `5e8fb4a` Feature Brief, `004186d` plan (blocks 1–6); each checked with
  markdownlint.
- Routed (step notes and Technical debt below): agent loop behavior, 7.3, 8.2 / 8.5b,
  10.1, MessageDispatcher, FastAPI app; "Dependabot Updates" failures.

### Block 1 — `tasks/models.py` (`4fc8dc5`)

- Probe first (pydantic 2.14.1, `anthropic` 2.1.0): an `Annotated[Literal[...],
  Field(description=...)]` alias gives an inline `enum` with its description, kept by
  `transform_schema`, without `$defs` when two fields share it; a
  `Field(description=...)` on the field replaces the alias description (no merge) →
  the `Task` fields use the aliases bare. `Effort` has only an attribute docstring,
  which never reaches the schema.
- Decided with the user:
  - 12 allowed transitions out of 49 (the plan's "15" was a miscount, corrected in this
    commit). The 37 refused pairs were checked one by one; the 5 that close or block a
    task without `IN_PROGRESS` (S→B, S→D, S→F, B→D, B→F) stay refused: `DONE` and
    `FAILED` are reached only from `IN_PROGRESS`, where the agent writes the outcome;
    `CANCELLED`, a requester's decision, from any non-terminal status;
  - `TaskStatus` values in lowercase snake case, like `AgentStatus`;
  - constant `model_validator` messages, one per rule, located at the model
    (`loc == ()`): the text of an error raised in a validator reaches `str(exc)` as
    is, `hide_input_in_errors` does not hide it (probe);
  - the alias descriptions sent to the LLM (priority: the stored order; complexity:
    low / medium / high defined).
- `tasks/models.py`: `TaskStatus`, `TaskPriority`, `TaskComplexity`,
  `TASK_TRANSITIONS` (typed `Mapping`), `can_transition()`, `Task` (one validator,
  the first rule broken is reported), `TaskDependency`, `creates_cycle()` (iterative
  depth-first search from the new prerequisite). `tasks/__init__.py` empty, like the
  other packages.
- Red: collection `ModuleNotFoundError`; a stubbed copy (same names, no rule): 67
  failed (46 `DID NOT RAISE`, 18 assertions, 4 `KeyError: 'description'`), 101 green
  at once (characterization).
- 21 one-line mutations (19 in the module, 2 in the test tables), each caught.
  `task_valid`, `task_dependency_valid` and the first `rank` / `not_before` mutations
  are caught by a collection error (the factories run at import, `_FIELDS`), hence 2
  more mutations keeping `make_task()` valid (`le=5000`, a shifted deadline). The 2
  count tests (12 / 37; 8 / 6 and 7 / 21 lifecycle cases) check the test tables:
  mutated there.
- Tooling trap: one mutation went unnoticed because Python reused a stale `.pyc` (same
  source size, same mtime second as the previous mutation) → a fresh
  `PYTHONPYCACHEPREFIX` per mutation run; all rerun, then the full suite.
- Routed: redoing a finished task means a new task (terminal statuses allow no
  transition; ADR 0011 does not say it) → agent loop entry in Technical debt.
- `tasks/models.py` 0 → 292 lines (300 trigger), `test_models_tasks.py` 0 → 539
  (538 before ruff reordered the imports; corrected after the spec review); 784
  tests; lint, typecheck green.

### Block 2a — reasoning tier, `AgentState` (`2ab8cf3`)

- Callers read in full before the tests: nothing serializes `AgentSpec` field by field
  (team setup's summary lists its fields; the frontend references none); `make
  typecheck` covers `adjents/` and `tests/`, not `scripts/`.
- Probes: mypy `--strict` rejects a `str` column passed to a `Literal` field
  (`arg-type`), and a literal outside the alias; a SQLModel column typed `Literal`
  fails at class creation (`TypeError: issubclass() arg 1 must be a class`); with
  `cast`, the domain model still rejects an unknown value (`literal_error` on the
  field, input hidden).
- Decided with the user: option A of 3, `cast(ReasoningTier, row.reasoning_tier)` in
  `agent_spec_from_table()`, a comment saying why, the convention added to the
  `db/convert` package docstring (reused for `Task` in block 3). Rejected: a
  `TypeAdapter` (validates twice; its error quotes the value, without the field name),
  `model_validate` of a dict (mypy no longer checks any field of the function).
  `ReasoningTier` description approved (same wording as `TaskComplexity`).
- `agents/models.py`: `ReasoningTier`; `AgentSpec.reasoning_tier` after
  `escalation_rules`; `AgentState.current_task_summary` removed (docstring: the
  current task is the `IN_PROGRESS` one). Tables and conversions follow;
  `org_generation.py` sets `"medium"` with a comment pointing to 7.3 (3 lines added,
  1 removed). Fixtures and smoke script: explicit, varied tiers (COO `high`, leads
  `medium`, N-2 `low`).
- Red: `test_models_agents.py` collection `ImportError`; a stubbed copy (real models,
  `ReasoningTier = str`, the old `AgentState` field optional): 12 failed. Other files:
  65 fixture errors and 3 `AgentState` roundtrips (field still required), the guard on
  `no such column`, the org generation test on `AttributeError`.
- 8 mutations caught: the new required-field case, the new `NOT NULL` case (a column
  default; a nullable column removes the case instead), both drift tests, the
  `AgentSpec` roundtrip (green before: Pydantic and the table ignored the unknown
  argument), the guard (a conversion repairing an unknown tier), the interim tier.
- `smoke_team_setup.py` mock mode green, and mypy `--strict` on it from `backend/`
  (`MYPYPATH=scripts`).
- Seen: `agents/models.py` passes 300 lines in block 2b (decision then);
  `AgentStatus.WAITING_FOR_HUMAN` ("Blocked on a `BlockingQuestion`") contradicts ADR
  0011 (a question blocks the task) → agent loop entry in Technical debt.
- `agents/models.py` 276 → 297 lines, `convert/agents.py` 151 → 156,
  `org_generation.py` 442 → 444; `test_models_agents.py` 553 → 589,
  `test_db_convert_agents.py` 266 → 303; 796 tests; lint, typecheck green.

### Block 2b — task links (`adc60be`)

- Callers: no production code builds a `BlockingQuestion` or a `Deliverable`, only
  `db/convert` and the tests.
- Decided with the user (option A of 3): `agents/models.py` reaches the 300-line
  review trigger and stays one module. Review answer: one responsibility (the agent
  domain models and their value types), far from the 500 hard limit. Rejected:
  extracting `BlockingQuestion` or the value types (moves code and imports with no
  functional need). Where `BlockingQuestion` lives → agent loop entry in Technical
  debt (its first producer).
- `BlockingQuestion.task_id` after `agent_id`, `Deliverable.task_id` after
  `project_id`, both `str | None` and required; nullable columns in the same order;
  conversions both ways; docstrings (ADR 0004 amended, ADR 0011). The "Related ADRs"
  sentence of `agents/models.py` rewrapped (a line break split "0006" from its
  label).
- Red: 6 failed, all `AttributeError` (no collection error: Pydantic ignores the
  unknown argument): the 2 "valid" tests, the 2 "outside a task" tests, the 2
  roundtrips with `task_id=None` (now also `restored == ...`).
- 8 mutations caught: the 2 new required-field cases, the 2 roundtrips with a task
  (green before: argument ignored), the 2 roundtrips without (red for another reason),
  both drift tests (column made `NOT NULL`). Nullable columns: no new `NOT NULL` case.
- `agents/models.py` 297 → 300 lines, `deliverables/models.py` 41 → 44, `tables.py`
  211 → 213, `convert/agents.py` 156 → 158, `convert/deliverables.py` 39 → 41; 800
  tests; lint, typecheck green.

### Block 3 — tables and conversions (`cac0a37`)

- Probe first: two `Field(primary_key=True)` columns give `PRIMARY KEY (task_id,
  depends_on_task_id)` with both columns `NOT NULL` (SQLite otherwise accepts `NULL`
  in a non-integer key); `session.get()` takes the pair as a tuple; a duplicate pair
  fails (`UNIQUE`), an omitted key column or a raw `NULL` too (`NOT NULL`).
- `TaskTable` (17 columns in the model's order, nullable exactly where the domain
  accepts `None`, no default) and `TaskDependencyTable` (keyed by the pair);
  `db/convert/tasks.py`: `str()` / `TaskStatus(...)` for the status, `cast` for
  priority and complexity (block 2a convention), two private helpers for the 4
  nullable dates (approved by the user; the other submodules keep their inline
  conditionals); re-exported by the package. Docstrings: 12 → 14 tables, 24 → 28
  functions, ADR 0011; `tasks/models.py` no longer says that no table exists.
- Tests: `test_db_convert_tasks.py` (roundtrips with every nullable set and unset,
  enums stored as their value, guards on a corrupted status, priority, complexity and
  self-dependency); `test_db_tables.py` (2 valid rows, 2 drift pairs, 14 tables, a
  test of the composite key, since the generic `NOT NULL` tests skip key columns);
  `test_db_engine.py` "12" → "14".
- Red: 2 collection errors and the table count; stubbed copies (tables without the
  conventions, conversions raising `NotImplementedError`, `conftest.py` copied): 11
  failed (composite key, both drift tests, the 8 conversion tests).
- 12 mutations caught: the table count, both complete rows, the 9 new `NOT NULL`
  cases (a column default), both roundtrips, the enum value, the 4 guards (a
  conversion that repairs, or skips validation with `model_construct`), the
  dependency roundtrip.
- `tables.py` 213 → 247 lines, `convert/__init__.py` 98 → 108, `convert/tasks.py`
  0 → 98; `test_db_tables.py` 269 → 318, `test_db_convert_tasks.py` 0 → 179; 822
  tests; lint, typecheck green.

### Block 4 — schema version guard (`50f6b9a`)

- Probes: `make_engine()` with a non-SQLite URL failed with `ModuleNotFoundError`
  (`asyncpg`, `aiomysql` not installed), and a stand-in DBAPI module (`module=`)
  cannot build an engine (`paramstyle`); `create_all`, then `PRAGMA user_version`,
  then an exception inside `engine.begin()`: 14 tables and version 1 remain — the
  driver applies DDL and `PRAGMA` at once; an in-memory database starts at version 0
  without table; the DDL fingerprint is identical in two processes.
- Decided with the user:
  - same version (option B of 2, the plan over the Brief): `create_all` creates only
    the missing tables, so a complete database is unchanged; the Brief is made
    precise in this commit;
  - non-SQLite URL (option C of 3): refused by `make_engine()` (a clear error where
    the user meets it first) and by `create_db_and_tables()` (its precondition, as in
    the Brief), through one helper naming only the backend, never the URL;
  - read, decide, then write (no atomicity): a refusal writes nothing; a failure
    between the creation and the version write leaves tables at version 0, refused at
    the next start. Transactional DDL routed to the `connect` listener entry.
- `SCHEMA_VERSION = 1` in `tables.py`; `SchemaVersionError(found, expected,
  database)`; the side-effect import of `db/tables.py` became `from adjents.db.tables
  import SCHEMA_VERSION` (the subprocess test still finds the 14 tables). The plan's
  block 4 text corrected (no "one transaction").
- Tests: new, current, missing-table, version-without-tables, in-memory databases;
  version 0 and newer refused, nothing changed (a dropped table stays dropped); the
  error's attributes and message; non-SQLite refused by both functions, without the
  password, the guard on a stand-in that only has `url`; DDL fingerprint pinned with
  `SCHEMA_VERSION`.
- Red: 2 collection errors; stubbed copies (the two names, no guard): 9 failed for
  the right reason, 2 more from the copy's location (default-path tests).
- The "current database unchanged" test strengthened before the mutations: it now
  checks that a row survives (a `drop_all` + `create_all` kept versions and tables).
  6 mutations caught: that drop, a `create_all` before the decision, the file path
  dropped from the message, the full URL in the refusal, `SCHEMA_VERSION = 2`, an
  added column.
- Routed: `SchemaVersionError` added to the pickling entry (F64) in Technical debt.
- `engine.py` 132 → 210 lines, `tables.py` 247 → 256; `test_db_engine.py` 213 → 365,
  `test_db_tables.py` 318 → 349; 833 tests; lint, typecheck green.

### Block 5 — documentation (`21f8133`, `2978bca`)

- Sections read in full (§1, §3, §5, §6, §8, the README tree); every proposed sentence
  checked against the code; the full text validated by the user before writing.
- ARCHITECTURE: §1 tree (`tasks/`; `projects/` now "Projects (v0.2)"); §3 the
  `Literal` / `StrEnum` convention, an agent's `Task` rows, `AgentSpec.reasoning_tier`,
  `AgentState` without a task field, `task_id` on `Deliverable` and
  `BlockingQuestion`, a `Task` and `TaskDependency` section, enum-like serialization,
  the schema version guard; §5 the lifecycle diagram without `WAITING_FOR_HUMAN` (a
  question blocks the task), loop steps 4–6 (iterate while a task is eligible, sleep
  until the next wake-up or `not_before`), a "Task queue" section replacing the open
  question; §8 the routing inputs (status box, `RouterRequest`, a note under the
  rules table).
- Outside the plan, approved by the user: §6, the `task` field of `agent_state` is the
  title of the `IN_PROGRESS` task.
- README: `tasks/` added to the tree, `projects/` comment fixed.
- Each commit checked alone with markdownlint.

### Block 6a — spec review (`dd53705`, `09cfe19`, `3447edf`)

- `spec-reviewer` subagent run once, read-only, with a prompt validated by the user
  (branch, Brief, plan, ADRs, 4.7 conventions, the 12 implementation decisions and
  their reasons, the routed items, proof required for each finding). Report:
  `docs/reviews/2026-12-01-task-entity-spec-review.md`.
- Verdict ⚠️ partially compliant in the strict sense: every decision implemented and
  tested, no violation; about 236 statements checked accurate. 6 findings (N1 🟠,
  N2–N6 🟢) and 1 deviation (D1), each verified by the main session (code read,
  probe, command): all confirmed, all fixed in block 6, none routed.
- N1: the model-check tests now pass sentinels in `id`, `title`, `description` and
  check that no sentinel and no date reaches `str(exc)`; green at once, 6 mutations
  (one value interpolated per message) caught. N2: `creates_cycle` assumes acyclic
  existing links (probe: an existing cycle returns `True`). N3: ARCHITECTURE §3 says
  "values an LLM picks from a fixed set of words" (`VisualCharacter` stays a `str`).
  N4: the migration tool replaces drop and recreate, not the guard (ADR 0014). N5:
  related ADRs of `convert/agents.py` and `convert/deliverables.py`. N6: line count
  above.
- D1, decided with the user (option B of 3): the descriptions of the `Literal`
  aliases are LLM-facing text in Python source, as ADRs 0011 and 0015 decide; the
  exception is stated in ARCHITECTURE §3 and in the rule of `.claude/CLAUDE.md`.
- 833 tests; lint, typecheck, markdownlint green; each commit checked alone.

### Block 6b — code review (`c8605b9`, `d4e6973`, `d04f658`, `4d1c95c`)

- `code-reviewer` subagent run once, read-only, with a prompt validated by the user
  (as in 6a, plus the 13 implementation decisions and the spec review findings, not
  to be repeated). Report: `docs/reviews/2026-12-01-task-entity-code-review.md`.
- Verdict: approved with minor fixes, no blocking issue; 2 warnings (C1, C2), 7
  suggestions (C3–C9), 1 unverified point (U1); each verified by the main session
  (code read, probes on foreign databases, a relative path and `creates_cycle` with
  and without `seen`): all confirmed.
- C1: sentinels in `outcome` and every id of the refusal tests (3 surviving mutants
  now caught). C2 / C3, decided with the user (option B of 3): `ForeignDatabaseError`
  refuses a database holding no Adjents table whatever its version, writes nothing,
  never advises deleting; both guard errors give the absolute path (3 tests, red
  first; ARCHITECTURE §3 updated). Rejected: deferring to the FastAPI app,
  `PRAGMA application_id` now (routed to the ADR 0014 exit condition).
- C4: a `+02:00` roundtrip comparing `isoformat()` (2 UTC-normalizing mutations
  caught). C5: no change, decided with the user (a timing test would be flaky). C6–C8:
  short ids, one sentinel constant and id helper, the date check's year from the
  fixtures. C9: unreachable branch removed, file-path logic in `_database_file()`.
  U1: the fingerprint message covers a rendering-only change after a library upgrade.
- Routed: `file:` URIs on disk get no parent directory (pre-existing) → Technical
  debt.
- `engine.py` 210 → 252 lines; 837 tests; lint, typecheck, markdownlint green; each
  commit checked alone.

### Merge — PR #12 (2026-12-02)

- PR #12 merged on 2026-12-02 (merge commit `535dcb1`, signed by GitHub, verified
  through the API); branch deleted locally and on GitHub.
- PR checks: Backend 33 s, Frontend 26 s, the 3 CodeQL analyses green. The CodeQL
  summary check, not required by `protect-main`, was still pending at the merge and
  finished green 17 minutes later.
- `main` checks: the 3 CodeQL analyses ran at the merge. The CI `push` run started
  10 minutes later, during GitHub's "Incident with Webhooks and Actions" (2026-12-02,
  16:26–20:51 UTC): Backend 36 s, Frontend 26 s, green. 5 checks, as expected
  (`uv.lock` unchanged).

**Stopped at:** step 5 complete (5.1–5.6) — PR #12 merged on 2026-12-02 (merge commit
`535dcb1`, signed by GitHub), branch deleted, CI green on main. Next: step 6.

---

## Last session — 2026-12-03 (step 6 — interview walkthrough)

Branch `refactor/walkthrough-interview`, created from `main` (`535dcb1`; PR #12 merged
on 2026-12-02). Base green: lint, typecheck, 837 tests. State commit `58281a7`.

### Plan (validated 2026-12-03)

- 6.1 in four blocks: tests, `generator/interview.py`, the two prompts, the smoke
  script (read, then one paid run). Notes in `docs/walkthroughs/step-6-interview.md`,
  one `docs(walkthrough)` and one `docs(state)` commit per block.
- One decision session for 6.2, 6.2b and 6.3 (linked: what a Generator message stores
  changes `resume()`, the transcript and 6.2b), then 6.2 → 6.2b → 6.3 with TDD, a
  second paid smoke run, 6.4 on the final code, 6.5.

### Block 6.1.1 — interview tests (`14a76b1`)

- 17 tests: mocked client (`MagicMock(spec=AnthropicClient)`, no signature check —
  probe), real `PromptLoader` on stub prompts, real in-memory database.
- 8 one-line mutations of `interview.py` survive (history, system prompt, retry
  feedback, reload order, no commit at all, `conversation_id`, empty transcript,
  missing-key default); file identical to `HEAD` after each.
- Probe: the in-memory engine shares one connection (`StaticPool`); a second session
  sees flushed rows, and closing it after a query rolls the first one's back →
  prove a commit with `rollback()` then a `populate_existing` read.
- Findings F79–F84 validated by the user: F79, F82 → 6.3; F80, F81, F84 → 6.2; F83 →
  6.2b / 6.3. No question.

### Block 6.1.2 — `generator/interview.py` (`c8f16a5`)

- 10 probes with a mocked client, the real prompts and the production factories: a
  resumed, completed interview creates a second `BusinessContext`; a failed
  extraction is never retried; valid JSON of the wrong shape is not retried; lax
  coercions (`"false"` → `True`); a refusal leaves the user message stored, and the
  next request sends two `user` turns (merged into one turn, per the SDK docstring);
  the retry error quotes the LLM reply; a `ValidationError` no longer carries input
  values (step 4.7); `resume()` of 10 messages runs 11 `SELECT`s.
- Plan T7 decision 5 (`session.merge()`) not implemented (same effect); correction
  to the 6.3 plan text: F62's open part is `_call_llm`'s message, not `str(exc)`.
- One question (the empty `InterviewError` class) → F91.
- Findings F85–F91 validated by the user: F85, F86 → 6.2b; F87, F88, F89, F91 → 6.3;
  F90 → 6.2.

### Block 6.1.3 — interview prompts (`61a2e5d`)

- Checked: the extraction prompt's hand-written schema has exactly the 15
  `BusinessContext` fields minus `id`, `conversation_id`, `created_at`; `model_hint`
  equals the router's `_GENERATOR_MODEL`; `work_hours` means the user's availability
  in the interview and extraction, every agent's default active window in org
  generation (ARCHITECTURE §3, §5), while VISION promises agents "working 24/7".
- Findings F92–F97 validated by the user: F92 → 6.3 (decision) and 7.3; F93–F97 →
  6.3. No question.

### Block 6.1.4 — smoke script and paid run (`fd9722a`)

- Read: the smoke builds its database outside the production factories (no schema
  guard, `expire_on_commit=True`), compares no `BusinessContext` field with the
  scenario, never runs `resume()`; one nominal English scenario. mypy `--strict` on
  it: clean.
- Paid run approved by the user (estimate ≈ $0.40): `--llm-debug`, base URL and custom
  headers removed from the environment. Exit 0, 12 calls all `end_turn`, no retry,
  11,749 output tokens (max 1,747 per call, cap 16,000), 117 s; ≈ $0.23 output
  measured + ≈ $0.15 input estimated.
- Observed: closing sequence followed exactly; agents announced as working during the
  day while `work_hours` = `18:00-23:00` (F92); v0.1 limits ignored (F95); "weekdays
  only" lost (F97); a 2-agent team announced vs 4 domains passed on; unrequested
  legal and tax figures; markdown and emoji in `message`.
- Two questions: the scenario's coverage → F101; Pylance on `_common` (expected, no
  setting added).
- Findings F98–F104 validated by the user: F98 → 6.2; F99–F104 → 6.3 (F102 also 7.3).
  6.1 complete: F79–F104.

### Decision session, part 1 — D1–D7, F92 (2026-12-03)

Each decision presented with the verified facts, 2–4 options, pros and cons, one
example under every option and a recommendation; details, probes and the rejected
options in `docs/walkthroughs/step-6-interview.md`, section "Decisions".

- D4 (C): a Generator message stores its text in `content` and the turn state
  (`ready_to_generate`, `missing_mandatory_info`) in `metadata`; the replay rebuilds
  today's JSON.
- D1 (A, after the user questioned the first recommendation B): text describing the
  shape and meaning of LLM-produced data lives in the types; task text lives in the
  `.md` prompts. Eight implications listed in the walkthrough (rule rewritten in
  `.claude/CLAUDE.md` and ARCHITECTURE §3, ADR 0012 amendment, output model
  docstrings written for the LLM, two tests per output model, field sections leave
  the prompts, 7.3, 8.5b, 10.2).
- D3 (B, B, A): one `InterviewTurn` model returned by `start()` and `reply()`;
  `missing_mandatory_info: list[MandatoryItem]` (`Literal` alias of the 12 keys,
  tested against the `interview.md` table); two model checks (ready ⇒ nothing
  missing, non-empty message).
- D2 (A): `BusinessContext(BusinessContextExtraction)`, the extraction output model
  holding the 15 LLM fields.
- F92 (A): the field becomes `user_availability` (the user's hours only;
  `SCHEMA_VERSION` 1 → 2); org generation changed in 6.3 only where the rename
  forces it, its rule in 7.3.
- D5 (B, A): one retry with feedback for turns and extraction; the correction text in
  a prompt file, failures appended as data.
- D6 (B): `extra="forbid"` on output models.
- D7 (A): `InterviewError` root, `InterviewNotStartedError`,
  `ConversationNotFoundError`; the final `LLMOutputValidationError` propagates
  unchanged; constant messages (F87, F91 fixed by construction).
- Still to decide: 6.2-A (missing message at `resume()`), 6.2-B (writing
  `message_ids` through `db/convert`), 6.2b-C (state after a failed call, restoring
  the completion), F101 (checking prompt behavior: smoke scenarios, step 10 eval, or
  both).

### Decision session, part 2 — 6.2-A, 6.2-B, 6.2b-C, F101 (2026-12-03)

Same format as part 1; details and probes in the walkthrough, section "Decisions".

- Probes: a deleted message row is accepted (no foreign key) and `resume()` reloads
  5 of 6 messages without error, the next request sending two merged `user` turns;
  the identity map is weak (`_WeakInstanceDict`), so `session.get()` avoids SQL only
  while the row object is held — correction to F90's premise; `merge()` on a held row
  sends one `UPDATE` of the changed column, and stays correct after a `rollback()`;
  `WHERE id IN (...)` returns rows sorted by id (primary key index), not in
  `message_ids` order; after a failed `reply()`, resending the same text sends it
  twice in one merged turn.
- 6.2-A (C): an id without a row raises `ConversationCorruptedError(InterviewError)`
  (`conversation_id`, `missing_message_ids`); `ConversationNotFoundError` (D7) moves
  forward to 6.2.
- 6.2-B (B): `merge(conversation_to_table(...))` at every write, the instance keeping
  the returned row; `resume()` reads the messages with one `IN` query, reordered in
  Python.
- 6.2b-C1 (B): a turn is atomic — user message and reply committed together after a
  successful call, nothing stored or kept in memory on failure.
- 6.2b-C2 (A, A): the extraction belongs to the closing turn (one commit with the
  `BusinessContext`); `reply()` after the conclusion raises `InterviewCompletedError`;
  `resume()` restores the completion from the `business_contexts` row; a `UNIQUE`
  constraint on `business_contexts.conversation_id` in 6.3, with the F92 schema bump.
- F101 (C): smoke scenarios in 6.3 (e.g. `alex`, `fr`, `noname`, `closing-no`, with
  automatic checks on stable facts), turned into an eval in step 10.
- One question (the undefined term "the `business_contexts` row") recorded as Q&A,
  with the correction to the presentation.
- Routed: eval of the interview scenarios → 10.1; the UI keeping the text of a failed
  turn, and how the onboarding route gets the completion and the `BusinessContext`
  after `resume()` → Technical debt (FastAPI app).

### Step 6.2 plan (validated 2026-12-03)

Each block follows the TDD cycle (red, minimum to green, lint / typecheck / tests,
diff and commit messages shown to the user first) and ends with its own `docs(state)`
commit.

- **Block 1 — characterization tests (F80, F81, F84)**, green from the start, each
  proven by a one-line mutation: a test helper reading what SQLite committed
  (`rollback()` then `populate_existing=True`) used by the `start()` / `reply()`
  tests (mutation M5); after `resume()`, a `reply()` sends the original history in
  order, with ids fixed in decreasing order (`monkeypatch` on `uuid4`) so the test
  still catches a missing reorder after the `IN` query (mutations M4, truncated
  history); the `interview` fixture returns instead of yielding, no test reads a
  private attribute, the column-format assertion goes through
  `conversation_from_table()`. Commit `test(interview): prove commits and the
  resumed history`.
- **Block 2 — `resume()` (6.2-A, part of 6.2-B)**: red tests — one `SELECT` for the
  messages, a deleted message → `ConversationCorruptedError` (`missing_message_ids`,
  no LLM call), an unknown id → `ConversationNotFoundError` (`conversation_id`);
  then one `IN` query, an id → row map walked in `message_ids` order, both classes
  under `InterviewError`. Probe first: attaching the SQL listener through the
  fixture's session (`async_session.bind`). Commits `feat(interview): raise typed
  errors for a missing or corrupted conversation`, `refactor(interview): load the
  resumed messages in one query`.
- **Block 3 — writing the conversation (F48, F90, 6.2-B)**: red test — no `SELECT` on
  `conversations` after `start()`; then `merge(conversation_to_table(...))`, the
  returned row kept in `self._conversation_row`, set by `start()` and `resume()`.
  Commit `refactor(interview): write the conversation through db/convert`.
- **Block 4 — smoke database (F98)**: `make_engine`, `create_db_and_tables`,
  `make_session_factory` replace `create_all` and the side-effect import; checked
  with `MYPYPATH=scripts uv run mypy --strict` (no paid run before 6.3). Commit
  `refactor(scripts): build the interview smoke database with the production
  factories`.
- Order: block 1 first, so that blocks 2 and 3 change covered code; block 3 before
  6.2b, whose atomic turn rewrites `_persist_messages()` on top of the `merge()`.
- Context: a `/clear` is planned between 6.2b and 6.3 (6.3 reads many other files).

### Block 6.2.1 — characterization tests (`b233200`, 2026-12-08)

- Probe first: `rollback()` then `select(...).execution_options(populate_existing=True)`
  through `session.exec()` hides a row that is only flushed and an update that is
  not committed, and shows a committed update.
- `_committed(session, table)` test helper (the probe's read); used by the 6 tests
  asserting that rows exist. `test_interrupted_interview_no_business_context` keeps
  a same-session read: for an absence it is stricter (it also sees flushed rows).
- `test_resume_reloads_conversation_and_messages` replaced by
  `test_resume_then_reply_sends_the_stored_history_in_order`: exact history sent to
  the LLM after `resume()` then `reply()`, 6 committed ids; decreasing ids
  (`monkeypatch` on the `uuid` name of `generator.interview`) so a reload sorted by
  id sends a reversed history. The `interview` fixture returns; no test reads a
  private attribute; JSON columns read through `conversation_from_table()`.
- Green from the start (characterization). 7 one-line mutations of `interview.py`,
  all killed, file identical after each (`cmp`): no commit in `_persist_messages()`
  (5 tests), `BusinessContext` not committed (1), participants swapped (1),
  `message_ids` never extended (2), reload reversed, sorted by id, truncated (1
  each). Under the `BusinessContext` mutation the duplicate test stays green: the
  next `reply()` commits the pending row with its messages (rewritten in 6.2b).
- `test_generator_interview.py` 330 → 367 lines; 17 tests (one replaced), 837 in
  total. Lint, typecheck, tests green.

### Block 6.2.2 — `resume()` (`67715ed`, `1c086ca`, 2026-12-08)

- Probe first: `AsyncSession.bind` is the `AsyncEngine`; a `before_cursor_execute`
  listener on its `sync_engine` records every statement and is removed cleanly; an
  empty `IN ()` runs.
- Typed errors (`67715ed`): `ConversationNotFoundError(InterviewError)`
  (`conversation_id`) and `ConversationCorruptedError(InterviewError)`
  (`conversation_id`, `missing_message_ids`), keyword-only, constant messages (ids
  only). `resume()` sets `_conversation` and `_messages` only after the checks, so a
  failed `resume()` leaves the instance unchanged (not tested). Red by collection,
  then a real red on a scratchpad copy against a stub declaring both classes without
  raising them: 2 failed (base `InterviewError`; `DID NOT RAISE`), 16 passed. The
  smoke script already catches both through `InterviewError`.
- One query (`1c086ca`): `select(MessageTable).where(col(MessageTable.id).in_(...))`,
  rows mapped by id and rebuilt in `message_ids` order. `_recorded_sql(session)`
  test helper (context manager around the listener). Red: `assert 4 == 1` (one
  `SELECT` per message). Mutations, both killed, file identical after each: rows
  kept in SQLite order (caught by the block 1 order test), missing ids not checked.
- `interview.py` 244 → 285 lines (300 = review trigger; 6.3 rewrites most of it);
  `test_generator_interview.py` 367 → 433; 19 tests, 839 in total. Lint, typecheck,
  tests green.

### Block 6.2.3 — writing the conversation (`79ea9eb`, 2026-12-08)

- Two tests: no `SELECT` on `conversations` during a `reply()`, after `start()` and
  after `resume()`. The second empties the session (`expunge_all()`) before resuming:
  otherwise the first instance still holds the row and the identity map would find
  it even if `resume()` did not keep it (a resume happens in a new session anyway).
  Red: `assert 2 == 0` for both (one `SELECT` per write, two writes per `reply()`).
- `_persist_messages()`: `self._conversation_row = await
  self._session.merge(conversation_to_table(...))`, then `commit()`; the `SELECT`, the
  insert-or-update branch and the `json.dumps` are gone (no `json.dumps` left in
  `interview.py`: F48 fixed). `resume()` keeps the row it loaded; `__init__` declares
  `_conversation_row` with a comment on why it is held though never read (F90 fixed).
- Mutations, both killed, file identical after each: `resume()` not keeping the row
  (the after-resume test), `merge()`'s row dropped (the after-`start()` test).
- `interview.py` 285 → 282 lines; `test_generator_interview.py` 433 → 470; 21 tests,
  841 in total. Lint, typecheck, tests green.

### Block 6.2.4 — smoke database (`9786e63`, 2026-12-08)

- `smoke_generator_interview.py` builds its database with
  `make_engine("sqlite+aiosqlite://")`, `create_db_and_tables()` and
  `make_session_factory()`: the schema version guard runs and sessions keep
  `expire_on_commit=False`, as in production (F98 fixed). The side-effect import of
  `adjents.db.tables` is gone (`db/engine.py` registers the tables). An explicit URL
  ignores `DATABASE_URL`, so `data/adjents.db` is never touched.
- Checked: ruff, `MYPYPATH=scripts uv run mypy --strict`; an offline probe imports
  the script, replaces `_load_env` with a no-op (no environment file loaded) and
  `LLMRouter` with a fake router returning a mocked client: `run()` completes (4 mock
  calls, `BusinessContext` created and read back, exit 0). Paid run after 6.3.
- Script 215 → 212 lines; 841 tests. Lint, typecheck, tests green.

### 6.2 closed (2026-12-08)

- Findings fixed: F48, F80, F81, F84, F90, F98; decisions 6.2-A and 6.2-B applied
  (`ConversationNotFoundError` moved forward from 6.3).
- Technical debt: the N `SELECT`s entry marked done; the F30 entry now names
  `_persist_messages()` instead of stale line numbers.
- `interview.py` 244 → 282 lines; `test_generator_interview.py` 330 → 470, 17 → 21
  tests; 837 → 841 in total.

### Question and decision — project tracking files (2026-12-08)

- The user asked where to see every finding with its routing and status, and how
  the Technical debt is scheduled and prioritized. Checked: findings are tabulated
  with their target step in `step-4-foundations.md` (F1–F72), the step 4b code review
  (F73–F78, the only one with a status column) and `step-6-interview.md` (F79–F104);
  older reviews use other ids (team setup: A / B / N and T / G / D / V; step 5: C / U);
  no file tracks a status per finding. The 44 Technical debt entries all name a
  target (≈ 14 a planned step, ≈ 22 a future feature, ≈ 8 a trigger) but carry no
  severity, no status, and the features have no order since the plan ends at step
  10. `PROJECT_STATE.md` grew from 548 lines (end of May) to 3,119; 87 % is history
  (28 Last sessions: 2,156 lines) or finished steps.
- Decided (options, pros and cons, one example each, recommendation A): an interlude
  after the step 6 merge, on its own branch, splits project tracking into five files
  (see Next steps, "Interlude — Project tracking files"); findings keep their native
  ids, qualified by their source; future reviews continue the F series.

### Step 6.2b plan (validated 2026-12-08)

Same cycle as 6.2; one `docs(state)` commit per block.

- **Block 1 — atomic turn (C1)**: a failed `reply()` call stores nothing and resending
  the same text sends one user turn; user message and reply written by one
  `_persist_messages()`; memory updated only after the commit. Commit
  `fix(interview): make a reply turn atomic`.
- **Block 2 — extraction inside the closing turn (C2a, F86)**: a failed extraction
  stores neither the closing turn nor a `BusinessContext`, and resending creates one;
  the extraction runs on the transcript in memory plus the current turn, then one
  commit; `_completed` set after it; `_build_transcript()` takes the messages.
  Commit `fix(interview): extract the business context inside the closing turn`.
- **Block 3 — refusal after the conclusion, restored at `resume()` (C2b, F85)**:
  `InterviewCompletedError(InterviewError)` (`conversation_id`, constant message),
  raised before any LLM call, also after `resume()` of a completed interview (session
  emptied first); `resume()` sets the completion when a `business_contexts` row has
  the conversation's id; the current duplicate test is replaced. Commit
  `fix(interview): refuse a reply once the interview is complete`.
- Agreed: `interview.py` will likely pass 300 lines (review trigger); its split is
  decided in 6.3, which rewrites the module. A failing commit (needs a `rollback()`)
  is handled in 6.3 with the `UNIQUE` constraint, which makes it testable. At the
  6.2b closure, a short "6.2 and 6.2b — implementation" section in the walkthrough
  points to the commits and these subsections.

### Block 6.2b.1 — atomic turn (`404a9d4`, 2026-12-08)

- Two tests: a refused `reply()` leaves the 2 messages of `start()` and 2
  `message_ids` (committed read); resending the same text sends exactly
  `[kickoff, reply, text]`, then 4 messages are stored. Red: `assert 3 == 2`; the text sent
  twice ("Left contains one more item").
- `reply()` builds the request from the history in memory plus the new user turn,
  then writes user message and reply with one `_persist_messages()` (one commit per
  turn instead of two). `_persist_messages()` builds the new `Conversation` locally,
  commits, then updates `_conversation` and `_messages`.
- Mutations: the user message stored before the call → killed (the target test fails
  on `3 == 2`, checked; 15 others fail on the duplicate primary key the mutation
  causes); the user message added to memory before the call → killed (resend test,
  resume history test); memory updated before the commit → **survives**, as expected:
  no test can make a commit fail yet → 6.3, with the `UNIQUE` constraint.
- `interview.py` 282 → 285 lines; `test_generator_interview.py` 470 → 520; 23 tests,
  843 in total. Lint, typecheck, tests green.

### Block 6.2b.2 — extraction inside the closing turn (`2852dc7`, 2026-12-08)

- Two tests: a concluding turn whose extraction returns invalid JSON raises
  `InterviewError` and leaves 2 messages and no `BusinessContext` (committed read);
  resending the same answer sends `[kickoff, reply, answer]` (memory unchanged), the
  extraction transcript ends with the closing turn, then 4 messages and one
  `BusinessContext` are stored. Red: `4 == 2` (closing turn stored despite the
  failure); the resend history held 2 extra messages.
- `reply()` runs the extraction on the messages in memory plus the current turn,
  then one `_persist_messages(turn, business_context)` commits user message, reply
  and context together; `_completed` is set after that commit (F86 fixed).
  `_build_business_context()` and `_build_transcript()` take the messages.
- Tooling trap hit again: the formatting hook removed the `business_context_to_table`
  import between two edits, while it had no use; restored once the use was in place.
- Mutations, all killed, file identical after each: completion set before the
  extraction (F86 back), transcript without the current turn, context not written (3
  tests), completion never set (duplicate test).
- `interview.py` 285 → 295 lines; `test_generator_interview.py` 520 → 573; 25 tests,
  845 in total. Lint, typecheck, tests green.

### Block 6.2b.3 — refusal after the conclusion (`7220aca`, 2026-12-08)

- Two tests replace the duplicate test (which expected a second, paid concluding
  turn): after the conclusion, a `reply()` raises `InterviewCompletedError` (its
  `conversation_id` checked) with still 3 LLM calls and one `BusinessContext`, on the
  same instance and after `expunge_all()` then `resume()` in a new one. Red by
  collection, then on a scratchpad copy against a stub: 2 failed, 24 passed — as
  `StopAsyncIteration`, the code making a fourth LLM call after the conclusion and
  exhausting the mock's three replies.
- `InterviewCompletedError(InterviewError)` (`conversation_id`, keyword-only,
  constant message); `reply()` raises it before any call, so the
  `and not self._completed` condition of block 2 is gone; `resume()` sets `_completed`
  when a `business_contexts` row has the conversation's id (one `SELECT`), with the
  rest of the state, after the checks (F85 fixed).
- Mutations, all killed, file identical after each: no refusal (2 tests), completion
  not restored by `resume()`, completion never set by `reply()`.
- `interview.py` 295 → **316 lines** (300 = review trigger, split decided in 6.3);
  `test_generator_interview.py` 573 → 597; 26 tests, 846 in total. Lint, typecheck,
  tests green.

### 6.2b closed (2026-12-08)

- Findings fixed: F85, F86; decision 6.2b-C applied (C1, C2a, C2b, completion from the
  `business_contexts` row). Walkthrough: section "6.2 and 6.2b — implementation".
- Routed to 6.3 (see its checklist item): a failing commit and its `rollback()`, with
  the `UNIQUE` constraint that makes it testable (the "memory updated before the
  commit" mutation survives until then); the split of `interview.py` (316 lines).
- `interview.py` 282 → 316 lines; `test_generator_interview.py` 470 → 597, 21 → 26
  tests; 841 → 846 in total.

### Step 6.3 plan (validated 2026-12-08)

Same cycle as 6.2; one `docs(state)` commit per block. Changes to the order first
suggested (prompts after the code, texts at the end), each accepted by the user:

- The audit and every prompt decision come first: F93, F97 and F102 may change a
  field's type or nullability, hence the table, and must be known before the single
  `SCHEMA_VERSION` bump; the field descriptions are then written once.
- The org generation change goes into the F92 rename commit: `org_generation.py:212`
  reads the renamed attribute, so a separate commit would not pass mypy.
- The D1 rule (`.claude/CLAUDE.md`, ARCHITECTURE §3) precedes the code it governs;
  the ADR 0012 amendment comes with the retry code it describes.
- A prompt's field sections leave the `.md` in the commit that moves that call to
  structured outputs, so a field's meaning never has two sources.

Blocks:

- **6.3.0 — audit and decisions (no code)**: `claude-api` skill, `prompt-audit` of
  both interview prompts, every claim checked in the docs or the SDK sources.
  Decisions, schema-related first: F93 (missing founder's name), F97 (shape of
  `user_availability`), F102 (announced team), the availability item key of
  `MandatoryItem`; then F94–F96, F103, F104 and each audit recommendation; the split
  of `interview.py`; the error raised by a failed commit and F105 (recorded here).
- **6.3.1 — D1 rule in the texts**: `.claude/CLAUDE.md` and ARCHITECTURE §3, wording
  proposed first. Commit:
  `docs: put the meaning of LLM output fields in the output types`.
- **6.3.2 — schema**: `UNIQUE` on `business_contexts.conversation_id`,
  `SCHEMA_VERSION` 1 → 2, commit:
  `feat(db): allow one business context per conversation`. Then the F92 rename
  everywhere it is read or written, org generation's label and rule line included,
  with a new test of its context message; the version stays 2 and the fingerprint is
  pinned again (no version 2 database exists outside the branch). Commit:
  `fix(generator): store the user's availability, not the agents' hours`. Plus any
  schema change decided in 6.3.0.
- **6.3.3 — failed commit**: an existing context row makes the closing commit fail;
  nothing stored, memory unchanged, session usable after `rollback()`. Mutations:
  memory updated before the commit (survived since 6.2b), no `rollback()`. Commit
  `fix(interview): roll back the session when a turn's commit fails` (with F105 if
  decided here).
- **6.3.4 — output models (D2, D3b/c, D6, D1 points 3–4)**: `MandatoryItem`,
  `InterviewTurn`, `BusinessContextExtraction` (final descriptions), `BusinessContext`
  inheriting; tests per output model (descriptions, no developer note, unknown key),
  the two model checks, the item keys against the `interview.md` table, F89 by
  probe. Commit:
  `feat(generator): add the interview turn and extraction output models`.
- **6.3.5 — structured outputs in the interview (D3a, D4, D5, D7, F79, F82, F83, F87,
  F88, F91)**: `InterviewNotStartedError`; turns, then extraction, on
  `complete_structured` (text in `content`, turn state in `metadata`, JSON rebuilt for
  the replay, one retry with `prompts/generator/output_correction.md`); exact
  messages and `system` of every call asserted; mutations M1–M3, M6, M7 replayed;
  the split decided in 6.3.0; smoke script adapted; ADR 0012 amendment (D1, D5, D6,
  D7), wording proposed first.
- **6.3.6 — task text of the prompts**: decisions of 6.3.0 applied, frontmatter
  `version` 2. Commit `feat(prompts): rewrite the interview prompts for Claude 5.5`.
- **6.3.7 — smoke scenarios (F99–F101)**: `--scenario {alex,fr,noname,closing-no}`,
  automatic checks, every field printed, `resume()` exercised, F100; checked offline
  (fake router) and with `mypy --strict`. Commit:
  `feat(scripts): add interview smoke scenarios with automatic checks`.
- **6.3.8 — second paid run**: cost re-estimated (price re-checked, schema input
  overhead), approval first; findings into the walkthrough; 6.3 closed.

Probe (2026-12-08): a commit failing on a constraint raises an `IntegrityError` whose
message quotes the SQL parameters, i.e. business data (`make_engine` does not set
`hide_parameters`), and leaves the session in `PendingRollbackError` until
`rollback()` → F105, recorded in 6.3.0.

### Block 6.3.0 — prompt audit and decisions (`74de974`, 2026-12-08)

Details, options and rejected alternatives in the walkthrough, section "6.3.0 — Prompt
audit and decisions".

- Audit (`claude-api` `prompt-audit`, target `claude-opus-5-5`, claims checked in the
  docs MCP): 17 prompt findings (A1–A17: 6 high, 7 medium, 4 low) and 4 request-side
  flags. Both prompts date from 2026-05-22 (Opus 4.7). The JSON-forcing stack and the
  field sections go with structured outputs (D1, D3, D5); the extraction prompt
  contradicts itself on inference; the kickoff is called "system" but sent as `user`.
- Probe: `hide_parameters=True` hides the SQL parameters from an error's message, the
  values staying on `exc.params`.
- Decided: F93 A (the name the user chose to be called by, nickname accepted, asked
  early, required — after the user questioned the first recommendation, a nullable
  field); F97 A (one `WorkHours` window, days and other windows in
  `additional_context`); F102 A (no team announced, domains recapped; extended: speak
  of domains, never of agents); item key `availability`; F94 A (English opening,
  switch at the user's first message); F96 A (after a "no", question 3 asked again);
  F95 A (v0.1 limits stated when the topic comes up); F103 B (brief answer when asked,
  no figure, nothing volunteered); F104 A (plain text, no emoji, prompt rewritten in
  prose); S C (retry-with-feedback helper in `llm/`); F105 A (`hide_parameters=True`,
  6.3.3); E C (failed commit: `InterviewCompletedError` when a context exists, else
  re-raised after `rollback()`); F106 A (routed to 10.1 and 10.2).
- One question (structured outputs on OpenAI and Google: designed for it, docs-checked
  in step 4b, verified in 10.2) and two corrections to the presentation (F95 moved out
  of the planned order without saying so; F102's consequence on agent names found late),
  recorded in the walkthrough.
- New findings: F105 (SQL error messages quote business data, 🟠, 6.3.3), F106
  (thinking blocks never sent back, 🟢, 10.1 / 10.2).
- Plan changes: no founder change in 6.3.2; 6.3.3 also carries F105 and E; 6.3.5 writes
  the helper in `llm/`.
- Routed: the structured availability shape (Technical debt, availability entry); the
  interface language passed to `start()` (Technical debt, onboarding route entry); the
  7.3 team-match check removed; 7.3 and 8.5b reuse the `llm/` helper.

### Block 6.3.1 — the D1 rule in the texts (`4042ec6`, `f2d7613`, 2026-12-08)

Details in the walkthrough, section "6.3.1 — The D1 rule in the texts".

- Grep of every place stating the rule: `.claude/CLAUDE.md`, ARCHITECTURE §3 and §9
  rewritten; the loader docstring unchanged (still true); specs, reviews and the
  Decisions log left as history.
- Rewritten: task text in the `.md` prompts, the shape and meaning of LLM-produced data
  in the output types; ARCHITECTURE §3 gains "LLM output types" (docstring for the LLM,
  no `Attributes:` section, a description on every field incl. what `None` means,
  correction texts in prompt files); §9 points to it; §12 holds the two tests.
- Probe (`transform_schema`): a field description replaces the alias description only
  for a field typed by the alias alone; under `list[...]` or `| None` both are kept →
  F107 (🟢), the two code comments corrected in the same commit.
- Decided (user's approval of the proposal): tests in §12; references "ARCHITECTURE
  §3; ADR 0012"; F107 fixed now.
- Routed: Python correction strings (`interview.py` → 6.3.5; `org_generation.py` → 7.3;
  `team_setup.py`, `reconfiguration.py` → 8.5b); ARCHITECTURE §3 `BusinessContext` text
  and a D6 bullet in "LLM output types" → 6.3.4.
- Checks: markdownlint clean; lint, typecheck, 846 tests green (no test change).

### Block 6.3.2 — schema (`f21b4c4`, `4768a68`, 2026-12-08)

Details in the walkthrough, section "6.3.2 — Schema".

- Probes: `Field(unique=True)` and `UniqueConstraint` give the same DDL and the same
  SQLite message naming the column; a table class drops an unknown keyword silently.
- `f21b4c4`: `UNIQUE` on `business_contexts.conversation_id`. Red `DID NOT RAISE`; with
  the constraint, the DDL fingerprint test failed until `SCHEMA_VERSION` 1 → 2 (ADR 0014
  guard proven); fingerprint pinned.
- `4768a68`: `BusinessContext.work_hours` → `user_availability` (model, table,
  conversions, extraction prompt, org generation label and rule line, both smoke
  scripts, ARCHITECTURE §3); agents keep `work_hours`. Red: 41 failures + 21 errors, all
  `work_hours — Field required`. New test of the org generation context message;
  mutation "Work hours" label back → killed. Version kept at 2, fingerprint re-pinned.
- F108 (🟢, found by the rename: `_VALID_ROWS` keys never checked against the columns)
  fixed in `4768a68` with `test_valid_row_names_every_column`, red for
  `BusinessContextTable` only before the column rename.
- Sizes: `tables.py` 256 → 259, `test_db_tables.py` 351 → 380,
  `test_generator_org_generation.py` 764 → 788. Tests 846 → 863. Lint, mypy (scripts
  included), markdownlint clean.

### Block 6.3.3 — a failed commit (`d5d37a8`, `00367a1`, 2026-12-08)

Details in the walkthrough, section "6.3.3 — A failed commit".

- Decided: Q1 A (`InterviewCompletedError` only when the failed write carried a context
  and one now exists; any other failure re-raised); Q2 A (two commits); F109 added; T4
  and T5 added after the mutation run.
- `d5d37a8` (F105): `make_engine()` sets `hide_parameters=True`; red: the
  `IntegrityError` message quoted a row value.
- `00367a1` (E, F109): the whole write of a turn is guarded, since `merge()` autoflushes
  the new rows (a constraint fails there, never at the commit: `merge()` is an upsert);
  `rollback()` on failure; memory, `_conversation` included, set after the commit only.
  Reds: `IntegrityError` instead of `InterviewCompletedError`, then
  `PendingRollbackError` twice. T4 (patched `commit()`, "database is locked") and T5
  (ordinary turn failing while a context exists) green at once, each proven by a
  mutation.
- Mutations: 6 killed, including the 6.2b survivor "memory updated before the commit"
  (by T4 only).
- New finding F109 (🟢, fixed): `start()` set the conversation before its commit.
- Sizes: `interview.py` 316 → 332 (split in 6.3.5, S), `test_generator_interview.py`
  597 → 776, `engine.py` 252 → 257, `test_db_engine.py` 407 → 435. Tests 863 → 869.

### Block 6.3.4 — output models (`cfb73f1`, 2026-12-08)

Details in the walkthrough, section "6.3.4 — Output models".

- Every LLM-facing text (class docstrings, field and alias descriptions), the
  developer-note markers and the prompt key change approved by the user before writing.
- Probes: a validator's error has `loc == ()`; the SDK turns `pattern` into a
  `{pattern: …}` description inside the `anyOf`; F89 fixed by the type (`"false"` →
  `False`, a string for the item list refused).
- Written: `MandatoryItem` (12 keys, `availability`), `InterviewTurn` (two model checks,
  constant messages), `BusinessContextExtraction` (15 described fields, F92, F93, F97,
  F104), `BusinessContext` inheriting it; `extra="forbid"` on output types (D6); the
  `interview.md` row key `availability`; ARCHITECTURE §3 (`extra="forbid"` bullet,
  `BusinessContext` sketch with both classes).
- 16 tests; red against a stub (12 failures), the prompt-table test red on the
  repository (`availability` vs `work_hours`); 9 of 9 mutations killed.
- Sizes: `generator/models.py` 81 → 228, `test_models_generator.py` 151 → 320. Tests
  869 → 885.

### Block 6.3.5 — structured outputs in the interview (`742edf5` to `b0bff60`, 2026-12-08)

Details in the walkthrough, section "6.3.5 — Structured outputs in the interview".

- Decided (each recommendation approved): the helper takes the client, two attempts
  fixed by the code, feedback lines `- location: message` with `error_location()` made
  public (Q1); the replay as `model_dump_json()`, one literal test (Q2); four code
  commits then the ADR amendment, after the extraction (Q3, departure from the plan's
  letter, stated); the `InterviewError` docstring in the extraction commit (Q4).
- Probes: `json.dumps` escapes accents and adds spaces where `model_dump_json()` does
  not; a turn rebuilds identically from `content` and `metadata`; an equal start and
  end of `user_availability` gives a short "Value error" message.
- `742edf5`: `complete_structured_with_retry()` in `llm/retry.py`; red 11 of 11 against
  a stub, 9 mutations killed. `ab63128`: `InterviewNotStartedError`; 3 killed.
- `46f3be5`: turns on `complete_structured()`, `start()` and `reply()` return
  `InterviewTurn`, text in `content` and state in `metadata` (D4), the replay rebuilt;
  `generator/output_correction.md` (with a `# Output correction` heading for MD041,
  after the user questioned a lint exception for all prompts); "Output format" out of
  `interview.md`; smoke script adapted, run offline. 35 reds, 11 mutations killed.
- `a49efea`: the extraction on `complete_structured()`, `BusinessContext` built from
  `BusinessContextExtraction` (D2); four field sections out of
  `extract_business_context.md`; `InterviewError` never raised itself. 12 reds, 9
  mutations killed. 6.1's M1, M2, M3, M6, M7 all killed.
- `b0bff60`: ADR 0012 amended (D1, D5, D6, D7, the helper; corrects the 2026-11-30
  point 2).
- Fixed: F79, F82, F83, F87, F88, F91. No new finding (next: F110).
- Sizes: `interview.py` 332 → 319 (above the 300 trigger, routed to 6.4),
  `test_generator_interview.py` 776 → 1,096, `retry.py` new 98, `test_llm_retry.py`
  new 213, `interview.md` 82 → 68, `extract_business_context.md` 70 → 13. Tests
  885 → 904.

### Block 6.3.6 — the interview prompts for Claude 5.5 (`ab703db`, `799609b`, 2026-12-09)

Details in the walkthrough, section "6.3.6 — The interview prompts for Claude 5.5".

- Every text the model reads approved word for word before writing (`interview.md` in
  two validations, then the extraction prompt). H2 and H12, cited in 6.3.0 but kept
  outside the repository, now recorded in the walkthrough.
- Decided: Q1a A (`##` headings, item table kept); Q1b B (the three closing questions
  as a numbered list of intents: the user's choice against the recommendation, an
  exception to F104's prose for this list only); Q2 A (`kickoff_message` stays
  `"Hello."`, described as an automatic first message); Q3 A (F110 tested now, the
  default routed to 6.5); Q4 (extraction: task and reader, facts versus suggestions,
  the transcript's form).
- `ab703db`: both prompts rewritten, `version: 2`; F93–F97, F102–F104, H2 and H12
  applied (behavior checked in 6.3.7 and 6.3.8). The availability row omits "agents may
  work outside these hours", false until 7.3. No `models.py` description changed. No
  red, no mutation (prompt text only).
- `799609b` (F110, 🟢): no test wrote `kickoff_message`; the mutation reading the
  constant survived (904 green). New test with a stub kickoff, green at once, 2
  mutations killed.
- Sizes: `interview.md` 68 → 107, `extract_business_context.md` 13 → 26,
  `test_generator_interview.py` 1,096 → 1,118. Tests 904 → 905. Next finding: F111.
- Routed: the availability row's wording → 7.3; the `"Hello."` default (F110) → 6.5.
- Correction to the presentation: the announced prompt sizes (≈ 85 and 31 lines) were
  wrong.

### Block 6.3.7 — interview smoke scenarios (`8f43524`, `fd32997`, 2026-12-09)

Details in the walkthrough, section "6.3.7 — Interview smoke scenarios".

- Probe: the in-memory engine uses a `StaticPool`, so a new session sees the first
  one's commits; the smoke resumes the interview with no LLM call.
- Decided (each recommendation approved, Q2b after a revision): Q1 A (scripted user);
  Q2 (four scenarios with automatic checks and a reading list); Q2b C (emoji allowed:
  `"or emoji"` dropped from the `message` description, the smoke counts them as
  information — the first recommendation, an emoji check, re-examined after the user's
  question: emoji display as they are in plain text, the stated reason held for markdown
  only); Q3 A (`resume()` after turn 3 in every scenario); Q4 B (data in
  `scripts/_interview_scenarios.py`; a single consumer is fine, the split serves
  readability); Q5 A (one scenario per run, `alex` by default). The scripted messages
  approved word for word, one scenario at a time.
- `8f43524` (F111, 🟢): the `message` description keeps the markdown ban with an exact
  reason and drops the emoji ban. No red, no mutation (LLM text only).
- `fd32997`: `--scenario {alex,fr,noname,closing-no}`; checks on the concluding turn,
  items still missing after a given turn, markdown in replies (F104), the resumed
  conversation and the extracted facts; every field printed (F99); emoji counted; exit
  1 on a failed check; unknown expectation fields refused before any paid call (an
  addition stated at the presentation); F100 fixed. `alex` keeps run 1's turns.
- Offline driver (session scratchpad, mocked client, real interview, database and
  prompts): 13 cases, each check type passing once and failing once. Not proven offline:
  the real model's wording against the checks, whether each scenario concludes within
  its turns, real conditions — the subject of 6.3.8.
- Sizes: `smoke_generator_interview.py` 216 → 328, `_interview_scenarios.py` new 332.
  Tests 905 (unchanged). Fixed: F99, F100, F101 (scenarios; the eval stays in 10.1),
  F111. Next finding: F112.

### Block 6.3.8 — second paid run (`47e761c` to `5d10aec`, 2026-12-09)

Details in the walkthrough, section "6.3.8 — Second paid run".

- Estimate: prices checked in the docs ($4 / $20 per MTok); the structured-outputs
  system prompt is undocumented in size (assumed ≈ 300 tokens per call); ≈ $2.10 for the
  four scenarios, recalibrated after `alex` on the measured output (≈ 580 tokens per
  call). Each run approved by the user just before, one at a time.
- 7 runs, ≈ $2.77 (output measured, input estimated); every call `end_turn`, no retry,
  at most 1,142 output tokens. `alex` 1 (v2) never concluded; `alex` 2 (v3) 13 / 13;
  `fr` 1 12 / 13 (dash lines), `fr` 2 12 / 12 (a second sample asked by the user);
  `noname` 1 11 / 12, `noname` 2 (v4) 12 / 12; `closing-no` 13 / 13 (its "Not yet" met
  the third closing question: collected, then the question asked again).
- Human reading: F92–F97, F102–F104 and H12 observed as decided in the final runs; F103
  answered on request without figures in both `fr` runs.
- Decided and fixed (texts approved word for word): F112 (🟢, `a009bfc`) the `alex` and
  `fr` turns answer what the user keeps and when they review; F113 (🟢, `47e761c`) a
  question unanswered after two asks becomes a stated, correctable assumption, prompt
  v3; F114 (🟢, `98b01ca`) dash-led lines reported as information, only bold and
  headings fail; F115 (🟠, `5d10aec`) the Generator proposed a name and took an
  unrelated "yes" as accepting it: proposing a name is now forbidden, prompt v4.
- Corrections to the presentation: F114 first deferred for a wrong reason (the report
  does not change the model's input); a `/clear` recommended at an estimated 55 % of
  context, the user read 42 %.
- Sizes: `interview.md` 107 → 113, `_interview_scenarios.py` 332 → 335,
  `smoke_generator_interview.py` 328 → 349. Tests 905 (unchanged). Next finding: F116.
- Routed: 7.3, tasks extracted in the user's words beyond v0.1 ("Handle URSSAF
  declarations").

### 6.3 closed (2026-12-09)

Blocks 6.3.0–6.3.8 done: every finding routed to 6.3 is fixed or decided, and F105,
F107–F115, found during 6.3, are fixed (F106 routed to 10.1 and 10.2).

### Step 6.4 — docstrings and comments (`c6a4730` to `ee9c359`, 2026-12-09)

Details in the walkthrough, section "6.4 — Docstrings and comments".

- Same method as 4.4: every module touched by step 6 read again, every sentence
  checked against the code, each block's text proposed in full; a syntax tree
  comparison proved that only text changed. Four commits: `c6a4730` (`interview.py`),
  `f2278d1` (F116–F118), `4e86608` (tests), `ee9c359` (smoke scripts).
- Probes: a second `start()` keeps the earlier messages in memory (F119); a malformed
  row leaves `resume()` half done (F120); the interview's commit and rollback carry
  the rows the caller left pending in its session (now in the class docstring).
- Decided (each recommendation approved): Q1 A (F117, F118 fixed outside the planned
  files); Q2 A (the docstrings state the contract, F119 and F120 fixed in 6.5); Q3 A
  (`interview.py` stays one module); Q4 B (the scripts' false sentences, a finding
  number in a docstring, five functions documented; the reading lists keep theirs).
- Corrections to the presentation: the size estimate (≈ 360, then 400–430; 457 on
  the draft, decided before writing); ARCHITECTURE §1 and §9 found only after the
  user's question; six draft sentences corrected before they were proposed.
- Sizes: `interview.py` 319 → 457 (docstrings 34 → 170 lines),
  `test_generator_interview.py` 1,118 → 1,154, `smoke_generator_interview.py`
  349 → 356; other files +1 to +17. Tests 905 (unchanged). Next finding: F121.
- Routed: F119, F120 → 6.5; a docstring of `test_generator_org_generation.py` → 7.4;
  a decision id in a `team_setup.py` comment → 8.7; moving the interview's errors to
  their own module → Technical debt (FastAPI app).

### Step 6.5 — reviews and fixes (`907ca71` to `3aec326`, 2026-12-09)

Details in the walkthrough, section "6.5 — Reviews and fixes"; reports in
`docs/reviews/2026-12-09-interview-spec-review.md` and
`docs/reviews/2026-12-09-interview-code-review.md`.

- Spec review (`907ca71`): ⚠️ in the strict sense, no violation; 7 findings
  (F121–F127, all 🟢). Code review (`b355a64`): approved with minor fixes; 10
  findings (F128, F129 🟠; F130–F137 🟢). Each verified by the main session (probes,
  mutants on the full suite): all confirmed, F137 in part.
- Fixed, one commit each (a red first where behavior changed, then mutants): F110
  (`56124d3`), F125 (`ffba957`), F119 (`daac218`), F120 (`f1328a9`), F124 and F131
  (`6f358d5`), F128 (`a164677`), F129 (`64b6780`), F134 (`eb506b6`), F136
  (`b6cd71c`), F127 (`a5dcce0`); F121, F126 and F137's `Raises:` line (`cff16b3`);
  F122, extraction prompt version 3 (`cf74c11`); the specs' header note (`a26b067`).
- Decided (each recommendation approved): the interview errors moved to
  `generator/interview_errors.py` (`0761ee3`) before the fixes took `interview.py`
  past 500 lines; `InterviewAlreadyStartedError` (F119); a stored turn no longer
  valid raises `ValidationError` at `resume()` (F124); the specs' header note is the
  model for 7.5 and 8.x; a resolved Technical debt entry is removed.
- Corrections to the presentation: F127 left out of the fix order, then fixed;
  "11 times" for 10 in the code review report; two validated docstrings corrected
  before their commit; two plan statements; F129 committed before its diff was shown.
- Sizes: `interview.py` 457 → 436, `interview_errors.py` new (101),
  `test_generator_interview.py` 1,154 → 1,491, `test_generator_interview_errors.py`
  new (62). Tests 905 → 925. Next finding: F138.
- Routed: F122's scenario and F123 → 10.1; F130 → 10.2; F132, F133 → the F30 entry;
  F135 → Technical debt (v0.2); F137's empty text → Technical debt (FastAPI app).

**Stopped at:** step 6 complete (6.1–6.5). Next: the PR, on request; after its merge,
the interlude (Project tracking files).

---

## Next steps

Each step follows the same cycle unless stated otherwise: create the branch from an
up-to-date main → work → `make lint && make typecheck && make test` → update
PROJECT_STATE (Last session + this checklist) → commit → GitHub PR → merge commit →
delete the branch (local + remote) → `git checkout main && git pull`.

Walkthrough steps (4, 6, 7, 8) follow this sub-sequence: (a) read the **tests first**
(they are the executable spec), then the source, then the prompts, then run the smoke
script; (b) add docstrings and comments; (c) spec review (`spec-reviewer` subagent,
report in `docs/reviews/`); (d) code review (`code-reviewer` subagent, report in
`docs/reviews/`); (e) review findings together and fix them with TDD.

### Step 0 — Repair the environment and merge feature 3

Branch: `feat/post-generation-team-setup`

- [x] 0.1 Delete and rebuild `backend/.venv` (`uv sync --all-groups`)
- [x] 0.2 VS Code workspace settings fixed; terminals and Claude Code restarted
- [x] 0.3 Backend checks green (ruff, mypy --strict, 244 tests); frontend failures
  confirmed as pre-existing on main (fixed in step 2)
- [x] 0.4 Update PROJECT_STATE (milestone table, Last session, this plan)
- [x] 0.5 Commit `docs(state)`, push, open PR #1 with a "Known issues" section (B1, B2,
  A1–A5 → step 8)
- [x] 0.5b Fix the pre-existing frontend CI failures (moved here from step 2.4 so that
  main is green before the step-by-step workflow starts — the GitHub Actions CI on
  main had been red since 2026-06-02): `.prettierignore` (pnpm-owned files),
  `src/vite-env.d.ts` (Vite client types), vitest `--passWithNoTests` until real
  frontend tests exist
- [x] 0.6 PR #1 CI green → merge (merge commit), delete the branch, pull main

### Step 1 — Document architecture rationale

Branch: `docs/architecture-rationale`

- [x] 1.1 ARCHITECTURE: new section "Agents are data, not code" — what agent-as-code
  would mean, why it is impossible here (agents are generated at runtime), impact
  (one generic loop, reconfiguration = DB update), trade-offs (behavior must be
  expressible through fields + prompts + skills)
- [x] 1.2 ARCHITECTURE §4 Messaging: typed message passing explained (`Message`
  Pydantic model, mailbox analogy), `MessageDispatcher` role (not implemented yet),
  why (concurrent asyncio tasks, deadlocks, logging/replay, isolated tests), trade-offs
  (indirection, request/response correlation via `parent_message_id`, async debugging,
  in-memory queue ⇒ persist messages), Redis path for a hosted version
- [x] 1.3 ARCHITECTURE §5: what APScheduler and Celery are, impact of the asyncio
  choice, trade-offs (single process, no multi-machine scaling, hand-written calendar
  rules), what would change for a hosted multi-tenant version
- [x] 1.4 CLAUDE.md: one-line pointer to ARCHITECTURE for each architecture rule;
  file size rule; docstring convention

### Step 2 — Update dependencies

Branch: `chore/deps-update`

- [x] 2.1 Backend: bump every dependency in `pyproject.toml` to the latest stable
  version (`anthropic`, `openai`, `google-genai`, `pydantic`, `sqlmodel`, `chromadb`,
  `fastapi`, dev tools…); `uv lock --upgrade` + `uv sync --all-groups`; fix the
  outdated `google-generativeai` name (actual dependency: `google-genai`) in
  `.claude/CLAUDE.md` rule 6, ARCHITECTURE §2 and ADR 0001 (amend, never delete)
- [x] 2.2 Check PyPI for a 1.x major release of the `anthropic` Python SDK; if
  released, follow its migration guide (breaking changes) — 1.x and 2.x both
  released; upgraded to 2.1.0, no code change needed
- [x] 2.3 Frontend: bump dependencies; resolve tech debt ESLint 10 (`eslint.config.js`)
  and Vite 8 (`vite.config.ts`); CI actions bumped, Node 24, pnpm pinned
- [x] 2.4 ~~Fix pre-existing frontend check failures~~ — done in step 0.5b
- [x] 2.5 Full checks green + run the 3 smoke scripts (real API calls — paid) — org
  generation and team setup ✅; interview ❌ on its scenario (not the SDK) → 3.4b

### Step 3 — Migrate to the Claude 5.5 generation

Branch: `chore/claude-5-5-migration`

- [x] 3.1 Choose models per role: Generator (interview, extraction, org generation) →
  `claude-opus-5-5`; team setup (conversations + extraction) → `claude-sonnet-5-5`.
  These are the Anthropic defaults — selection among Anthropic / OpenAI / Gemini comes
  in step 10, so `complete()` stays provider-neutral
- [x] 3.1b ADR 0012 — provider-neutral LLM call contract (written before 3.2)
- [x] 3.2 `AnthropicClient` (TDD — 35 new tests, 279 total; caller effort constants
  done here, since a required `effort` needs them to type-check): `Effort` type (`low` / `medium` / `high`, in
  `adjents/llm/types.py`), `effort` required on every call (no client default); explicit
  `thinking: {type: "adaptive", display: "summarized"}` + DEBUG logger
  `adjents.llm.thinking`; `max_tokens` default 16000 (org generation 64000); read
  `get_final_message()` and check `stop_reason` before the text → `LLMRefusalError` /
  `LLMTruncatedError` / `LLMResponseError` (`adjents/llm/errors.py`), no retry and no
  wrapping in callers; DEBUG log of `stop_reason` + `usage.output_tokens`, WARNING on
  refusal / truncation (no content); read-only `model` property; confirmed: no prefill,
  `temperature` or `tool_choice` sent; server-side fallbacks deferred to step 10
- [x] 3.3 Re-verify the non-streaming threshold in the upgraded SDK (done in the design
  session); fix the `anthropic_client.py` docstring (rewritten in 3.2) and
  ARCHITECTURE §2; **amend** ADR 0007 (rationale correction + Option B "no
  workaround" correction — never delete); **amend** ADR 0008 (model + routing via
  `LLMRouter`)
- [x] 3.4 Model IDs: private constants in `router/router.py` + new
  `LLMRouter.get_team_setup_client()` (no hard-coded model ID outside the router);
  effort constants in each caller; smoke scripts get their clients from the router and
  print `client.model`; `model_hint` updated and documented as informational;
  `backend/README.md`; ARCHITECTURE §8 (IDs, `RouterDecision`: `temperature` →
  `effort`, status note) and §9
- [x] 3.4b Fix `smoke_generator_interview.py`: the scripted Alex Chen scenario never
  gives the daily rate (`financial_goals`) nor the email / banking tools
  (`existing_tools`), so the interview never reaches `ready_to_generate` (seen in step
  2.5). Complete the scenario only (prompt audit = step 6.3): daily rate €450 (turn 5);
  Google Workspace `alex@luminescence.com` + Qonto business account (turn 6). If the
  scenario is not enough, stop and ask — scenario completed; the smoke run of 3.5
  reaches `ready_to_generate` (scenario change only, prompt untouched)
- [x] 3.5 Re-run the smoke tests (paid — cost estimate approved first) — 3/3 ✅,
  about $1.1 (see Last session 2026-10-22, step 3)

### Step 4 — Walkthrough: foundations

Branch: `refactor/walkthrough-foundations`

Walkthrough notes and findings: `docs/walkthroughs/step-4-foundations.md`.

- [x] 4.1 Walkthrough: models (`agents/`, `messaging/`, `memory/`, `projects/`,
  `deliverables/`, `generator/models.py`) + their tests — findings F1–F12
- [x] 4.2 Walkthrough: `db/` (`tables.py`, `convert.py`, `engine.py`) + tests —
  findings F13–F31
- [x] 4.3 Walkthrough: `prompts/loader.py`, `llm/anthropic_client.py`,
  `llm/types.py`, `llm/errors.py`, `router/router.py` + tests (incl.
  `test_llm_errors.py`) — findings F32–F42
- [x] 4.4 Docstrings + comments — done 2026-10-29, findings F43–F47
  (`anthropic_client.py`, `types.py` and `errors.py`
  already have full docstrings from step 3: review only). From the walkthrough: class
  docstrings for the 6 model modules and module docstrings per the convention —
  purpose, place in the flow, entry points, related ADRs (F8);
  `test_models_agents.py` module docstring lists `BlockingQuestion` (F11);
  `router.py` — docstrings for `LLMRouter` and `LLMConfigError` (API key resolution
  order: direct argument, then `ANTHROPIC_API_KEY`); `prompts/loader.py` — module
  docstring per the convention, docstrings for `PromptLoader`, `LoadedPrompt`,
  `_parse_frontmatter` (F41)
- [x] 4.5 Spec review against ARCHITECTURE §3 + ADRs 0002–0004, and for the LLM layer
  against ADR 0007 (amended), ADR 0012 and ARCHITECTURE §2 / §8 — done 2026-10-29,
  findings F48–F59 (`docs/reviews/2026-10-29-foundations-spec-compliance.md`)
- [x] 4.6 Code review — done 2026-10-29, findings F60–F72
  (`docs/reviews/2026-10-29-foundations-code-review.md`)
- For 4.5 and 4.6, the subagent prompt points to
  `docs/walkthroughs/step-4-foundations.md` and states: findings F1–F59 (F48–F59 from
  the 4.5 spec review, also in its report) are already known and routed — do not
  report them again; report only new findings, or an argued disagreement with an
  existing finding or decision. 4.5 focused on what the walkthrough did not check
  systematically: CLAUDE.md conventions (file size, docstrings, no prompt strings in
  Python source), ADR 0004 and ADR 0010, consistency between the 4.4 docstrings and
  the code. Rationale: avoid re-deriving known findings and de-duplicating them in
  4.7, while keeping an independent review
- [x] 4.7 Review findings together (walkthrough + 4.5 + 4.6), fix with TDD. Walkthrough
  findings (details in `docs/walkthroughs/step-4-foundations.md`):
  - ✅ (block 8, `0737b88`) F1: tests based on `model_copy(update=...)` (no validation) rebuilt through
    `model_validate`
  - ✅ (block 2, `4eb0d2a`, `e0508ff`) F2 (Q2): `mypy --strict adjents/ tests/` in Makefile + CI; all 53 test errors
    fixed, including the tests of steps 7 and 8
  - ✅ (block 7, `eadf81a`) F3 (Q1): `AgentSpec` invariants in the model (`Field` constraints / validators)
    and reference constants in `agents/models.py`; callers rewired in 7.2 / 8.3.
    F72 (Q1 scope extended): one shared `WorkHours` type with range checks (not a
    format-only pattern), used by `AgentSpec` and `BusinessContext`; an end before
    the start is accepted and documented as a window crossing midnight; boundary
    tests
  - ✅ (block 8, `0737b88`) F4: `AwareDatetime` for every `datetime` field
  - ✅ (block 8, `0737b88`) F5: `BlockingQuestion` consistency `@model_validator` (ADR 0004 schema kept)
  - ✅ (block 11) F7: `BusinessContext` added to ARCHITECTURE §3 and to its serialization table
    (6 list fields — confirmed in 4.2)
  - ✅ (block 8, `0737b88`) F9: tests for the "required but nullable" contract and a JSON-mode roundtrip.
    F61: `Message.metadata` / `Memory.metadata` typed `dict[str, JsonValue]`, and
    `allow_nan=False` in the two `json.dumps` calls (`JsonValue` accepts NaN); tests
    (datetime / tuple → `ValidationError`, NaN rejected)
  - ✅ (block 8, `0737b88`) F12: error tests with one missing field each + assertion on `errors()` locations
  - F10: tautological tests accepted as is (no action)
  - ✅ (block 4, `dac9168`) F13: DB path anchored on the repository root (`data/adjents.db`, ARCHITECTURE
    §1) instead of the working directory; `create_db_and_tables` creates the
    directory; test. F68: directory creation skips in-memory URLs
    (`make_url().database` is `None`, `":memory:"` or a `file:` URI); tests with
    `:memory:` and `tmp_path / "sub" / "a.db"`
  - ✅ (block 4, `dac9168`; `conftest.py` in block 5, `ccff431`) F14: engine and
    session factories in `db/engine.py` (no engine created at import), used by
    `conftest.py`; new `test_db_engine.py` (`_async_url`,
    `create_db_and_tables`, `get_session`). F67: `os.getenv(...) or default` (an
    empty `DATABASE_URL` fails at import today) and a rewrite based on
    `make_url().drivername` (handles `sqlite://`); tests for `""`, `sqlite://`
  - ✅ (block 4, `dac9168`) F46 (with F14): `engine.py` imports `adjents.db.tables` (`# noqa: F401`) so
    `create_db_and_tables` always registers the 12 tables; test in a fresh process
  - ✅ F15 (block 4, `dac9168`): `expire_on_commit=False` in the shared session factory + test (attribute
    read after commit raises `MissingGreenlet` today). ✅ **F66 (🟠, block 5,
    `ccff431`)**: once
    `conftest` uses that factory, `session.get()` after commit returns the
    identity-map object without any `SELECT`, so the 33 DB roundtrip reads would no
    longer read SQLite — read back in a fresh session (or `expunge_all()`) and add a
    guard test (row corrupted in raw SQL → `*_from_table` raises; also F26's
    corrupt-JSON case)
  - ✅ (block 6, `6ed7c78`) F17: remove the table defaults that diverge from the
    domain (`is_paused=False`,
    `"[]"`…) so an omission fails with `NOT NULL` instead of a silent value
  - ✅ (block 6, `6ed7c78`) F18: schema drift test (ADR 0002): domain fields ==
    table columns, parametrized,
    with the `metadata` → `metadata_json` rename
  - ✅ (block 3, `ebaf327`) F19 (Q5): split `db/convert.py` (404 lines) into a `db/convert/` package per
    domain, mirroring the domain modules
  - ✅ (block 11) F21 (Q6): ARCHITECTURE §1 — remove "migrations (via SQLModel)"; §3 — fix
    "`fromisoformat` … timezone-aware" (a naive string stays naive)
  - ✅ (block 6, `6ed7c78`) F23: `test_all_tables_exist` (12 tables, exact set
    instead of `issubset`,
    docstring); delete the dead `test_unused_import_unused`
  - ✅ (block 6, `6ed7c78`) F25: replace the SQLAlchemy-only table tests with
    constraint tests (`NOT NULL`
    rejections), alongside F18
  - ✅ F26: `test_db_convert.py` — module-level imports (✅ block 3, `ebaf327`); tests
    for a naive date (✅ block 8, `0737b88`), corrupt JSON and an unknown enum value in a row
    (✅ block 5, `ccff431`)
  - ✅ (block 5, `ccff431`) F27: one fixture decorator style in `conftest.py` (team setup fixtures move in
    8.3)
  - ✅ (block 9, `62adcb9`) F32 (Q7): remove `LoadedPrompt.render()` and its 2 tests (fails on the prompts'
    own JSON braces; unused in production)
  - ✅ (block 9, `62adcb9`) F33: frontmatter parser — normalize line endings, raise on an unterminated
    frontmatter block, tests. F70: strip a UTF-8 BOM (`utf-8-sig`); reject any
    non-blank line inside the block that is not `key: value` (an unterminated block
    closed by a `---` rule in the body is not caught otherwise); a quoted value
    needs at least 2 characters; one `tmp_path` test per case
  - ✅ (block 9, `62adcb9`) F44 (with F33): a value accepted by `isdigit()` but rejected by `int()` (`²`) no
    longer raises an uncaught `ValueError`; test
  - ✅ (block 9, `62adcb9`) F47 (with F33 / F34): `load_all()` keys built with `as_posix()` (OS-independent
    separator); test
  - ✅ (block 9, `62adcb9`) F34: loader tests on `tmp_path` files (parser cases from F33); `load_all` tests
    read the cache; no assertion on a real prompt's `model_hint`. F63: `get()`
    rejects keys resolving outside the prompts directory (`..`, absolute) with an
    `is_relative_to` check; `tmp_path` test
  - ✅ (block 11) F35 (Q7): ARCHITECTURE §9 "How prompts are loaded" rewritten — fixed system
    prompts + agent context in a message, no templating today, `PromptLoader(Path)`,
    `load_all()` not called at startup yet
  - ✅ (block 10, `a65a60f`) F37: 2-3 `AnthropicClient` tests through `httpx2.MockTransport` with the real SDK
    (success with the JSON body actually sent, refusal, mid-stream error event) —
    **before F36**. F71: assert the `Authorization: Bearer` header carries the key,
    and `monkeypatch.delenv` `ANTHROPIC_BASE_URL` / `ANTHROPIC_CUSTOM_HEADERS` (read
    by the SDK even with an explicit key)
  - ✅ (block 10, `dee49e4`) F36 (Q8): typed `messages.stream(...)` call (no `dict[str, Any]`), `omit` for
    `system`, `_to_message_params()` converting the neutral messages to
    `MessageParam` and rejecting unknown roles, tests
  - ✅ (block 1, `2928e43`) F40: router tests check the `api_key` passed to `AnthropicClient` (direct key
    over environment, environment key used). **F60 (🟠, first)**: the router
    `strip()`s the key and raises `LLMConfigError` (naming no value) when it is
    empty or contains whitespace / control characters — today such a key leaks in
    clear text through the exception chain; tests (`"sk-x\n"` → stripped,
    `"  "` direct or from the environment → `LLMConfigError`)

  From the 4.5 spec review (`docs/reviews/2026-10-29-foundations-spec-compliance.md`):
  - ✅ (block 11) F49 (with F35, Q7 scope extended): ARCHITECTURE §3 "rendered with the agent's
    fields" fixed (fixed system prompts + agent context in a message); **amend** ADR
    0010 accordingly
  - ✅ (block 11) F57 (with F21 / F7): ARCHITECTURE §3 `Message` sketch — `"generator"` sentinel,
    no `"system"`
  - ✅ (block 10, `6ed84a3`) F51: test asserting the truncation WARNING (model,
    `stop_reason`, tokens, no content)
  - ✅ F52: `llm/types.py`, `llm/errors.py`, `router/router.py` module docstrings name
    their entry points; `router.py` says who builds the router — `router.py` ✅
    (block 1, `2928e43`); `llm/` ✅ (block 10, `c3d11f2`)
  - ✅ F53, F54, F55: docstrings fixed — skills also created by team setup /
    reconfiguration (`agents/models.py`); org generation sets `PAUSED` at creation
    (`AgentStatus`); the interview also updates a loaded row in place
    (`db/tables.py`) — F55 ✅ (block 6, `6ed7c78`); F53, F54 ✅ (block 7, `eadf81a`)
  - ✅ (block 10, `c3d11f2`) F56: `llm/errors.py` docstring — retry loops cover invalid output (JSON, schema,
    structure), never LLM errors (ADR 0012 sentence: step 4b.2)
  - ✅ (block 9, `62adcb9`) F58 (with F33 / F44): `_parse_frontmatter` docstring matches the rewritten parser
    (empty frontmatter block)
  - ✅ (block 4, `dac9168`) F59 (with F14): `_async_url` — remove the redundant `"aiosqlite" not in raw`
    clause; test with a path containing "aiosqlite"

  From the 4.6 code review (`docs/reviews/2026-10-29-foundations-code-review.md`);
  F60, F61, F63, F66, F67, F68, F70, F71, F72 are folded into the items above:
  - ✅ (block 8, `0737b88`; every domain model, decision F) F62: `hide_input_in_errors=True`
    on the models carrying user content
    (`BusinessContext`, `Message`, `Memory`, `AgentSpec`, `BlockingQuestion`); test
    that `str(exc)` holds no input value (the `InterviewError` message: step 6.3)
  - ✅ (block 2, `4eb0d2a`) F65 (with F2): effort tests parametrized with `get_args(Effort)` and typed
    `Effort` (the `# type: ignore` goes); rename
    `test_complete_sends_no_sampling_prefill_or_tool_parameters` (no prefill check)

### Step 4b — Structured outputs

Branch: `feat/structured-outputs` — before steps 6, 7, 8, which adopt it

- [x] 4b.1 (✅ 2026-11-30, see Last session) Design a provider-neutral method
  (Pydantic model in → validated instance out); check in their docs only that OpenAI
  and Gemini offer an equivalent; check compatibility with adaptive thinking and the
  JSON Schema features supported — including the `Field` constraints added to
  `AgentSpec` in step 4.7 (`ge` / `le`, `pattern`): which keywords the provider
  accepts, and what the SDK does with unsupported ones (checked in its sources).
  Anthropic checked in step 4.7 (block 7): `anthropic` 2.1.0 drops `pattern`,
  `minimum`, `maximum` from the strict schema and appends them to the field
  description (`lib/_parse/_transform.py`), so Pydantic stays the validator; OpenAI
  and Gemini not checked (checked in 4b.1, docs only)
- [x] 4b.2 (✅ block 4, `38250ae`) **Amend** ADR 0012 (the neutral contract gains a
  method); the same amendment corrects §4 "their retry loops only catch
  `JSONDecodeError`" — org generation also retries on schema / structure errors, LLM
  errors are still never retried (step 4.5, F56); and §1 states that `complete()`
  raises `ValueError` for a message role other than `user` / `assistant`, before any
  request (step 4.7, block 10)
- [x] 4b.3 TDD: Anthropic implementation (`output_config.format` /
  `messages.parse()`), same `stop_reason` handling and typed errors as `complete()`;
  same typed SDK call (no `dict[str, Any]`) and transport-level tests as `complete()`
  after step 4.7 (F36, F37)
  - ✅ (block 1, `fdea89a`) `LLMOutputValidationError`
  - ✅ (block 2a, `9adfa03`) `_request()` shared by the public methods
  - ✅ (block 2b, `bbe5e46`) `complete_structured()`, 9 transport tests, real API
    probes (thinking + structured output checked)
  - ✅ (block 3, `a0bf0b3`) `VisualCharacter`: the visual characters as a JSON Schema
    enum (decision C)
- [x] 4b.4 Docs (ARCHITECTURE §2) + code review, fixes. Callers adopt it in 6.3, 7.3
  and 8.5b
  - ✅ (block 4, `b715312`, `5bd56dc`) ARCHITECTURE §2 and §3, module docstrings
  - ✅ (block 5, `3d59ef9`, `7f5980f`, `c6fcc48`) code review (F73–F78), fixes F73,
    F74, F76

### Step 5 — Task entity (per-agent task queue) + routing inputs

Branch: `feat/task-entity` — full `/feature` workflow

- [x] 5.1 (✅ 2026-12-01, see Last session) Brainstorming: lifecycle and statuses,
  priority and reordering (VISION §3.3), requester, links to `AgentState`
  (`current_task_summary` → `current_task_id`?), `BlockingQuestion`, `Deliverable`,
  `Project` (v0.2), retrieval queries
- [x] 5.1b (✅ 2026-12-01, ADRs 0014 and 0015) Routing inputs (consumed by the router
  in step 10):
  - task complexity as a routing input (`RouterRequest.complexity`), carried by `Task`
  - per-agent reasoning tier in `AgentSpec` (VISION §1.2 "complexity threshold"):
    abstract and provider-neutral (never a model ID), set by the Generator from the
    agent's role and responsibilities — not from its hierarchy level — and adjustable
    in team setup (non-structural field, ADR 0009). Produced in step 7, adjustable in
    step 8. ADR to decide (model selection by agent tier and task complexity)
  - schema migration strategy, decided before 5.4 (the first column change on an
    existing table — `create_all` never alters a table, so an existing
    `adjents.db` would fail with "no such column"): (a) drop and recreate,
    documented; (b) Alembic (new dependency); (c) hand-written migrations. Initial
    inclination: (a) for v0.1, (b) before the first release to real users. ADR to
    write (step 4.2 walkthrough, F22 / Q6)
- [x] 5.2 (✅ `8c8ad69`; ADR 0004 amended, `011fd28`) ADR 0011
- [x] 5.3 (✅ `5e8fb4a`, `004186d`) Feature Brief + Implementation Plan
- [x] 5.4 (✅ blocks 1 `4fc8dc5`, 2a `2ab8cf3`, 2b `adc60be`, 3 `cac0a37`, 4
  `50f6b9a`) TDD (plan blocks 1–4): `Task` Pydantic model + SQLModel table + convert
  functions + tests; `AgentSpec` reasoning-tier field (step 5.1b) + table column +
  convert functions + tests; task links, `AgentState` without task field, schema
  version guard (ADR 0014)
- [x] 5.5 (✅ `21f8133`, `2978bca`) Update ARCHITECTURE §3, §5 (agent loop step 4)
  and §8 (router inputs); §1 and README trees (`tasks/`); §6 `agent_state` task title
- [x] 5.6 (✅ spec review `3447edf`, code review `4d1c95c`) Spec review + code
  review, fixes

### Step 6 — Walkthrough: Generator Agent interview

Branch: `refactor/walkthrough-interview`

- [x] 6.1 (✅ blocks 6.1.1–6.1.4, `14a76b1`, `c8f16a5`, `61a2e5d`, `fd9722a`)
  Walkthrough: `test_generator_interview.py` → `generator/interview.py` →
  `prompts/generator/interview.md` + `extract_business_context.md` → run
  `smoke_generator_interview.py --llm-debug` — findings F79–F104 (notes:
  `docs/walkthroughs/step-6-interview.md`)
- [x] 6.2 (✅ blocks 6.2.1–6.2.4, `b233200`, `67715ed`, `1c086ca`, `79ea9eb`, `9786e63`)
  Tech debt: `resume()` N sequential SELECTs → single `WHERE id IN (...)`
  query (TDD, test asserting the query count). The `message_ids` read-modify-write
  in the same code stays out of scope (Technical debt, MessageDispatcher — F30), but
  `_persist_messages` stops serializing `message_ids` itself
  (`row.message_ids = json.dumps(...)`, `interview.py:197`) and goes through
  `db/convert` (ADR 0002: JSON only in `db/` — step 4.5, F48)
  - Decided on 2026-12-03 (6.2-A, 6.2-B): an id without a row raises
    `ConversationCorruptedError`; `ConversationNotFoundError` moves here from 6.3;
    `merge(conversation_to_table(...))` with the returned row kept by the instance
- [x] 6.2b (✅ blocks 6.2b.1–6.2b.3, `404a9d4`, `2852dc7`, `7220aca`)
  Partial state: `reply()` persists the user message before the LLM call, so a
  failed call (network, refusal, truncation) leaves the stored conversation ending with
  an unanswered user message — decide the fix (TDD)
  - Decided on 2026-12-03 (6.2b-C): atomic turn (user message and reply committed
    together after success); the extraction inside the closing turn's commit;
    `InterviewCompletedError` after the conclusion; completion restored from the
    `business_contexts` row
- [x] 6.3 (✅ blocks 6.3.0–6.3.8) Prompt audit for Claude 5.5 (patterns written for
  4.x models — e.g.
  `/claude-api prompt-audit`); adopt structured outputs (step 4b) for interview turns
  and `BusinessContext` extraction; unknown keys in the extraction JSON are dropped
  silently (`BusinessContext(**data)` with Pydantic's default `extra="ignore"`) —
  decide: forbid, log, or accept (step 4.1 walkthrough). From the step 4.6 code
  review: the `InterviewError` raised on a `ValidationError` embeds `str(exc)`, i.e.
  LLM-extracted business data (`interview.py:226-229`, F62 — counters, never content);
  a non-object extraction JSON (`[]`, `"text"`) raises `TypeError` / `AttributeError`
  on `data.pop` instead of `InterviewError` (`interview.py:211-218`, checked;
  probably moot with structured outputs). Since step 4.7 (block 7), an off-format
  `work_hours` in the extraction JSON (shared `WorkHours` type) raises
  `InterviewError` at the end of the interview — decide: retry, or `null` with a
  warning. From step 4b: the extraction needs an output model distinct from
  `BusinessContext` (`id`, `conversation_id`, `created_at` are not the LLM's to
  produce); output models declare every field required, without default (`default`
  leaves `required` and goes into the description; OpenAI strict mode requires every
  field); an output model's docstring and `Field` descriptions reach the LLM through
  the schema — decide how that fits "no prompt strings in Python source" (first
  adopter: the rule then applies to 7.3 and 8.5b). An unsendable output type fails
  with the SDK's generic `ValueError` ("Schema must have a 'type'…"), naming neither
  field nor type — accepted in the step 4b code review (F78), revisit if it hits
  - Decided on 2026-12-03 (walkthrough, "Decisions"): D1–D7 and F92 settle every
    question above. Findings to fix in 6.2: F80, F81, F84, F90, F98; in 6.2b: F85,
    F86; in 6.3: F79, F82, F83, F87, F88, F89, F91, F92, F93–F97, F99, F100,
    F102–F104 (F101 to decide). Second paid smoke run after 6.3
  - Decided on 2026-12-03 (part 2): F101 → smoke scenarios (e.g. `alex`, `fr`,
    `noname`, `closing-no`) with automatic checks, played in the second paid run;
    `UNIQUE` on `business_contexts.conversation_id` with the F92 schema bump (6.2b-C2)
  - From 6.2b (2026-12-08): handle a failing commit (`rollback()`; memory already
    updated only after the commit) with a test made possible by the `UNIQUE`
    constraint; decide the split of `interview.py` (316 lines, 300 = review trigger)
  - Plan validated on 2026-12-08: blocks 6.3.0 (audit and decisions) to 6.3.8 (paid
    run), see Last session "Step 6.3 plan"
  - 6.3.0 done on 2026-12-08: audit and decisions F93–F97, F102–F106, item key,
    split S, failed-commit error E (walkthrough, section "6.3.0")
  - 6.3.1 done on 2026-12-08 (`4042ec6`): D1 rule in `.claude/CLAUDE.md` and
    ARCHITECTURE §3 / §9 / §12, F107 fixed. Routed to 6.3.4: the `BusinessContext`
    text of ARCHITECTURE §3 (D2 inheritance) and a D6 (`extra="forbid"`) bullet in
    §3 "LLM output types"
  - 6.3.2 done on 2026-12-08 (`f21b4c4`, `4768a68`): `UNIQUE` on
    `business_contexts.conversation_id`, `SCHEMA_VERSION` 2; `user_availability`
    rename (F92); F108 fixed
  - 6.3.3 done on 2026-12-08 (`d5d37a8`, `00367a1`): `hide_parameters=True` (F105);
    a failed turn write rolled back, `InterviewCompletedError` when another instance
    concluded first (E); F109 fixed
  - 6.3.4 done on 2026-12-08 (`cfb73f1`): `MandatoryItem`, `InterviewTurn`,
    `BusinessContextExtraction`, `BusinessContext` inheriting it, `extra="forbid"`;
    F89 fixed by the type
  - 6.3.5 done on 2026-12-08 (`742edf5`, `ab63128`, `46f3be5`, `a49efea`, `b0bff60`):
    `llm/retry.py` helper, `InterviewNotStartedError`, turns and extraction on
    structured outputs, ADR 0012 amended; F79, F82, F83, F87, F88, F91 fixed
  - 6.3.6 done on 2026-12-09 (`ab703db`, `799609b`): both interview prompts
    rewritten (`version: 2`) along the 6.3.0 decisions, H2 and H12; F110 fixed (the
    kickoff read from the prompt is tested)
  - 6.3.7 done on 2026-12-09 (`8f43524`, `fd32997`): emoji no longer banned in the
    `message` description (F111); smoke scenarios `alex`, `fr`, `noname`,
    `closing-no` with automatic checks, `resume()` exercised; F99, F100, F101 fixed
  - 6.3.8 done on 2026-12-09 (`47e761c`, `a009bfc`, `98b01ca`, `5d10aec`): second
    paid run, ≈ $2.77, every scenario passing in the end; F112–F115 fixed, interview
    prompt v4
- [x] 6.4 (✅ blocks 6.4.1–6.4.4, `c6a4730`, `f2278d1`, `4e86608`, `ee9c359`)
  Docstrings + comments
  - From 6.3.5: `interview.py` is at 319 lines (300 = review trigger, ≈ 360 expected
    with the docstrings): check that it still holds one responsibility
  - Done on 2026-12-09: `interview.py` 457 lines, one responsibility, kept whole
    (Q3); F116–F118 fixed; F119, F120 routed to 6.5
- [x] 6.5 (✅ blocks 6.5.1–6.5.4, `907ca71` to `3aec326`) Spec review (against the
  2026-05-20 Feature Brief; LLM calls against ADR 0012) + code review, fixes
  - From 6.3.6 (F110): `start()` falls back to `"Hello."` when the prompt has no
    `kickoff_message`, prompt text in Python → make the key required
  - From 6.4 (F119): a second `start()` on a used instance keeps the earlier
    messages in memory → refuse it or start from an empty state (TDD)
  - From 6.4 (F120): `resume()` sets the conversation and the completion before
    converting the rows → set the state once every row is converted (TDD)
  - Done on 2026-12-09: both reviews (F121–F137); F110, F119–F122, F124–F129, F131,
    F134, F136 and F137's `Raises:` line fixed; the rest routed to 10.1, 10.2 and
    Technical debt

### Interlude — Project tracking files

Branch: `docs/project-tracking`, created after the step 6 merge (decided 2026-12-08).
Moves are verbatim and checked (no line lost); every status is verified against the
session notes and the code, never assumed.

- [ ] I.1 Design the two registers: exact columns, status vocabulary (open / fixed
  `<sha>` / routed to a step / routed TD-nn / accepted), severity scale, native ids
  qualified by their source (e.g. the team setup code review's B1, step 5's C3)
- [ ] I.2 `PROJECT_STATE.md` keeps Milestone, Environment, the current step's Last
  session, Next steps (remaining steps in full, one line per finished step with a
  link) and pointers; past Last sessions and finished checklists move to
  `docs/history/sessions.md`; the Decisions log moves to `docs/decisions/log.md`
- [ ] I.3 `docs/findings.md`: every finding of the walkthroughs and reviews (id,
  source, short summary, severity, target, status)
- [ ] I.4 `docs/tech-debt.md`: the Technical debt entries as TD-nn rows (item,
  severity, target, trigger, source finding, status); findings routed to debt get
  their TD id
- [ ] I.5 Write the rules in the `PROJECT_STATE.md` header and `.claude/CLAUDE.md`: at
  a step's merge its Last session moves to the history and its Next steps entry
  shrinks to one line; every `docs(state)` commit updates the registers' statuses; a
  step or feature plan starts by pulling what is routed to it; extending the plan
  beyond step 10 orders the features (which schedules the debt routed to them)
- [ ] I.6 PR

### Step 7 — Walkthrough: Generator Agent org generation

Branch: `refactor/walkthrough-org-generation`

- [ ] 7.1 Walkthrough: `test_generator_org_generation.py` →
  `generator/org_generation.py` → `prompts/generator/org_generation.md` → run
  `smoke_generator_org.py --llm-debug`
- [ ] 7.2 Split `org_generation.py` (442 lines) into a package by responsibility
  (draft: `models.py`, `validation.py`, `parsing.py`, `generator.py`); split the test
  file accordingly (one test file per module); `_validate_structure` returns all
  violations, not only the first (fewer paid retries); use the `AgentSpec` reference
  constants from `agents/models.py` (step 4.7, Q1) instead of local literals. In the
  split test files, type the `async_session` fixture parameter as `AsyncSession`
  instead of `object` + `session = async_session` + `assert isinstance(...)` (13
  tests; seen in step 4.7, block 2). Since step 4.7 (block 7), `AgentSpec` rejects a
  negative `level` and an invalid `work_hours`, which `_validate_structure` does not
  check: such output leaves `generate()` as a raw `ValidationError` after the paid
  call, without retry → validate through the domain model inside the retry loop
  (errors fed back to the LLM, `OrgGenerationError` last); remove the
  `VALID_VISUAL_CHARACTERS` guard test in `test_models_agents.py`
- [ ] 7.3 Prompt audit for Claude 5.5 (e.g. `/claude-api prompt-audit`); adopt
  structured outputs (step 4b); the
  Generator assigns each agent's reasoning tier (step 5.1b) — prompt + validation,
  replacing the interim `"medium"` that org generation sets since step 5 (ADR 0015).
  Decide whether the larger orgs generated by Opus 5.5 are desirable (Sophie: 29
  agents / 18 N-2 / 88 skills vs 13 / 2 / 36 on Opus 4.7 — see step 3 smoke tests).
  From step 4b: the SDK drops a `description` placed next to a `$ref` (a described
  nested model, e.g. the agents of the org); use the `VisualCharacter` alias; same
  output-model rules as 6.3. From step 6 (decisions D1, D5, F92, F102): field
  meanings in the output types, task text in the prompt (ARCHITECTURE §3 "LLM output
  types"); correction strings (`org_generation.py:390, 401, 414`) move to a prompt
  file; agents default to `work_hours = null` unless their role or a constraint the
  user stated justifies a window, the business context's `user_availability` given as
  context; the interview announces no team (6.3.0, F102), so nothing to match; retries
  go through the `llm/` retry-with-feedback helper written in 6.3.5 (6.3.0, S). From
  6.3.6: once agents default to no window, the availability row of `interview.md`
  may say that the agents can work outside the user's hours. From 6.3.8: the
  extraction records tasks in the user's words even beyond v0.1 ("Handle URSSAF
  declarations", while the agents only prepare them): turn such tasks into what
  v0.1 agents can do
- [ ] 7.4 Docstrings + comments
  - From 6.4: the module docstring of `test_generator_org_generation.py` names the
    parts of an earlier plan ("T1: validation + T3: integration")
- [ ] 7.5 Spec review (against the 2026-05-22 Feature Brief; LLM calls against ADR
  0012) + code review, fixes

### Step 8 — Walkthrough: post-generation team setup + code review fixes

Branch: `refactor/walkthrough-team-setup`

- [ ] 8.1 Walkthrough: team setup tests → `generator/team_setup.py`,
  `agents/reconfiguration.py`, `utils/agent_context.py` → prompts `agent/intro.md` +
  `extract_agent_adjustments.md` → run `smoke_team_setup.py --real --llm-debug`.
  Observe how team setup / reconfiguration group messages (no `Conversation` row,
  `metadata["conv_id"]`, step 4.4 walkthrough F45)
- [ ] 8.2 B1 (TDD — failing test first): JSON-serialize `responsibilities` /
  `escalation_rules` in `_apply_agent_updates`. Same root cause: `_apply_agent_updates`
  (both copies) and the state updates `setattr` on SQLModel table rows, which never
  validate — route updates through the `AgentSpec` domain model (constraints from
  step 4.7) before writing the row (step 4.1 walkthrough). Until then, an invalid
  `work_hours` written through `setattr` makes every later `agent_spec_from_table`
  of that agent raise (step 4.7, block 7); test: an invalid `work_hours` update is
  rejected before the write
- [ ] 8.3 B2: split `team_setup.py` (851 lines) into a package; extract the logic
  shared with `reconfiguration.py` (310 lines, past the 300-line review trigger) —
  extraction LLM call + `_apply_agent_updates` + persistence helpers + the duplicated
  effort constants — into one module, removing the ~70 duplicated lines; use the
  `AgentSpec` reference constants from `agents/models.py` (step 4.7, Q1) instead of
  `_INTERVAL_MIN/MAX` and the lazy `VALID_VISUAL_CHARACTERS` import; move the domain
  models `ValidationSession`, `AgentValidationRecord`, `AgentValidationStatus` (now in
  `team_setup.py`) into a models module; split
  `test_team_setup_orchestrator.py` (1,358 lines) accordingly. From the step 4.2
  walkthrough: once the models have moved, `db/convert` no longer imports
  `generator/team_setup.py` → remove the 9 lazy `db.convert` imports (F20); move the
  validation table / conversion tests into the `db/` test files (F24) and the team
  setup fixtures (`stub_prompt_loader`, `mini_org`, `coo_only_org`) out of the global
  `conftest.py` (F27); `stub_prompt_loader` returns a prompt per key (`spec=LoadedPrompt`)
  or the tests assert the requested keys (F31); decide whether to introduce a
  repository layer (ADR 0003 mentions "repository functions"; DB access is scattered
  across 4 orchestrators — ADR candidate, F28)
- [ ] 8.4 Warnings A1–A5 (asserts as flow control, `validate_team` guard, circular
  import risk, misleading resumability, `reply()` before `start()` guard)
- [ ] 8.5 Notes N1–N3: decide together (fix or accept)
- [ ] 8.5b Adopt structured outputs (step 4b) for the adjustments extraction; team
  setup / reconfiguration can adjust the agent's reasoning tier (step 5.1b). From
  step 5: until 8.2, `_apply_agent_updates` writes a `reasoning_tier` returned by the
  extraction unchecked through `setattr`, like every field; the tier is not in the
  agent context message (`utils/agent_context.py`) — add it if it is adjusted in
  conversation. From step 4b: the extraction returns `dict[str, Any]` today, but a
  `dict` field becomes an object without properties (only `{}` fits) and a
  `JsonValue` / `Any` field raises `ValueError` before the request → explicit fields;
  same output-model rules as 6.3; retry through the `llm/` helper of 6.3.5 (decide
  whether to reuse `prompts/generator/output_correction.md` or add one under `agent/`);
  the Python correction strings (`team_setup.py:707`, `reconfiguration.py:134`) move
  to that prompt file (ARCHITECTURE §3 "LLM output types")
- [ ] 8.5c Prompt audit for Claude 5.5 of `agent/intro.md` and
  `extract_agent_adjustments.md` (written for Sonnet 4.6 — e.g.
  `/claude-api prompt-audit`)
- [ ] 8.6 Smoke scripts: move the duplicated helpers (`_hr`, `_load_env`, DB setup…)
  into `scripts/_common.py` (created in step 3); `smoke_team_setup.py` is 635 lines.
  Add a shared handler for SDK transport errors (`anthropic.APIConnectionError`,
  `APIStatusError`) printing a short diagnostic instead of the full traceback, which
  can hold the API key (step 4.6 code review, F60). Add `scripts/` to the mypy
  `--strict` run in Makefile + CI (step 4.7 covers `adjents/` and `tests/` only —
  Q2) and fix what it reports
- [ ] 8.7 Docstrings + comments
  - From 6.4: the `# D3:` comment of `generator/team_setup.py:696` holds a decision
    id, which code never cites
- [ ] 8.8 New code review on the result (LLM calls against ADR 0012), fixes

### Step 9 — Document frontend and tooling

Branch: `docs/frontend-and-tooling`

- [ ] 9.1 Comment config files: `tsconfig.json` (JSONC — every compiler option,
  e.g. `isolatedModules`), `vite.config.ts`, `eslint.config.js`,
  `pnpm-workspace.yaml`, `backend/pyproject.toml`
- [ ] 9.2 `frontend/README.md`: dependency table (`package.json` accepts no comments),
  Python ↔ JS tooling equivalences, directory layout rationale
- [ ] 9.3 ARCHITECTURE §11: data flow `api/ → state/ → views/ + components/ |
  workspace/`, layer-based vs feature-based layout trade-off

### Step 10 — LLM Router

Branch: `feat/llm-router` — full `/feature` workflow

- [ ] 10.1 Brainstorming: routing rules (complexity, `sensitivity=high` → local),
  concurrency, startup staggering (ARCHITECTURE §8). Inputs agreed in step 3:
  - **Per-role provider + model selection** for the Generator and team setup among
    Anthropic / OpenAI / Gemini: where the user chooses (`.env` or settings UI),
    defaults from the configured API keys; run the 3 smoke scripts per provider
    before making a model a default; provider-specific prompt variants only if
    measurements justify them; verify OpenAI / Gemini model IDs and prices then
  - Contradiction to settle: "Ollama valid for fully local setups" (2026-05-20) vs
    "Generator Agent → always cloud" (rule 4)
  - Agent reasoning tier (step 5.1b) + task complexity + sensitivity + local-first →
    model and/or effort; route team setup conversations by the agent's tier. From
    step 5 (ADR 0015): the tier is a floor on the same scale as the complexity;
    also decide the task type input, complexity per call vs per task, and the
    per-agent model preference of VISION §3.6
  - Move `effort` + `max_tokens` from caller constants into the router's per-role
    table; the per-role `get_*_client()` methods become request-based routing
  - Map each provider's effort control, refusal / truncation signals and HTTP errors
    to the neutral contract (`Effort`, `LLMResponseError` family, ADR 0012);
    sampling parameters (e.g. temperature) for non-Anthropic providers. Anthropic:
    an error event in the middle of a stream (e.g. `overloaded_error` after a 200)
    surfaces as a generic `APIStatusError` with `status_code == 200` and is not
    retried by the SDK, while the same error on the initial response is an
    `OverloadedError` retried twice — classify on `body["error"]["type"]`, not on the
    HTTP status (step 4.3 walkthrough, F38, checked against `anthropic` 2.1.0)
  - `LLMOutputValidationError.model` is the model requested, not `message.model` like
    the other errors: equal without fallbacks, decide with the fallback policy (step 4b
    code review, F75)
  - Fallback policy, two distinct cases: refusal fallback (Anthropic server-side
    `fallbacks`, beta `server-side-fallback-2026-07-01`, `"default"` mode, Claude API
    only, refusals only — vs cross-provider fallback via the router) and availability
    fallback (overload, 5xx, rate limits after SDK retries — not covered by
    Anthropic's feature)
  - LLM observability: per-call trace (model, effort, usage, `stop_reason`, thinking
    summary) captured at the router; storage and retention; sensitivity rules; reuse
    for evals and for an agent-reasoning UI. From step 6 (F101): turn the interview
    smoke scenarios into an eval — N runs per scenario and per provider, pass rate
    per check. From step 6 (F106): measure with that eval whether sending the thinking
    blocks back between interview turns improves the interview, at its input-token cost.
    From step 6.5: a scenario with an assumption the user leaves uncorrected (F122),
    and a check that a domain the user keeps is not staffed (F123)
  - Prompt caching (measure `usage.cache_read_input_tokens` with the traces)
  - Input overhead of structured-output schemas (about 208 input tokens for a
    one-field model, one call in the step 4b probes): measure with the traces
  - `model_hint` in prompt frontmatter: consumed by the router, or removed
- [ ] 10.2 OpenAI, Google and Ollama clients implementing the ADR 0012 contract;
  introduce the `LLMClient` protocol (callers stop depending on `AnthropicClient`);
  model choice for each provider. `complete_structured()` (step 4b) for OpenAI and
  Gemini: map the JSON Schema keywords each one enforces (OpenAI strict: `pattern`,
  `minimum` / `maximum` accepted, every field required; Gemini: `pattern` not found
  in its docs — checked in step 4b, docs only). `anthropic_client.py` is at 290
  lines (300 = review trigger): decide its split with the SDK error mapping and the
  protocol (step 4b code review, F77). From step 6 (D1, D6): check that every client
  — Ollama included — shows the schema descriptions to the model (field meanings
  live there); if one does not, its client adds the schema to the prompt; a
  provider that does not enforce `additionalProperties: false` meets
  `extra="forbid"` and the caller's retry. From step 6 (F106): decide whether the
  contract carries thinking blocks back (provider-specific, billed as input); if so,
  every replayed assistant turn must equal the text the API returned, while the
  interview rebuilds its JSON (D4): store the raw output or prove the rebuild identical.
  From step 6.5 (F130): with a provider that does not enforce the schema, an unknown
  key written by the model reaches `LLMOutputValidationError`'s message and the
  WARNING log; put a placeholder there, keep the key in the retry feedback
- [ ] 10.3 Local models: update Ollama; research recent models suited to 24 GB RAM;
  mini benchmark on Adjents tasks (JSON validity, instruction following, tokens/s);
  choose the embedding model for Chroma; remove unused local models
- [ ] 10.4 Feature Brief → Plan → TDD → smoke → spec review → code review → PR

---

## Technical debt

- TypeScript held at 6.0.3: TS 7 (native Go compiler) is blocked by `typescript-eslint`
  (peer range `typescript <6.1.0`; typed linting on TS 7 tracked in
  typescript-eslint#10940). Bump in a dedicated PR once supported → **when available**
- `smoke_generator_interview.py` fails on an incomplete scenario (see Last session
  2026-10-22, step 2) → **step 3.4b**
- Ollama client planned on `httpx` (ADR 0001), while `anthropic` / `openai` moved to
  `httpx2` because `httpx` is described upstream as no longer actively maintained —
  decide `httpx` vs `httpx2` (ADR candidate) → **step 10**
- No `Task` entity despite the per-agent task queue in VISION §3.3 / ARCHITECTURE §5
  → **step 5** (designed in ADR 0011; implementation in progress)
- ARCHITECTURE: "SQLite is the source of truth" is only stated in §11 (Frontend →
  State principle) although it is cross-cutting (§4 message persistence, §5 loop
  restart, ADR 0004) — promote it to a cross-cutting principle (e.g. §3 Persistence
  layer) → **step 9**
- `resume()` in `GeneratorInterview`: N sequential SELECTs (one per message) — acceptable
  for v0.1 short conversations, replace with `WHERE id IN (...)` → **step 6.2** (done:
  one `IN` query reordered by `message_ids`, `1c086ca`)
- Code review findings on team setup (B1, B2, A1–A5, N1–N3) → **step 8**
- VISION §1.2 lists a per-agent *complexity threshold* produced by the Generator; it is
  missing from `AgentSpec` → designed in **step 5.1b** (ADR 0015: `reasoning_tier`, a
  floor), produced by the Generator in **step 7**, adjustable in **step 8**, consumed
  by the router in **step 10**
- `effort` and `max_tokens` live as constants in each caller (interim, step 3) → move
  into the router's per-role table in **step 10**
- `model_hint` in prompt frontmatter is informational only (no code reads it) → the
  router consumes it or it is removed in **step 10**
- SDK HTTP errors (`anthropic.RateLimitError`, `APIStatusError`, …) reach callers
  unchanged — map them to provider-neutral errors (retryable or not) → **step 10**
- JSON outputs rely on prompt instructions + retry loops on invalid JSON → structured
  outputs: provider-neutral method in **step 4b**, adopted in **steps 6, 7, 8**
- No prompt caching: multi-turn conversations resend the system prompt + history at
  full input price on every turn → **step 10** (measured with the per-call traces)
- Multi-turn conversations replay only the text of earlier replies, not their thinking
  blocks (preserved-thinking rules: append-only history, model-bound blocks, billed as
  input) → decided with the **agent loop** design (v0.1, after step 10), together with
  its action mechanism (parsed JSON actions, ARCHITECTURE §5 step 5d, vs internal
  tools — thinking-block replay is mandatory inside a tool-use loop)
- Root `README.md` gives `ollama pull qwen2.5:7b` as the example model while
  `qwen3.5:9b` is installed → **step 10.3** (local model choice)
- The DEBUG usage line logs output tokens only; input / cache tokens are not logged,
  so smoke-test cost is partly estimated → per-call tracing in **step 10**
- `work_hours` in `AgentSpec`: single daily window (`"HH:MM-HH:MM"`) applied uniformly
  every day — no day-of-week granularity, no multi-window support; per-agent independent
  schedules ARE supported (each `AgentSpec` has its own field); day-of-week variation
  (e.g. "Tue nights OK, Thu nights not") is a v0.2 enhancement
- Pause has two representations — `AgentSpec.is_paused` (user-controlled, rule 7) and
  `AgentStatus.PAUSED` in `AgentState` — with no documented invariant; `is_paused`
  changes at runtime but lives in the "write-once" spec (ARCHITECTURE §3) → decided
  with the **agent loop** design (walkthrough finding F6, step 4.1)
- `Message.from_agent` / `to_agent` mix agent IDs and sentinel strings (`"user"`,
  `"generator"`), and so does `Task.requested_by` (`"user"`, ADR 0011); a task has no
  link to the message that created it (`source_message_id`, step 5) → decided with
  the **MessageDispatcher** design (ARCHITECTURE §4)
- `Deliverable.file_path` is meant to be relative to `data/outputs/`, but nothing
  rejects `..` or absolute paths (path traversal once deliverables are written to
  disk) → **Deliverables feature**
- No foreign key in `db/tables.py` and SQLite's `PRAGMA foreign_keys` is off by
  default: orphans and dangling references are accepted (checked). Scope when done:
  plain foreign keys (`agent_states.agent_id`, `parent_id`, `blocking_questions`,
  `deliverables`, `projects`, validation records…), a `connect` listener enabling the
  pragma in the engine factory, sorting agents by level before insert in
  `org_generation` (rows of one table are inserted in `add()` order, so the
  self-referencing `parent_id` fails otherwise — checked), tests. JSON-list references
  (`skill_ids`, `message_ids`…) would need association tables → decided with the
  **FastAPI app / agent loop** (agent deletion, concurrent writers) (walkthrough F16,
  step 4.2 Q4). The same `connect` listener also sets the journal mode (WAL) and an
  explicit `busy_timeout`: with today's file-engine defaults (`journal_mode=delete`,
  `busy_timeout=5000`) a second writer fails with "database is locked" after 5 s
  (checked); test with two sessions on a `tmp_path` file DB. Also decide whether
  orchestrators may hold a write transaction across an LLM `await` (step 4.6 code
  review, F69). The same listeners can give transactional DDL: today the driver
  applies DDL and `PRAGMA` at once, even inside `engine.begin()` (checked, step 5
  block 4), so the schema version guard is not atomic (its order covers it)
- `MemoryTable` (`memories`) is used by nothing and appears in neither ARCHITECTURE §3
  nor §7 (memory lives in Chroma): SQLite source of truth with Chroma as an index, or a
  dead table → **Memory feature** (walkthrough F29)
- Appending a message rewrites the whole `Conversation.message_ids` JSON array
  (read-modify-write, `GeneratorInterview._persist_messages()`), and `Message` has no
  `conversation_id`: with concurrent writers, messages would be lost →
  **MessageDispatcher** design (walkthrough F30; same code as step 6.2). Also (step
  6.5, F132, F133): after another instance concluded, an ordinary turn is accepted
  and drops the closing exchange from `message_ids`; two `reply()` calls in flight
  on one instance are not refused — a guard per conversation, with this design
- No schema migration strategy (`create_all` never alters an existing table) →
  **step 5.1b**: decided in ADR 0014 (drop and recreate behind a schema version
  guard, plan block 4); its exit condition is tracked with the FastAPI app (below)
- No repository layer despite ADR 0003's "repository functions" → **step 8.3**
  (walkthrough F28)
- `make dev` starts `adjents.api.main:app`, which does not exist yet: the backend half
  of `make dev` fails today → **FastAPI app** feature
- `LLMRouter` builds 2 `AsyncAnthropic` clients (2 connection pools) and nothing ever
  closes them → the app builds one router and closes its clients on shutdown
  (lifespan) → **FastAPI app** feature (walkthrough F39)
- Thinking summaries (user business data) are logged as soon as the `adjents` or root
  logger is at DEBUG, not only when `adjents.llm.thinking` is enabled on purpose
  (checked) → the app's logging configuration sets `adjents.llm.thinking` explicitly
  → **FastAPI app** feature (walkthrough F42, ADR 0012 §6)
- No prompt templating once `render()` is removed (step 4.7, Q7): agent context
  reaches the LLM in a message (`_build_agent_context_message`), system prompts are
  fixed. If a prompt ever needs variables, decide the mechanism (`string.Template`
  as candidate — works on every current prompt, checked) → **agent loop** design
- Nothing in the application loads the dotenv file: `LLMRouter` and `db/engine.py`
  read the process environment only, and `LLMConfigError` tells the user to set the
  key "in .env" — only the smoke scripts load it (`_load_env`) → the app loads it at
  startup → **FastAPI app** feature (walkthrough F43)
- Two ways to group messages into a conversation: the interview writes a
  `Conversation` row with ordered `message_ids`; team setup and reconfiguration write
  no `Conversation` row and store the conversation id in `metadata["conv_id"]`
  (`AgentValidationRecord.conversation_ids` references no `conversations` row) →
  observed in **step 8.1**, one conversation model decided with the
  **MessageDispatcher** design, together with F30 (walkthrough F45)
- `PromptLoader` reads prompt files synchronously (`read_text`) on the first `get()`
  of each key, from async callers, because nothing calls `load_all()` — contrary to
  "`async def` for I/O" (CLAUDE.md) and to ARCHITECTURE §9 "loaded at startup" →
  the app calls `load_all()` once at startup (lifespan), so runtime `get()` only hits
  the cache; no async conversion → **FastAPI app** feature (step 4.5 spec review,
  F50)
- `LLMResponseError`, `LLMRefusalError`, `LLMTruncatedError`,
  `LLMOutputValidationError` (step 4b) and `SchemaVersionError` (step 5 block 4)
  cannot be pickled or deep-copied (keyword-only
  constructors; `BaseException.__reduce__` rebuilds from `args` → `TypeError`,
  checked): a process boundary would turn a refusal into
  another error. No such boundary today → add `__reduce__` + a pickle roundtrip test
  per class at the first one (e.g. eval runs, **step 10**) (step 4.6 code review,
  F64)
- The environment template sets `CHROMA_PATH=./data/chroma`, a path relative to the
  working directory — the same trap as `DATABASE_URL` before step 4.7 (F13). No code
  reads `CHROMA_PATH` yet. When the memory layer reads it: default anchored on the
  repository root like `db/engine.py` (`<repo>/data/chroma`), template line
  commented out the same way → **Memory feature** (step 4.7, block 4)
- Domain datetimes must be timezone-aware (`AwareDatetime`, step 4.7 block 8) but
  keep the offset they are given (`+02:00` is not converted to UTC). Dates are
  stored as ISO strings, which sort correctly only if every value is UTC in the same
  format; every writer uses UTC today and no query orders by a date → normalize to
  UTC (shared type with an `AfterValidator`) or sort on parsed values at the first
  `ORDER BY` on a date column, or with the **FastAPI app** (client-supplied dates)
- The SDK reads `ANTHROPIC_BASE_URL` and `ANTHROPIC_CUSTOM_HEADERS` even when
  `AnthropicClient` passes an explicit key: a custom `Authorization` header silently
  replaces the key validated by `LLMRouter`, and the base URL sends every request,
  key included, to another host (checked, `anthropic` 2.1.0). Legitimate uses exist
  (proxy, gateway) → decide with the app's environment loading (with F43):
  neutralize, allow, or log them at startup → **FastAPI app** feature (step 4.7,
  block 10)
- The GitHub "Dependabot Updates" workflow (security update jobs) fails repeatedly: every
  `npm_and_yarn` job in `/frontend` since 2026-11-10, the `uv` job in `/backend` on
  2026-11-10 and 2026-11-30 (successes on 2026-11-12, 14 and 16). CI and CodeQL stay
  green; cause not investigated (seen 2026-12-01, step 5) → **dedicated `chore/` branch**,
  with the open Dependabot alerts
- The CI workflow (`ci.yml`) runs on `push` and `pull_request` only: if GitHub never
  creates the run for a `push` to `main`, nothing can start it short of a new commit.
  On 2026-12-02 the run for the PR #12 merge started 10 minutes late, during an
  Actions incident → add a `workflow_dispatch` trigger → **dedicated `chore/` branch**
- Task queue behavior decided in ADR 0011 and not built in step 5: picking the next
  eligible task (close deadline first, threshold to set), switching (`SUSPENDED`),
  rank renumbering, sleeping until the next wake-up or `not_before`, telling a
  requester about a failed prerequisite, how an objection reaches the user, creating
  tasks from messages, at most one `IN_PROGRESS` task per agent, the eligibility
  query (priority stored as text; dates sorted in SQL need UTC normalization),
  recurring tasks, redoing a finished task (a new task: terminal statuses allow no
  transition, step 5 block 1), `AgentStatus.WAITING_FOR_HUMAN` (documented as
  "Blocked on a `BlockingQuestion`", while a question blocks the task: give it another
  meaning or remove it; unused, step 5 block 2a), where `BlockingQuestion` lives
  (`agents/models.py` is at the 300-line trigger, step 5 block 2b) → **agent loop**
  design
- ADR 0014 exit condition: a migration tool (Alembic or hand-written, keyed by
  `user_version`) before the first database worth keeping, at the latest when
  onboarding is usable end to end; the `agent_state` WebSocket message reads the title
  of the agent's `IN_PROGRESS` task (`AgentState` has no task field, ADR 0011);
  `PRAGMA application_id` to identify an Adjents file exactly (the guard only
  refuses a database holding no Adjents table; step 5 code review, C3) →
  **FastAPI app** feature
- `_database_file()` (`db/engine.py`) treats every `file:` URI as in-memory: a
  `file:` URI pointing at a file on disk gets no parent directory, and errors name
  it as given (pre-existing; step 5 code review) → **FastAPI app** feature, with the
  engine factory
- The user's availability (`BusinessContext.user_availability` from step 6.3) is read
  by no agent: agents could time blocking questions, approvals and deliverables on it
  (and v0.2 meeting slots); decide how they learn it (global knowledge base, agent
  context message, a user profile read by the loop) → **agent loop / Memory feature**
  (step 6, F92). With it, its shape: one `WorkHours` window today, days and other
  windows in `additional_context` (step 6.3.0, F97); a structured form (days and
  windows) once a consumer computes on it
- `GeneratorInterview` can be used before `start()` / `resume()`
  (`InterviewNotStartedError` from step 6.3): an async factory
  (`await GeneratorInterview.start(...)` returning a ready instance) would make that
  impossible by design, at the cost of a larger API change → **FastAPI app** feature,
  with the onboarding route (step 6, D7)
- Onboarding route and interview: a failed turn stores nothing (step 6.2b), so the UI
  must keep the user's text for a retry; `resume()` returns nothing, so the route needs
  a way to learn whether the interview is finished and to get its `BusinessContext`;
  the route knows the interface language: pass it to `start()` so the opening turn is
  in the user's language (today it is English, step 6.3.0, F94); `reply()` sends an
  empty or blank text as is, so the route's input validation refuses it (step 6.5,
  F137) → **FastAPI app** feature, with the onboarding route (step 6, 6.2b-C)
- Extraction transcript and real-world execution: a user message can forge `Agent:`
  blocks in the transcript the extraction reads (plain `User:` / `Agent:` prefixes);
  low risk while the user is its only author and nothing is executed. Before
  real-world execution: speaker boundaries the user cannot forge, an autonomy
  setting the user confirms (not the `autonomy_preference` free text), and the
  extracted fields pasted into the org generation prompt → **v0.2 real-world
  execution** (step 6.5, F135)

---

## Decisions log

Full ADRs in `docs/decisions/`. Summary:

| Date | Decision | Rationale |
| --- | --- | --- |
| 2026-05-18 | No AI framework (LangChain, LangGraph, etc.) | Custom loop + message bus; official SDKs only |
| 2026-05-18 | PixiJS from v0.1 | Avoids full rewrite when adding animations in v0.3 |
| 2026-05-18 | WebSockets for real-time | Bidirectional needed; SSE is unidirectional |
| 2026-05-18 | asyncio tasks for scheduler | APScheduler/Celery overkill for local single-user app |
| 2026-05-18 | Generator Agent ≠ COO | Different lifecycle and LLM quality requirements |
| 2026-05-18 | Hierarchy depth = `int`, no cap | Complex businesses may need N-3 or deeper |
| 2026-05-18 | MCP for integrations (to validate at v0.2 start) | Reuse open ecosystem rather than custom connectors |
| 2026-05-18 | Projects feature deferred to v0.2 | v0.1 focuses on core autonomous loop |
| 2026-05-20 | Pydantic domain models ≠ SQLModel tables (ADR 0002) | Persistence concerns isolated in `db/`; FastAPI contract stays clean |
| 2026-05-20 | Async SQLite sessions via aiosqlite (ADR 0003) | asyncio-first app; sync sessions would block the event loop |
| 2026-05-20 | BlockingQuestion as first-class persisted entity (ADR 0004) | Schema complet dès le début; shape connue via le protocole WebSocket |
| 2026-05-22 | Post-gen team setup: agents start `is_paused=True`; N-1 agents (not Generator Agent) introduce themselves (ADR 0006) | Builds trust; N-1 has domain context; establishes operational relationship |
| 2026-05-22 | Org restructuring deferred to v0.2 — Generator Agent orchestrates, consults N-1/N-2 (ADR 0005) | Memory preservation; agent domain knowledge improves proposals |
| 2026-05-22 | Micro-adjustments via parent agent (v0.2) — N+1 owns team config for small changes (ADR 0005) | Distinct from restructuring; avoids Generator Agent overkill |
| 2026-05-22 | Org generation: single LLM call (global coherence); `AgentState` created in `generate()`; `visual_character` from predefined list | Coherence over speed; no orphan invariant; PixiJS sprite safety |
| 2026-05-25 | `AnthropicClient` streams unconditionally via `messages.stream()` (ADR 0007) | SDK raises `ValueError` for `messages.create()` with `max_tokens > 8192` on Opus 4+ (rationale corrected 2026-10-22: the SDK's expected-duration check, > ~21,333 `max_tokens` on every model — ADR 0007 amendment) |
| 2026-05-25 | N-1 leaf nodes valid; N-2 count driven by context, not enforced; skills no upper cap | Initial org is a first draft — N-1 setup conversations refine scope and spawn specialists (ADR 0006) |
| 2026-05-25 | `generate()` accepts optional `on_agent_ready` callback for progress reporting | Pattern for future WebSocket streaming of org generation progress to the frontend |
| 2026-05-27 | Natural conversation + single extraction call at validation time (ADR 0008) | Avoids per-turn JSON fragility; one clean extraction when the user is satisfied |
| 2026-05-27 | Direct reconfiguration v0.1; parent-mediated governance for `work_hours`/`responsibilities`/`role_description` in v0.2 (ADR 0009) | Skills are descriptive only in v0.1 (no execution barrier); governance deferred until agents are autonomous |
| 2026-05-28 | `_apply_agent_updates` + `_call_extraction_llm` duplicated between `TeamSetupOrchestrator` and `AgentReconfiguration` | Avoids cross-direction `generator/ → agents/` dependency at v0.1 scale; accepted per ADR 0008 |
| 2026-05-28 | `sqlmodel.select` required (not `sqlalchemy.select`) for typed SQLModel `exec()` results | `sqlalchemy.select` returns `Row` tuples; `sqlmodel.select` returns scalar model instances |
| 2026-10-16 | One branch open at a time; every merge through a GitHub PR (merge commit) | No parallel branches ⇒ no merge conflicts; PR history doubles as portfolio evidence |
| 2026-10-16 | File size rule: source 300 lines = review trigger, 500 = hard limit (docstrings included); one test file per source module | Line count is a proxy for single responsibility; must not push towards stripping documentation |
| 2026-10-16 | `Task` becomes a first-class persisted entity (ADR 0011 in step 5) | Task lifecycle (status, priority, requester, links) does not belong in the hot, frequently broadcast `AgentState` record |
| 2026-10-16 | `uv run` is the only way to run Python tools; IDE venv auto-activation disabled | A stale activated venv broke the environment after the project move |
| 2026-10-22 | Agents are data, not code — recorded retroactively (ADR 0010) | Agents are invented by an LLM at runtime: no class can pre-exist them, and executing generated code is a major security risk |
| 2026-10-22 | `pyproject.toml`: `>=` lower bounds only, no upper bounds | Adjents is an application: `uv.lock` pins exact versions; majors only arrive through a deliberate `uv lock --upgrade` checked by CI |
| 2026-10-22 | `anthropic` 2.1.0 adopted in step 2 (not 1.17) | No code change needed; avoids a second SDK migration in step 3; validated by smoke tests on Opus 4.7 / Sonnet 4.6 |
| 2026-10-22 | pnpm pinned via `packageManager` (12.15.0); pnpm's default `minimumReleaseAge` (1 day) kept; no `exclude-newer` cooldown on uv for now | Same pnpm locally and in CI; supply-chain delay on npm without extra config |
| 2026-10-22 | Python stays 3.13; CI frontend job moves to Node 24 (active LTS) | 3.13 supported until 2029, 3.14+ to be checked against chromadb/onnxruntime wheels when Chroma is used; Node 24 matches local and vitest 5 |
| 2026-10-22 | TypeScript stays 6.0.3 | TS 7 blocked by typescript-eslint; same language semantics, speed gain negligible at this size |
| 2026-10-22 | Generator (interview, extraction, org) → `claude-opus-5-5`; team setup → `claude-sonnet-5-5`, as the Anthropic defaults; both roles become selectable among Anthropic / OpenAI / Gemini in step 10 | Frontier quality for the one-shot Generator, lower cost for multi-turn team setup; VISION §3.6 / §4.1 already require the three cloud providers |
| 2026-10-22 | `complete()` stays provider-neutral; `LLMClient` protocol deferred to step 10 (ADR 0012) | No Anthropic-specific semantics in the caller contract; an interface with a single implementation would be designed blind |
| 2026-10-22 | `Effort` type (`low` / `medium` / `high`), required on every call, no client default; Opus: interview + extraction `medium`, org generation `high`; Sonnet: conversations + extraction `medium` (no `low`) (ADR 0012) | The API default silently changed (`high` on Opus 4.7 → `medium` on Opus 5.5); a client default would recreate the same trap |
| 2026-10-22 | `max_tokens`: default 16000, org generation 64000 (ADR 0012) | Thinking now counts toward the cap; the cap is a cost / latency guardrail, not a cost (billed on actual tokens, no OTPM impact) |
| 2026-10-22 | `LLMResponseError` / `LLMRefusalError` / `LLMTruncatedError` in `adjents/llm/errors.py`; `stop_reason` checked before reading text; no retry and no wrapping in callers (ADR 0012) | A refusal or truncation is not transient; one mapping point in the future API layer; truncated / partial output is never returned |
| 2026-10-22 | Anthropic server-side fallbacks not enabled; refusals surface as `LLMRefusalError`; fallback policy decided in step 10 (ADR 0012) | Fallback is a model choice (rule 4); beta, refusal-only, Claude API only; deliberate deviation from the SDK guide's "opt in from day one" |
| 2026-10-22 | Model IDs only in `router/router.py`; team setup client from `LLMRouter.get_team_setup_client()` (ADR 0008 amendment) | Callers and scripts ask the router instead of choosing a model (rule 4); same shape step 10 generalizes |
| 2026-10-22 | Explicit `thinking: {type: "adaptive", display: "summarized"}` inside `AnthropicClient`; summaries only in a DEBUG logger `adjents.llm.thinking` (ADR 0012) | Behavior independent of per-model defaults; reasoning visible for debugging without changing the `complete()` contract; tracing designed in step 10 |
| 2026-10-22 | Per-agent reasoning tier set by role, not hierarchy level; designed in step 5 (extended), not step 4 | A specialized N-2 may need more reasoning than its parent; step 4 is a walkthrough, and the field needs its producer (step 7) and consumer (step 10) in view |
| 2026-10-22 | Structured outputs: neutral method in a dedicated step 4b (`feat/structured-outputs`, ADR 0012 amendment), adopted in steps 6, 7, 8 | Removes JSON retry loops without reopening callers after their walkthroughs; a new capability does not belong in a walkthrough (`refactor/`) branch |
| 2026-10-22 | Plan amended after step 3: step 4 walkthrough covers `llm/types.py` / `llm/errors.py` and reviews the LLM layer against ADRs 0007 / 0012; step 5 also adds the `AgentSpec` reasoning tier; prompt audit added for team setup (8.5c); `LLMClient` protocol in 10.2 | Keep the plan consistent with the step 3 changes; the team setup prompts were written for Sonnet 4.6 like the Generator ones |
| 2026-10-22 | LLM call contract = ADR 0012 (0011 stays reserved for `Task`) | ADR numbers are stable identifiers; a temporary gap is harmless |
| 2026-10-22 | Smoke scripts get `--llm-debug`; `scripts/_common.py` created in step 3 (ahead of step 8.6) | One shared logging setup instead of three copies; real usage figures to calibrate `max_tokens` |
| 2026-10-23 | `AgentSpec` invariants (`visual_character` set, interval range, `level ≥ 0`, `work_hours` format) move into the model with reference constants in `agents/models.py` (step 4.7); callers rewired in steps 7.2 and 8.3, keeping their own policy (reject vs clamp) | "What is valid data" is independent of how the LLM produces JSON (step 4b) and applies to every writer; today the rules are duplicated in 3 places with diverging policies |
| 2026-10-23 | mypy `--strict` also checks `tests/` (Makefile + CI); the 53 existing errors are fixed in step 4.7, including the tests of steps 7 and 8 | The tests' `# type: ignore` comments showed the intent, but nothing checked them; mechanical fixes, no logic change |
| 2026-10-23 | Walkthrough notes (explanations, Q&A, findings, decisions) in `docs/walkthroughs/`, one file per walkthrough step | Survives `/clear`; keeps PROJECT_STATE short; separate from the subagent reports in `docs/reviews/` |
| 2026-10-23 | Foreign keys + `PRAGMA foreign_keys=ON` postponed to Technical debt, decided with the FastAPI app / agent loop | No orphan is possible today outside a bug (sequential writers, only skills are deleted); enabling them also requires sorting agents by level before insert in org generation — a behavior change that does not belong in a walkthrough |
| 2026-10-23 | `db/convert.py` split into a `db/convert/` package per domain in step 4.7 (option b) | Explicit, `mypy --strict`-friendly mapping kept; files well under 300 lines; `Task` (step 5) gets its own module. Rejected: documented exception (a), generic field-list-driven converter (c: less code, but hard to type) |
| 2026-10-23 | Schema migration strategy decided in step 5.1b with an ADR, before the first column change (5.4); ARCHITECTURE §1 "migrations (via SQLModel)" removed in step 4.7 | `create_all` only creates missing tables, so an existing `adjents.db` fails with "no such column" after a column is added (checked); no database exists on disk yet, so nothing breaks before step 5 |
| 2026-10-23 | `LoadedPrompt.render()` removed in step 4.7; system prompts stay fixed and agent context goes in a message; templating, if ever needed, decided with the agent loop | `render()` fails on the prompts' own JSON braces (3 of 5 production prompts) and has no caller; the context-message pattern already exists and keeps one shared system-prompt prefix for prompt caching. Rejected: `string.Template` now (API without consumer), escaping braces (fragile hand-edited prompts), documented status quo (keeps a trap) |
| 2026-10-23 | `AnthropicClient` calls the SDK with typed arguments (no `dict[str, Any]`) and converts the neutral messages to `MessageParam`, in step 4.7 after transport-level tests (not deferred to step 10.2) | mypy then rejects a misspelled parameter value before a paid call; protects steps 4b, 6, 7, 8, which touch these calls; step 10.2 only changes the conversion's input type |
| 2026-10-29 | 4.4 docstrings for code that 4.7 removes or restructures: `render()` one factual line; `db/convert.py` module docstring only; `db/engine.py` documented as is, factually; untyped SDK call left uncommented | Describe what exists at the level a reader needs today; 24 full docstrings would push `convert.py` past the 500-line hard limit before its split; omitting load-bearing facts would make docstrings incomplete for 4.5 |
| 2026-10-29 | Model fields documented in a Google `Attributes:` section, inline field comments moved into it (also for steps 6.4, 7.4, 8.7) | IDE hover shows docstrings, not comments; one source avoids drift; same style as `llm/errors.py` |
| 2026-10-29 | Q7 scope extended (step 4.5, F49): step 4.7 also fixes ARCHITECTURE §3 and amends ADR 0010 ("prompts rendered with the agent's fields" → fixed system prompts + agent context in a message) | Otherwise the same inaccurate statement survives in two places once §9 is rewritten; ADRs are amended, never rewritten |
| 2026-10-29 | Milestone "Spec Review" set to ⚠️ (4.7) for the models and database rows; the "LLM router" and "LLM clients" rows stay unchanged until those features formally start (step 10), although 4.5 reviewed `router.py` and `anthropic_client.py` | ⚠️ = done with open findings (legend); the LLM rows track features not started yet |
| 2026-10-29 | Q1 scope extended (step 4.6, F72): one shared `WorkHours` type with range checks for `AgentSpec` and `BusinessContext`; an end before the start = a window crossing midnight, accepted and documented | A format-only pattern accepts `99:99-25:00`; constraining only `AgentSpec` moves an invalid extraction value into paid org generation retries; a solopreneur working late is a legitimate case |
| 2026-10-29 | WAL + explicit `busy_timeout` merged into the foreign-keys Technical debt entry (Q4), not into the 4.7 engine factory (step 4.6, F69) | One `connect` listener for every SQLite pragma; no file database and no concurrent writer exist before the FastAPI app / agent loop |
| 2026-10-29 | Pickling the LLM errors left to Technical debt (step 4.6, F64); milestone "Code Review" set to ⚠️ (4.7) for the models and database rows | No process boundary consumes them today (same reasoning as Q7); ⚠️ = done with open findings |
| 2026-11-10 | MIT kept for the public release; no external code contributions without a CLA; brand not licensed; license of future versions reviewed if a paid hosted version is prepared or traction makes a commercial clone plausible (ADR 0013) | Primary purpose is a public portfolio; in this market the code is not the moat (funded SaaS and MIT clones exist); sole copyright keeps relicensing open. Rejected: FSL, AGPL, Apache-2.0, BSL, custom licenses, no license |
| 2026-11-10 | Repository public; `main` protected by a single ruleset (`protect-main`), never by a classic branch protection rule | Rulesets are GitHub's current mechanism; a classic rule stacks with the ruleset and its approval count blocks a solo maintainer |
| 2026-11-10 | CI `GITHUB_TOKEN` declared read-only in `ci.yml`, on top of the repository default | Defense in depth against a compromised third-party action; independent of the repository setting |
| 2026-11-12 | Step 4.7 plan: 11 blocks, one commit or more per block plus a `docs(state)` commit; F60 first, then mypy on `tests/` (decision I: before F66), the `convert` split and the engine factories before F66 | F60 is the isolated 🟠; mypy then checks every test written afterwards; F66's tests depend on the factories; a `/clear` stays possible between blocks |
| 2026-11-12 | (A) `httpx2` declared as a dev dependency (`>=2.16.0`) | The transport-level tests import `MockTransport` from it, and the SDK accepts only an `httpx2.AsyncClient`; already locked as a dependency of `anthropic` |
| 2026-11-12 | (B) `convert` tests split flat, one file per submodule: `test_db_convert_<domain>.py` | One test file per source module (file size rule) |
| 2026-11-12 | (C) `visual_character` stays `str`, checked by an `AfterValidator` against the `VISUAL_CHARACTERS` frozenset | No type change for callers; a `Literal` would force a change in `org_generation.py` (step 7 module); JSON Schema exposure decided in 4b |
| 2026-11-12 | (D) One `WorkHours` type in `agents/models.py`, imported by `generator/models.py`: `HH:MM-HH:MM` from 00:00 to 23:59, end before start = window crossing midnight, equal bounds rejected, `24:00` rejected | Equal bounds are ambiguous (empty window or whole day) and "always active" is `None`; a single type keeps a value the interview accepts valid for an agent |
| 2026-11-12 | (D, implementation) `WorkHours` = `StringConstraints(pattern=...)` with the ranges + an `AfterValidator` for distinct bounds; `[0-9]`, not `\d` | The pattern reaches the JSON Schema; pydantic-core's `\d` matches any Unicode digit. Rejected: one parsing `AfterValidator` (readable messages, but nothing in the schema and more code to test) |
| 2026-11-12 | (E) Explicit engine factories: `make_engine(url)`, `make_session_factory(engine)` (`expire_on_commit=False`), `create_db_and_tables(engine)`, `get_session(factory)`; no engine at import; the FastAPI app wires them | Tests run the production session configuration; no import-time side effect; no caller to migrate |
| 2026-11-12 | (E, path) Default database `<repository root>/data/adjents.db`, computed from the package location; an explicit URL or `DATABASE_URL` keeps SQLAlchemy's meaning | Independent of the working directory (`uv sync` installs the package editable, checked); a relative path the user gives stays relative, as everywhere else |
| 2026-11-12 | (F) `hide_input_in_errors=True` on every domain model (12), set per class — no shared base class | Fields hold user business data and `str(ValidationError)` would carry it into logs; per-class config keeps each model self-contained |
| 2026-11-12 | (G) `BlockingQuestion`: `answered=True` ⇔ `answer` and `answered_at` set; `answered=False` ⇔ both `None` (model validator, ADR 0004 schema kept) | An inconsistent answer state is no longer representable |
| 2026-11-12 | (H) The environment template's `DATABASE_URL` line is commented out, so the anchored default applies; SQLite companion files (`*.db-journal`, `*.db-wal`, `*.db-shm`) ignored | The template's relative path would have overridden the anchored default. Rejected: anchoring user-given relative paths on the repository root (non-standard meaning), documenting the trap |
| 2026-11-12 | API key: stripped whatever its source; blank, or holding whitespace, a control or a non-ASCII character → `LLMConfigError` naming no value; a whitespace-only direct key does not fall back to the environment | A newline in the key made the HTTP layer quote it in the exception chain (checked); non-ASCII rejected too, stricter than the review asked: such a key can only fail authentication |
| 2026-11-12 | `db/convert.py` split as a pure move, no shared `_json.py` helper; `allow_nan=False` only on the two `metadata` dumps | Function ASTs kept identical (checked); NaN can only reach the dict fields |
| 2026-11-12 | DB roundtrip tests read back with `populate_existing=True`, plus 2 guard tests corrupting a row in raw SQL | With `expire_on_commit=False` the identity map can serve stale data without a `SELECT`; explicit at the call site. Rejected: `expunge_all()` |
| 2026-11-12 | No table column default except primary keys; nullable exactly where the domain field accepts `None`; schema drift test on names **and** nullability; one `NOT NULL` test per column | An omitted field fails at commit and in mypy instead of taking a silent value; defaults were Python-side only (identical DDL, checked) |
| 2026-11-12 | `AgentSpec` constraints raise from step 4.7 on; callers of steps 6–8 untouched, reactions routed (6.3 interview, 7.2 org generation, 8.2 / 8.3 team setup); local constant copies kept until rewired, with a guard test | Valid data defined once for every writer; rewiring a caller belongs to its own walkthrough step |
| 2026-11-12 | `AwareDatetime` on every domain datetime, without UTC normalization; NaN / infinity rejected in `metadata` (`allow_inf_nan=False`) with `json.dumps(allow_nan=False)` as a backstop | A naive date is rejected at the boundary; normalization deferred to the first `ORDER BY` on a date (Technical debt); a value assigned after validation is not checked |
| 2026-11-12 | Model contract tests (missing field, JSON roundtrip, no input in errors) written out in each model test file, no shared test helper | One test file per source module; each file readable alone |
| 2026-11-12 | Prompt frontmatter parser strict: `ValueError` naming the file and the line number, never the line; duplicate keys, unbalanced quotes and non-identifier keys rejected; frontmatter typed `dict[str, str \| int]`; no line-ending code (`read_text()` normalizes) | A malformed file fails at load time instead of reaching the LLM with its frontmatter; a line may hold prompt text |
| 2026-11-12 | Transport-level tests patch `AsyncAnthropic` with a factory calling the real SDK over `httpx2.MockTransport`; no `http_client` parameter on `AnthropicClient` | The key follows the real client → SDK → header path; adding a parameter would change the public API during a walkthrough, and client lifecycle belongs to the FastAPI app |
| 2026-11-12 | `complete()` accepts only the `user` / `assistant` roles; any other, `system` included, raises `ValueError` before any request (naming the role and its index, never the content); stated in ADR 0012 §1 by the 4b.2 amendment | No system role in the neutral contract (the system prompt goes through `system`); mid-conversation system messages are Anthropic-specific — decided in step 10 or with the agent loop |
| 2026-11-12 | The mocked test asserting that no `system` key is passed to the SDK removed after the typed call | It tested the shape of the Python call (`omit` is now always passed); the transport-level test asserts the exact request body |
| 2026-11-12 | `ANTHROPIC_BASE_URL` / `ANTHROPIC_CUSTOM_HEADERS` left as is in 4.7, routed to the FastAPI app (Technical debt, with F43) | Legitimate uses exist (proxy, gateway); which environment variables the app honors is decided with its environment loading |
| 2026-11-12 | `Message` docstring and the sentinels Technical debt entry drop the `"system"` sentinel, like ARCHITECTURE §3 / §4 | No code uses it; the code's sentinels are `"user"` and `"generator"` |
| 2026-11-12 | ARCHITECTURE §9 also loses its last templating traces: "render with test variables" bullet, "YAML frontmatter" heading → "Frontmatter" (the parser is not YAML) | Otherwise §9 contradicts its own rewritten "How prompts are loaded" |
| 2026-11-12 | ARCHITECTURE §3 sketches show types and rules in comments, plus one paragraph of conventions shared by every model; module docstrings are the reference | A document states what is valid and why; exact copies of `Annotated[...]` declarations would drift at each constraint change |
| 2026-11-12 | ADR 0010 amended: system prompts are fixed texts, an agent's data reaches the LLM in a message | No prompt is rendered; the decision (agents are data) is unchanged |
| 2026-11-12 | Milestone "Spec Review" and "Code Review" set to ✅ for the models and database rows, with a footnote | 4.7 fixed every finding routed to it; the others have an owner step (6–8, Technical debt) |
| 2026-11-30 | Step 4b follows the 4b.1–4b.4 split with a plan in blocks (as in 4.7), no `/feature` spec | One method, one error and an ADR amendment: the amended ADR 0012 is the contract, a spec would repeat it |
| 2026-11-30 | `complete_structured(messages, *, output_type, effort, system=None, max_tokens=16000) -> T`, `T` bound to `BaseModel`; one call, no retry; ADR 0012 amendment text validated as drafted | Reads like `complete()`; whether to retry, and with which feedback, stays each caller's policy — every attempt is a paid call |
| 2026-11-30 | Anthropic: `output_config.format` built with `anthropic.transform_schema`, stop reason checked before the Pydantic validation; neither the SDK's `output_format` nor `messages.parse()` | `output_format` validates each text block before the stop reason arrives, so refusals and truncations would surface as `ValidationError` (checked); `parse()` does not stream (ADR 0007) |
| 2026-11-30 | `LLMOutputValidationError(Exception)`, outside the `LLMResponseError` family and not a `ValueError`, built from the `ValidationError` (error details without input values) | Invalid output is what retry loops cover, unusable responses are never retried; the class strips input values itself, whatever the caller's model config. Rejected: `LLMResponseError` subclass, raw `ValidationError` |
| 2026-11-30 | (C, schema) `visual_character` exposed in the JSON Schema through a `VisualCharacter` alias: `enum` via `json_schema_extra`, `AfterValidator` kept, type stays `str` | The SDK keeps `enum` (checked), so constrained decoding enforces it — the only `AgentSpec` rule the schema can enforce. Rejected: deferring to 7.3, not exposing it |
| 2026-11-30 | "LLM clients" Milestone row unchanged by 4b; no dependency added; real API probe of `complete_structured()` at the end of block 2b; inline code review (report in `docs/reviews/`) | The row tracks the multi-provider feature (step 10); adaptive thinking + structured outputs is documented, not checked; no subagent in this step |
| 2026-11-30 | Step 4b code review (inline, F73–F78, all 🟢): F73, F74, F76 fixed in 4b; F75 → 10.1, F77 → 10.2, F78 accepted | An invalid reply is logged like refusals and truncations, never with a value; the suppressed Pydantic error held the input in `__context__` (checked); the model attribute and the file split depend on step 10 work |
| 2026-12-01 | Step 5 workflow: `/feature` adapted — inline TDD block by block with the user's approval; spec and code reviews by subagents, their full prompts shown first; Brief and plan in two files | Inline TDD worked in 4.7 and 4b; independent reviewers for a new feature, without losing the context of the decisions |
| 2026-12-01 | `Task` + `TaskDependency` (ADR 0011): 7 statuses with a transition table; a question blocks the task, not the agent; status / date / `outcome` checks in the model | VISION §3.3 pauses "the affected task"; one source of truth per fact |
| 2026-12-01 | Queue order: priority level, then integer rank within the level; `not_before`, `deadline`; effective order computed at pick time, never written back; switching between iterations on a higher level or a close deadline | The user's proposals (integer ranks, deadline, switching); a stored order cannot follow time. Rejected: float ranks, global rank, LLM reordering |
| 2026-12-01 | One writer per queue: the receiving agent creates and changes its tasks; a request from the user or a manager is applied after at most one justified objection, the user having the last word | Rule 2 (message passing); renumbering needs a single writer; the agent can point out a conflict the user does not see |
| 2026-12-01 | Links from child to parent (`BlockingQuestion.task_id`, `Deliverable.task_id`, `parent_task_id`, `project_id`); dependencies in an association table; `AgentState.current_task_summary` removed | No JSON read-modify-write (F30), reverse queries possible, ready for foreign keys; the current task is the `IN_PROGRESS` one |
| 2026-12-01 | `StrEnum` for statuses, `Literal` aliases for values an LLM produces (priority, complexity, tier) | A `StrEnum` becomes a `$ref` whose description the SDK drops (checked); statuses are written by code only |
| 2026-12-01 | Routing inputs (ADR 0015): `TaskComplexity`, `ReasoningTier` = `Literal["low", "medium", "high"]`; the tier is a floor; interim tier `"medium"` in org generation until 7.3 | Neutral inputs for the step 10 router; no model id in agent data; the combination rule needs the router's design |
| 2026-12-01 | Schema migration (ADR 0014): drop and recreate behind a `user_version` guard (`SchemaVersionError`, non-SQLite URL refused) and a DDL fingerprint test; a migration tool before the first database worth keeping | Nothing to migrate yet; an outdated database fails clearly instead of with `no such column`. Rejected for now: Alembic, hand-written migrations |
| 2026-12-01 | New package `adjents/tasks/` | Tasks belong to agents and to v0.1, independently of the v0.2 projects |
| 2026-12-01 | "Dependabot Updates" failures recorded as Technical debt, investigated in a dedicated `chore/` branch | Not CI; outside step 5 |
| 2026-12-02 | Task transitions: 12 allowed pairs out of 49; `DONE` / `FAILED` only from `IN_PROGRESS`, `CANCELLED` from any non-terminal status | The 5 shortcuts (S→B, S→D, S→F, B→D, B→F) serve no case that `IN_PROGRESS`, where the agent writes the outcome, does not already serve |
| 2026-12-02 | Model checks raise constant messages, one per rule, located at the model (`loc == ()`) | The text of an error raised in a validator reaches `str(exc)` as is: quoting a value would bypass `hide_input_in_errors` (checked) |
| 2026-12-02 | `TaskPriority` / `TaskComplexity` descriptions carried by the aliases, never by the fields | A field description replaces the alias one (checked); the descriptions reach the LLM through structured outputs |
| 2026-12-02 | `Literal` fields read back from a text column with `typing.cast`, validated by the domain model | mypy rejects a `str` for a `Literal`, SQLModel cannot type a column `Literal` (checked); one validation, with the model's error conventions. Rejected: `TypeAdapter`, `model_validate` of a dict |
| 2026-12-02 | `agents/models.py` stays one module at the 300-line review trigger | One responsibility (agent domain models and their value types), far from the 500 limit; extracting `BlockingQuestion` or the value types moves code with no functional need |
| 2026-12-02 | Schema version guard: same version → `create_all` (missing tables only); non-SQLite URL refused by `make_engine()` and `create_db_and_tables()`; read, decide, then write | One code path, a complete database unchanged; a clear error where the user meets it first (it was `ModuleNotFoundError`); the driver applies DDL and `PRAGMA` at once (checked), so the order replaces a transaction |
| 2026-12-02 | The descriptions of `Literal` aliases in LLM output schemas are the one exception to "no prompt strings in Python source", stated in ARCHITECTURE §3 and `.claude/CLAUDE.md` | ADRs 0011 and 0015 put the description on the alias; a prompt file would tie a type to `PromptLoader` and file reads at import; the rule read first must not contradict the code |
| 2026-12-02 | A database holding no Adjents table is refused with `ForeignDatabaseError` whatever its version; guard errors give the absolute path | A wrong `DATABASE_URL` must not be offered for deletion nor written to (checked); covers the realistic case in a few lines. Rejected for now: `PRAGMA application_id` (ADR 0014 exit condition) |
| 2026-12-03 | Step 6 plan: 6.1 in four blocks; one decision session for 6.2, 6.2b and 6.3, then 6.2 → 6.2b → 6.3 with TDD, a second paid smoke run, 6.4 on the final code, 6.5 | The three sub-steps share decisions (what a Generator message stores); docstrings written on code that 6.3 rewrites would be redone |
| 2026-12-03 | A test proves a commit with `rollback()` then a `populate_existing` read, never with a second session on the in-memory engine | The in-memory engine shares one connection (`StaticPool`): a second session sees uncommitted rows, and closing it after a query rolls the first one's back (checked) |
| 2026-12-03 | (D4) A Generator message stores its text in `content` and the turn state in `metadata`; the replay rebuilds the JSON | `content` is "Message text" as in team setup; the completion signal is persisted; the model's input is unchanged. Rejected: raw JSON, text only (loses state, changes the model's input) |
| 2026-12-03 | (D1) Text describing the shape and meaning of LLM-produced data lives in the types (output models, `Literal` aliases); task text lives in the `.md` prompts | A field's meaning sits next to its type, one source for domain and output; generalizes the step 5 alias exception. Rejected: descriptions only in prompts with the docstring dropped from the schema (first recommendation), descriptions parsed from prompts |
| 2026-12-03 | (D3) `InterviewTurn` is the turns' output type and the return type of `start()` and `reply()`; item keys typed by a `MandatoryItem` alias; ready ⇒ nothing missing and a non-empty message checked by the model | Uniform contract before any consumer exists; keys enforced by the API; an inconsistent state cannot trigger the extraction |
| 2026-12-03 | (D2) `BusinessContext` inherits from the extraction output model `BusinessContextExtraction` | One definition per field for domain and output (D1); no consumer or table changes. Rejected: two classes kept equal by a test, composition |
| 2026-12-03 | (F92) `BusinessContext.work_hours` becomes `user_availability`: the user's hours only; agents' windows stay per agent (default `null`, decided in 7.3) | Copying the user's hours into every agent contradicts VISION's 24/7 agents and the target case (side business); a global agents' window has no run-time consumer |
| 2026-12-03 | (D5) One retry with feedback on `LLMOutputValidationError` for turns and extraction; correction text in a prompt file | With constrained decoding only rules outside the schema fail, rarely and precisely; prompt text stays out of Python. Rejected: no retry, 3 attempts, `null` fallback for the availability |
| 2026-12-03 | (D6) `extra="forbid"` on output models | The validator enforces what the schema sent declares (`additionalProperties: false`); no effect on Anthropic, a retry for a lax provider (step 10) |
| 2026-12-03 | (D7) `InterviewError` root with `InterviewNotStartedError` and `ConversationNotFoundError`; the final `LLMOutputValidationError` propagates unchanged; constant messages | One type per kind of failure for the future API; LLM errors stay one uniform family, as ADR 0012 does for refusals. Rejected: built-in types, a `kind` attribute, the status quo |
| 2026-12-03 | (6.2-A) A `message_ids` entry without a row raises `ConversationCorruptedError` at `resume()`; `ConversationNotFoundError` moves to 6.2 | The database contradicts its own index: skipping would build the `BusinessContext` from an incomplete transcript, silently; "repair nothing" (`db/convert`). Rejected: skip, skip with a log |
| 2026-12-03 | (6.2-B) The interview writes its `Conversation` with `merge(conversation_to_table(...))` and keeps the returned row | JSON stays in `db/convert` with no new function; no repeated `SELECT` (the identity map is weak: only a held row avoids it — checked). Rejected: `merge()` without the row, one column copied, a column helper |
| 2026-12-03 | (6.2b-C1) An interview turn is atomic: user message and reply committed together after a successful call | Same rule as `start()`; a retry sends the same text, which the status quo duplicates in one merged turn (checked). Rejected: commit before the call, a pending state with `retry()` |
| 2026-12-03 | (6.2b-C2) The extraction is part of the closing turn's commit; `reply()` after the conclusion raises `InterviewCompletedError`; completion restored from the `business_contexts` row; `UNIQUE` on its `conversation_id` (6.3) | No stored "concluded without context" state; F85 and F86 fixed by construction; the database enforces one context per interview. Rejected: a public `finish()`, a retry at the next concluding reply |
| 2026-12-03 | (F101) Interview smoke scenarios with automatic checks in 6.3, turned into an eval in step 10 | A step that fixes a prompt behavior checks it once; reliability across runs and providers needs the step 10 tooling. Rejected: scenarios only, eval only |
| 2026-12-08 | Project tracking split into five files — `PROJECT_STATE.md` (current state), `docs/history/sessions.md`, `docs/findings.md`, `docs/tech-debt.md`, `docs/decisions/log.md` — in an interlude after the step 6 merge; findings keep their native ids | `PROJECT_STATE.md` reached 3,119 lines, 87 % history; no file gave a status per finding nor a severity or status per debt item. Rejected: restructuring now on the step 6 branch (mixes the PR and its reviews; conflicts with a parallel branch), renumbering the older reviews' ids (breaks existing references) |
| 2026-12-08 | Step 6.3 plan: prompt audit and every prompt decision first (6.3.0), the D1 rule before the code, schema (`UNIQUE`, F92) before the output models, the failed commit before the structured-outputs rewrite, smoke scenarios then the paid run | Decisions that may change a field (F93, F97, F102) must precede the single `SCHEMA_VERSION` bump; descriptions written once; each rewrite lands on covered code. Rejected: prompts after the code, texts at the end |
| 2026-12-08 | (F93) The founder's name is the name the user chose to be called by (full name, first name or nickname), asked early, required; the interview does not end without it | A required value the user chose is never invented, and D3c blocks the conclusion without it, as a game's name form does. Rejected: a nullable field (first recommendation, re-examined after the user's question), an extraction rule only |
| 2026-12-08 | (F97) `user_availability` stays one `WorkHours` window; days and other windows go to `additional_context`; `None` = no regular window | Keeps validation and the agent copy valid until 7.3; no consumer computes on it yet. Rejected: free text (a raw `ValidationError` in org generation before 7.3), a structured list designed before its consumer |
| 2026-12-08 | (F102) The interview announces no team and speaks of domains, never of agents | Org generation designs the team from the context alone; the recap then matches what it receives; the user reviews each agent right after (ADR 0006). Rejected: a `proposed_team` field, status quo |
| 2026-12-08 | Interview prompt rules: item key `availability`; English opening, the user's language from their first message (F94); after a "no" to the last closing question, question 3 asked again (F96); v0.1 limits stated when the topic comes up (F95); a brief answer when asked, no figure, no unrequested advice (F103); plain text, no markdown, no emoji (F104) | Each follows the Brief or the role-play where they apply, removes a behavior run 1 showed, and states the reason to the model (docs "Prompting best practices") |
| 2026-12-08 | (S) The retry-with-feedback of D5 lives in a provider-neutral helper in `llm/`, the correction text passed in; 7.3 and 8.5b reuse it | The one responsibility `interview.py` does not own; one implementation for three callers. Rejected: one module (over the trigger, the policy copied in 7.3), splitting the errors out (cosmetic) |
| 2026-12-08 | (F105) `make_engine()` sets `hide_parameters=True` | SQL error messages quoted business data (probe); the rule of `hide_input_in_errors` for every caller. Rejected: deferring to the app's logging (the message itself circulates) |
| 2026-12-08 | (E) A failed interview commit is rolled back; `InterviewCompletedError` when a context now exists for the conversation, else the database error re-raised | The one failure the interview can explain gets its business type; infrastructure errors stay unwrapped, like LLM transport errors. Rejected: re-raise only, wrap everything |
| 2026-12-08 | (F106) Sending thinking blocks back between turns is measured in 10.1 and decided with the 10.2 contract | Unmeasured benefit, certain input cost, provider-specific contract change; D4's rebuilt JSON then becomes a constraint. Rejected: now in 6.3, never |
| 2026-12-08 | (6.3.1) The D1 rule is stated in `.claude/CLAUDE.md` and in an "LLM output types" paragraph of ARCHITECTURE §3 (output types are the one exception to the `Attributes:` convention); their two tests in §12; references "ARCHITECTURE §3; ADR 0012" | §12 already lists the tests per kind of object; ADR 0012 exists and its 6.3.5 amendment adds the decision without another edit. Rejected: tests in §3 or in CLAUDE.md, §3 alone then an edit in 6.3.5, a reference to the Decisions log (moves in the interlude) |
| 2026-12-08 | (F107) A field typed by a described `Literal` alias alone adds no description; under `list[...]` or `\| None` both descriptions are kept; the `tasks/models.py` and `agents/models.py` comments corrected in the same commit | Probe (`anthropic` 2.1.0): only the alias-alone case replaces the alias description; `list[MandatoryItem]` needs its own. Rejected: fixing the comments in 7.4 / 8.7, leaving them |
| 2026-12-08 | (F108) A test checks that each valid test row of `test_db_tables.py` names exactly its table's columns | A table class drops an unknown keyword silently (checked): a stale key leaves a nullable column at `None` unnoticed, as the rename showed. Rejected: routing it to 6.4 or later |
| 2026-12-08 | (6.3.3, Q1) A failed interview write raises `InterviewCompletedError` only when it carried a business context and one now exists for the conversation; any other failure is re-raised after the rollback | Only a closing turn can break "one context per conversation"; checking after every failure would report an unrelated error (a message id collision) as a completed interview. Rejected: a `SELECT` after every failure (decision E to the letter) |
| 2026-12-08 | (F109) `start()` sets the conversation on the instance only after its commit | A failed first commit left an interview that looked started while nothing was stored. Same rule as the rest of the memory (6.2b) |
| 2026-12-08 | (6.3.4) An output type's test flags as a developer note any description holding `Attributes:`, `Args:`, `Returns:`, `Raises:`, `ADR`, `.py` or a backtick, at any depth of the schema sent | Google-style sections and code references mark text written for developers; the LLM-facing texts use none of them, so the check needs no list of allowed words |
| 2026-12-08 | (6.3.5, Q1) `complete_structured_with_retry()` takes the client and the same arguments as `complete_structured()` plus the correction text; two attempts fixed by the code; the retry's `user` turn is the correction then one `- location: message` line per failure | mypy checks every argument; the 10.2 protocol changes one annotation; D5's reason holds for every caller, and a default would be the silent value ADR 0012 avoids. Rejected: a call function per caller, an `attempts` argument |
| 2026-12-08 | (6.3.5, Q2) A Generator turn is replayed as `model_dump_json()` of the turn rebuilt from `content` and `metadata` | The type serializes itself, fields in model order, accents unescaped (checked). Rejected: `json.dumps` (`\u00e9` sent back, more tokens), `json.dumps(ensure_ascii=False)` (a second definition of the form) |
| 2026-12-08 | (6.3.5) A correction prompt starts with a `#` heading like the other prompts, rather than a markdownlint exception | MD041 keeps protecting every prompt; the heading costs little and marks the message as not the user's. Rejected: disabling MD041 for `prompts/` (first recommendation, re-examined after the user's question), accepting the warning |
| 2026-12-09 | (6.3.6) Interview prompt: behavior sections in prose under `##` headings, the item table kept; the three closing questions a numbered list of their intents; the kickoff stays `"Hello."`, described as an automatic first message, no longer quoted | Steps whose order matters are numbered (docs "Prompting best practices"); run 1's markdown mirrored the bullets, not the headings; a kickoff stating what it is would be stored and shown as the user's text. Rejected: the closing questions in prose (recommended, the user chose the list), XML sections, a descriptive kickoff |
| 2026-12-09 | (6.3.6) Extraction prompt: what the user stated or agreed to is recorded; the Generator's unconfirmed suggestions are not facts; shaping what the user said is allowed, adding to it is not | Ends the contradiction between "infer" and "Do not invent or infer"; a guess becomes part of the team. Rejected: keeping the blanket ban on inference (forbids grouping tasks into domains and deriving the language code) |
| 2026-12-09 | (F110) `start()` reading `kickoff_message` is tested with a stub kickoff; the `"Hello."` default is removed in 6.5 | The default equals the real value, so the read was unproven (surviving mutation). Rejected: routing the test to 6.5, making the key required now (touches `interview.py` and every stub) |
| 2026-12-09 | (6.3.7, F104 revised) Emoji are allowed in interview replies; markdown stays banned, with its exact reason; the smoke counts emoji without failing | Emoji are Unicode characters a plain-text window displays as they are; the stated reason ("displays the text exactly as written") held for markdown only. Rejected: an emoji check in the smoke (first recommendation, re-examined after the user's question), keeping the ban with a tone reason |
| 2026-12-09 | (6.3.7) Interview smoke: scripted user, four scenarios (`alex`, `fr`, `noname`, `closing-no`) kept in `scripts/_interview_scenarios.py`, one per run; the interview resumed in a new session after turn 3; checks on the outcome, never on the order of the questions | Same input at every run, comparable with run 1; `resume()` exercised for free; a paid run can stop after the first surprise. Rejected: an LLM playing the user, an `all` option, a JSON scenario file |
| 2026-12-09 | (6.3.8, F113) After asking a question twice without an answer, the Generator states the likely answer as an assumption the user can correct and treats the item as collected | A real user who skips a question would otherwise get it at every turn (five times in a run); run 1's correctable assumption was noted as good. Rejected: fixing the smoke scenarios only |
| 2026-12-09 | (6.3.8, F115) The Generator never proposes a name for the user to accept: only a name the user writes counts | A proposed name taken from an unrelated "yes" would have built the team under a name the user never chose (F93). Rejected: accepting it and relying on the review |
| 2026-12-09 | (6.3.8, F114, F104 revised) The interview smoke fails on bold and headings only; dash-led lines are reported as information | A dash-led list reads as written in plain text, and the English lists, numbered, passed. Rejected: banning lists in the prompt, a run failing on a correct reply |
| 2026-12-09 | (6.4, Q1) The sentences step 6 made false outside the planned files are corrected in 6.4: `llm/errors.py` (F116), the prompt lists of `prompts/loader.py` and ARCHITECTURE §1 / §9 (F117), `Message.metadata` in `messaging/models.py` and ARCHITECTURE §3 (F118) | 6.4 makes the docs exact against step 6's code; three developer-facing texts. Rejected: routing them to the 6.5 review, or to the interlude |
| 2026-12-09 | (6.4, Q2) The interview docstrings state the contract (one `start()`, on a new instance; `ValueError` on a malformed row); F119 and F120 are fixed in 6.5 | The docstring stays true after the fix; no known defect written into a docstring (as `render()` in 4.4). Rejected: describing the current behavior, a behavior change in a documentation step |
| 2026-12-09 | (6.4, Q3) `generator/interview.py` stays one module at 457 lines; its errors move out first when the onboarding route makes it grow | One responsibility, the interview and its persistence; 300 is a review trigger and docstrings are never cut to fit. Rejected: the errors in their own module now (cosmetic, as 6.3.0 S), shorter docstrings |
| 2026-12-09 | (6.4, Q4) The interview smoke scripts get their false sentences corrected, a finding number removed from a docstring and five functions documented; the reading lists keep their finding numbers | The reading lists are output printed for the reader of a paid run, to find the decision to check in the walkthrough; a docstring is code. Rejected: the false sentences only, deferring to 8.6 |
| 2026-12-09 | (6.5) Step 6.5: spec review, then code review (prompts validated before each run, one run each, read-only), each finding verified by the main session, then fixes in TDD with mutants, one commit per fix | The 4.5–4.7 and step 5 method; a subagent's finding is a claim until checked (a recommendation, a scope and a count were corrected) |
| 2026-12-09 | (6.5, F121, F126, F137) One documentation commit for the §9 row, the "Related ADRs" lines and the `Raises:` line of the SDK's transport errors | Three text-only fixes, one syntax tree proof. Rejected: loading the correction prompt only after a failure (F121) |
| 2026-12-09 | (6.5, F122) The extraction prompt records an assumption the Generator stated and the user did not correct (version 3); a scenario is routed to 10.1 | F113 treats the item as collected; otherwise a nullable field could flip to `null`, the opposite of the assumption. Rejected: asking the user to confirm (a third ask), routing or accepting |
| 2026-12-09 | (6.5) The interview errors move to `generator/interview_errors.py`, before the fixes | The decided fixes would have taken `interview.py` (465 lines) past 500; brings forward the move 6.4 Q3 routed to the FastAPI app. Rejected: splitting at the limit (a commit doing two things), shorter docstrings |
| 2026-12-09 | (6.5, F119) `InterviewAlreadyStartedError` on a second `start()` or `resume()`; the guard tests `_conversation` | An instance holds one conversation; `_conversation` is set only after a commit, so `start()` can follow a failed first commit. Rejected: resetting the state in `start()`, refusing `start()` only |
| 2026-12-09 | (6.5, F124, F131) Stored Generator turns are validated at `resume()` (Pydantic's `ValidationError`, a `ValueError`); the stored text wins over `metadata` | A malformed turn fails once, at load time, like a malformed row. Rejected: widening `ConversationCorruptedError`, a new error class, a full shape check |
| 2026-12-09 | (6.5, F128) A cancellation during a turn's write is rolled back (`except BaseException`); a cancellation after a completed `COMMIT` is documented | Decision 6.2b-C1 lists cancellation among a turn's failures. Rejected: documenting only, routing to the onboarding route |
| 2026-12-09 | (6.5) Routed: F122's scenario and F123 → 10.1; F130 → 10.2; F132, F133 → the F30 entry; F135 → a new entry (v0.2 real-world execution); F137's empty text → the onboarding route | Each needs a component that does not exist yet (the eval, the other clients, the MessageDispatcher, the route) or real-world execution |
| 2026-12-09 | (6.5, F136) The smoke's `expect_missing` is typed `tuple[MandatoryItem, ...]` and `not_empty` tests each item | A misspelt key failed only after the paid calls; `[""]` passed. Rejected: routing to 8.6 |
| 2026-12-09 | (6.5) The interview Brief and plan carry a two-line header note: an updated status and a pointer to the spec review's "Superseded items verified" table; the model for 7.5 and 8.x | The reader of a spec learns it is partly superseded without the historical text being rewritten. Rejected: annotating each item, no note (6.4 Q1) |
| 2026-12-09 | (6.5) A resolved Technical debt entry is removed and its removal recorded here; the `interview.py` size entry is removed (errors moved) | Until the interlude's register gives each entry a status (TD-nn) |
