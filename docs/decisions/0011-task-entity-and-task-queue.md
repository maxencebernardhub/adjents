# ADR 0011 — Task Entity and Per-Agent Task Queue

**Date**: 2026-12-01
**Status**: Accepted

---

## Context

VISION §3.3 gives every agent an ordered task queue: "When a new task arrives while
the agent is already working, the agent asks the requester for the priority level and
may reorder its queue accordingly. Tasks are processed one at a time, in priority
order." A blocking question pauses "the affected task until the user responds". The
agent loop sketched in ARCHITECTURE §5 dequeues the next task at each iteration and
may delegate tasks to other agents; VISION §4.1 lets agents delegate subtasks, and
§1.6 shows each agent's current task when the user hovers over it.

No `Task` model exists. The only trace is `AgentState.current_task_summary`, a free
string that no code reads and that is only ever written as `None`. On 2026-10-16 the
task was made a first-class persisted entity, because its lifecycle (status,
priority, requester, links) does not belong in `AgentState`, the record that changes
and is broadcast many times per minute. This ADR number was reserved for it.

The agent loop, the MessageDispatcher and the FastAPI app do not exist yet. This ADR
fixes the data and the rules that define valid data; the behavior that reads them is
built with the agent loop, which this ADR constrains.

---

## Decision

### 1. `Task` and `TaskDependency` are persisted domain models

`tasks/models.py` defines them (Pydantic, ADR 0002), with tables in `db/tables.py` and
conversions in `db/convert/tasks.py`. They follow the conventions shared by every
domain model (ARCHITECTURE §3): every field required, timezone-aware datetimes,
validation errors without input values.

| Field | Type | Meaning |
| --- | --- | --- |
| `id` | `str` | UUID |
| `agent_id` | `str` | The assignee, whose queue holds the task |
| `requested_by` | `str` | An agent id, or `"user"`; an agent's own id for a task it gave itself |
| `parent_task_id` | `str \| None` | The task this one was delegated from |
| `project_id` | `str \| None` | The `Project` it belongs to (v0.2) |
| `title`, `description` | `str` | What to do |
| `status` | `TaskStatus` | §2 |
| `priority` | `TaskPriority` | `"low"`, `"normal"`, `"high"`, `"urgent"` (§3) |
| `rank` | `int`, ≥ 0 | Order within the agent's priority level (§3) |
| `complexity` | `TaskComplexity` | Routing input, ADR 0015 |
| `not_before` | `AwareDatetime \| None` | Not eligible before this time |
| `deadline` | `AwareDatetime \| None` | Time by which the task should be done |
| `created_at` | `AwareDatetime` | |
| `started_at` | `AwareDatetime \| None` | First move to `IN_PROGRESS` |
| `completed_at` | `AwareDatetime \| None` | Move to a terminal status |
| `outcome` | `str \| None` | What was done, or why the task failed or was cancelled |

`TaskDependency(task_id, depends_on_task_id)`: one row per prerequisite, keyed by the
pair, so a task can have several prerequisites and unblock several tasks.

`TaskStatus` is a `StrEnum`, like `AgentStatus`: only code writes it. `TaskPriority`
is a `Literal` alias, like `Effort`: an agent's LLM produces it, and a `Literal`
appears in the JSON Schema as an inline `enum` that keeps its description (a
`StrEnum` becomes a `$ref`, whose description the Anthropic SDK drops — checked).

### 2. Lifecycle

| Status | Meaning |
| --- | --- |
| `QUEUED` | Waiting, never started |
| `IN_PROGRESS` | The task the agent is working on; at most one per agent |
| `SUSPENDED` | Started, set aside by the agent for a more pressing task |
| `BLOCKED` | Started, waiting on something outside the agent |
| `DONE`, `FAILED`, `CANCELLED` | Terminal |

Allowed transitions — a reference table and a function in `tasks/models.py`:

| From | To |
| --- | --- |
| `QUEUED` | `IN_PROGRESS`, `CANCELLED` |
| `IN_PROGRESS` | `SUSPENDED`, `BLOCKED`, `DONE`, `FAILED`, `CANCELLED` |
| `SUSPENDED` | `IN_PROGRESS`, `CANCELLED` |
| `BLOCKED` | `IN_PROGRESS`, `SUSPENDED`, `CANCELLED` |
| terminal | none |

A model checks a value, not a change: the previous status is unknown to it, so the
writer calls the function before changing a status.

- A question blocks the task, not the agent. A task waiting on an unanswered
  `BlockingQuestion` or on unfinished subtasks is `BLOCKED`; the agent moves on to
  its next eligible task. The cause is read from the links (§5), never stored twice.
- An unblocked task goes back to `IN_PROGRESS`, or to `SUSPENDED` if the agent is
  busy with another task.
- `FAILED` covers what cannot be retried: a refusal or a truncation (ADR 0012), an
  impossible task.
- Checked by the model: `started_at` is `None` for `QUEUED`, set for `IN_PROGRESS`,
  `SUSPENDED`, `BLOCKED`, `DONE` and `FAILED`, either for `CANCELLED` (a task can be
  cancelled before it starts); `completed_at` and `outcome` are set exactly for
  terminal statuses; `not_before` is before `deadline` when both are set; a task is
  not its own parent.

### 3. Order

- The agreed order is stored: priority level first, then `rank` ascending. Ranks are
  integers within a level; a new task goes to the end of its level, which keeps
  arrival order without sorting on a date. Moving a task renumbers the tasks it
  passes, in one transaction. A gap left by a finished task changes no order.
- Moving a task before one of a higher level means raising its level.
- The effective order is computed when the agent picks its next task, and never
  written back: a task whose deadline is close comes first, earliest deadline
  first; the others follow the agreed order. "Close" is a threshold set with the
  agent loop.

