# ADR 0015 — Routing Inputs: Task Complexity and Agent Reasoning Tier

**Date**: 2026-12-01
**Status**: Accepted

---

## Context

No agent picks its own model (architecture rule 4): the LLM router decides. VISION
§3.6 routes each task on "task type, sensitivity level, and complexity", and VISION
§1.2 lists among the parameters the Generator Agent produces for each agent a
"complexity threshold". The `RouterRequest` sketched in ARCHITECTURE §8 has a
`complexity: str` ("low", "medium", "high"); no code defines it. Today's router
(`router/router.py`) serves two system roles through one method each and reads no
task or agent data; request-based routing is designed in step 10.

On 2026-10-22 the per-agent value was decided to be a reasoning tier set from the
agent's role, not from its level in the hierarchy (a specialized N-2 may need more
reasoning than its lead), designed in step 5, produced by the Generator in step 7,
adjustable in step 8 and consumed in step 10. ADR 0011 gives each task a
`complexity`. Both values must exist, typed and stored, before their producers (steps
7 and 8, the agent loop) and their consumer (step 10) are written.

---

## Decision

### 1. Two abstract inputs on one scale

| Input | Where | Type |
| --- | --- | --- |
| Task complexity | `Task.complexity` | `TaskComplexity = Literal["low", "medium", "high"]` |
| Agent reasoning tier | `AgentSpec.reasoning_tier` | `ReasoningTier = Literal["low", "medium", "high"]` |

- Neither names a model or a provider: they describe a need, the router maps it.
- Same scale, so that the router can compare and combine them; two aliases, because
  they mean different things and each carries its own description into the JSON
  Schema.
- Distinct from `Effort` (ADR 0012), a provider parameter that the router produces;
  a high tier may call for a stronger model, not only for more effort.
- `Literal` aliases: an LLM produces both values, and a `Literal` appears in the
  JSON Schema as an inline `enum` that structured outputs enforce, its description
  kept (checked; a `StrEnum` becomes a `$ref` whose description the Anthropic SDK
  drops).
- Both fields are required, without default, like every domain field.

### 2. Meaning: the tier is a floor

- The complexity is what one task needs.
- The tier is the minimum reasoning level the agent's role requires on any of its
  tasks. VISION's "complexity threshold" is implemented as this floor.
- The router combines them, for instance by taking the higher of the two: a legal
  specialist (tier `high`) on a `low` task still gets `high`; an invoicing
  specialist (tier `low`) on a `high` task gets `high`. The exact rule — with
  sensitivity, local-first and the task type — is decided in step 10.

### 3. Who sets them

- Complexity: the agent that receives a request, when it creates the task (ADR 0011
  §6), as part of its LLM output; it may revise it later.
- Tier: the Generator, from the agent's role and responsibilities, never from its
  level (step 7). The user can change it in team setup and reconfiguration: it is
  not a structural field (ADR 0009; step 8). Until step 7, org generation gives every
  agent `"medium"`.

---

## Alternatives Considered

| Option | Reason rejected |
| --- | --- |
| **Threshold meaning** (tasks at or above the agent's value go to a stronger model) | A higher value would mean fewer strong-model calls, the opposite of what a reader expects from "reasoning tier"; the floor states the role's need directly. |
| **Tier from the hierarchy level** | Rejected on 2026-10-22: a specialized N-2 may need more reasoning than its lead. |
| **A model id or provider per agent in `AgentSpec`** | Contradicts rule 4 and ties agent data to one provider's catalog; models change, roles do not. |
| **Integer scale (1–5)** | Structured outputs do not enforce `minimum` / `maximum` (the SDK moves them into the description — checked); an LLM tells five complexity levels apart poorly. |
| **`StrEnum` types** | Their description is dropped from the schema sent to the model (checked). |
| **Reuse `Effort` as the type** | Couples agent and task data to a provider parameter; the router may answer a high tier with another model, not only with more effort. |
| **Write the routing table now** | Designs the step 10 router before the OpenAI, Gemini and Ollama clients exist — rejected for the same reason in ADR 0012. |

---

## Consequences

**Positive:**

- The router of step 10 receives typed, provider-neutral inputs that already exist in
  the data.
- An LLM producing either value is constrained to the three values during generation.
- Agents and tasks never store a model name, so a model change never touches them.

**Negative:**

- Until step 7 every agent has the interim tier `"medium"`, and until step 10 nothing
  reads either value.
- Three levels may prove too coarse; widening the scale later changes both aliases
  and the data (ADR 0014).
- The per-agent model preference of VISION §3.6 ("Each agent can have a preferred
  model configured independently") is a separate input, not covered here; decided in
  step 10.

**Related:** ADR 0009 (non-structural fields), ADR 0011 (`Task`), ADR 0012 (`Effort`,
LLM call contract), ARCHITECTURE §8 (LLM router), VISION §1.2 and §3.6.