### 4. Eligibility, switching, dependencies

- A task is eligible when it is `QUEUED` or `SUSPENDED`, its `not_before` is unset
  or past, and every prerequisite is `DONE`.
- The agent works through its eligible tasks one after the other and sleeps only
  when none is left, until its next scheduled wake-up or the next `not_before`;
  a new task or message wakes it.
- Switching happens between two loop iterations, never during an LLM call: if the
  best eligible task has a higher level than the current one, or a close deadline,
  the current task becomes `SUSPENDED`. A difference in rank alone never switches.
- A task cannot depend on itself (checked by the model), and a dependency that would
  close a cycle is rejected when it is created (a function in `tasks/models.py`). A
  task whose prerequisite ends `FAILED` or `CANCELLED` never becomes eligible; its
  requester is told.

### 5. Links

The child points to its parent, one column each, never a JSON list:

- `BlockingQuestion.task_id` and `Deliverable.task_id`, both `str | None` (a question
  or a deliverable can arise outside a task);
- `Task.parent_task_id` (delegation) and `Task.project_id` (v0.2 task list).

No foreign key yet (Technical debt, decided with the FastAPI app / agent loop). No
link to the message that created the task: the conversation model is decided with the
MessageDispatcher.

`AgentState` holds no task field: `current_task_summary` is removed. The current task
is the agent's `IN_PROGRESS` task; the `agent_state` WebSocket message reads its
title when it is sent.

### 6. One writer per queue

- An agent creates and changes only its own tasks. A requester — another agent, or
  the user in a conversation — sends a message; the receiving agent creates the
  task, with `requested_by` set to the sender, and sets its priority (asking the
  requester, VISION §3.3), rank and complexity. This follows architecture rule 2
  (agents communicate only by messages).
- A request to change a queue (reorder, change a level, cancel) also arrives as a
  message, including the user's actions in the app. The agent applies a request
  from the user or from a manager in its reporting line; it may object once, with
  its reason (a close deadline, a task that depends on this one), and then applies
  the request if the requester confirms. The user always has the last word (VISION
  §1.4). A request from a peer is weighed, not applied by right.
- A change takes effect at the agent's next loop iteration.

### 7. Built in step 5, built later

Step 5: both models and tables, their conversions, the model checks, the transition
table and the cycle check. The agent loop: picking the next task (with the deadline
threshold), switching, renumbering, the sleep duration, telling a requester about a
failed prerequisite, how an objection reaches the requester, creating tasks from
messages, keeping one `IN_PROGRESS` task per agent.

---

## Alternatives Considered

| Option | Reason rejected |
| --- | --- |
| **Task fields in `AgentState`** | Rejected on 2026-10-16: lifecycle data in the record broadcast many times per minute; one task per agent at most. |
| **In-memory queue** (`asyncio.Queue` per agent) | Lost on restart; invisible to the UI; contradicts SQLite as the source of truth (ADR 0004). |
| **A question blocks the agent** | VISION pauses "the affected task"; an agent waiting all day on one answer would do nothing else. |
| **`WAITING_FOR_HUMAN` / `WAITING_ON_SUBTASKS` statuses** | The cause would be stored twice — in the status and in the links — and could diverge. |
| **Back to `QUEUED` instead of `SUSPENDED`** | "Queued" would no longer say whether the task was started; the `started_at` check weakens. |
| **`SCHEDULED` status for `not_before`** | Status and date could diverge; one more transition for what a date already says. |
| **Global rank only** | A `normal` task could stand above an `urgent` one: level and order would disagree. |
| **Float ranks** (insert at the midpoint) | Saves writes that do not matter for a queue of tens of tasks with one writer; integers are easier to read and test. |
| **Deadline rewrites the stored order, or the agent's LLM reorders at each iteration** | A stored order cannot follow time; an LLM call per iteration is costly, non-deterministic and unreliable on a local model. |
| **JSON lists on `Task`** (`depends_on_task_ids`, `blocking_question_ids`, `deliverable_ids`) | Read-modify-write on every addition (walkthrough F30), no reverse query, no index, no foreign key. |
| **Keep `current_task_summary`, or add `current_task_id`** | A second source for "which task is current", which nothing keeps consistent with the task's status. |
| **The requester writes into the assignee's queue** | Contradicts rule 2; several writers per queue while renumbering assumes one. |
| **The user writes directly into a queue** | A second writer next to the agent, while renumbering assumes one; the agent could not point out a conflict the user does not see. |

---

## Consequences

**Positive:**

- The task queue of VISION §3.3 has a persisted, typed shape before the agent loop is
  written; the loop implements rules that are already decided and tested where they
  define valid data.
- One source of truth for each fact: the current task, why a task is blocked, the
  order between two tasks.
- Each queue has a single writer, its agent: renumbering needs no locking.
- Queues and links survive a restart and are visible to the UI.

**Negative:**

- Most of the behavior (picking, switching, renumbering, notifications) stays
  unimplemented until the agent loop; until then the transition and cycle functions
  have no caller.
- The priority level is stored as text, which does not sort in level order in SQL:
  the query that picks a task must map it. Sorting on a date in SQL needs dates
  normalized to UTC (Technical debt).
- A change requested by the user takes effect one loop iteration later, and may
  first draw an objection that the user must answer.
- `requested_by` mixes agent ids and the `"user"` sentinel, like `Message.from_agent`
  (Technical debt, decided with the MessageDispatcher).
- Four existing tables change: per ADR 0014, an existing database must be deleted.

**Related:** ADR 0002 (domain models vs tables), ADR 0004 (`BlockingQuestion`,
amended), ADR 0012 (errors that are never retried), ADR 0014 (schema migration),
ADR 0015 (routing inputs), ARCHITECTURE §3 and §5, VISION §3.3.
