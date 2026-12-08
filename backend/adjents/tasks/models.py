"""Task domain models and rules: Task, TaskDependency, TaskStatus, the transition
table and the cycle check.

A task is one unit of work in an agent's queue (VISION §3.3): the queue of an agent
is the set of tasks whose `agent_id` is its id, ordered by priority level, then by
`rank` within the level. `TaskDependency` links a task to one prerequisite; a task
may have several.

Place in the flow: domain / API layer (ADR 0002) — Pydantic models with no
database import. No code produces or reads them yet: the agent loop will create
tasks, change their status and add dependencies (ADR 0011 §7). Persistence goes
through `db/convert/tasks.py` and `db/tables.py` (`tasks`, `task_dependencies`).

Valid-data rules live here, so every writer shares one definition: field
constraints and model checks define a valid task at one point in time;
`TASK_TRANSITIONS` / `can_transition()` define a valid change of status, which a
model cannot check (it does not know the previous status); `creates_cycle()`
defines a valid new dependency, which needs the other dependencies. The writer
calls both functions before writing. Assignment is not validated, and code that
writes table rows directly bypasses every rule.

As in every domain model, datetimes must carry a timezone (`AwareDatetime`), and
validation errors name the field and the error type, never the input value
(`hide_input_in_errors`). The model checks raise constant messages for the same
reason: the text of an error raised in a validator reaches `str(exc)` as is.

Entry points: `Task`, `TaskDependency`, `TaskStatus`, `TaskPriority`,
`TaskComplexity`, `TASK_TRANSITIONS`, `can_transition`, `creates_cycle`.

Related ADRs: 0002 (domain models vs tables), 0004 (a question blocks a task,
amended), 0011 (task entity and queue), 0015 (task complexity as a routing input).
"""

from collections.abc import Iterable, Mapping
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

# `Literal` aliases, not `StrEnum`s, for the values an agent's LLM produces: a
# `Literal` stays an inline `enum` in the JSON Schema with its description, which
# the Anthropic SDK keeps; a `StrEnum` becomes a `$ref` whose description it drops.
# A field typed by an alias alone must not carry its own `Field(description=...)`:
# it would replace the alias description. Under `list[...]` or `| None`, both are
# kept.

TaskPriority = Annotated[
    Literal["low", "normal", "high", "urgent"],
    Field(
        description=(
            "Priority level of the task, agreed with its requester. An agent's "
            "queue is ordered by level first (urgent, high, normal, low), then by "
            "rank within the level."
        )
    ),
]

# A routing input (ADR 0015), on the same scale as `ReasoningTier`; set by the
# agent that creates the task.
TaskComplexity = Annotated[
    Literal["low", "medium", "high"],
    Field(
        description=(
            "How much reasoning the task needs: low for routine, well-defined "
            "work; medium for several steps or some judgment; high for open-ended "
            "analysis or decisions with significant consequences."
        )
    ),
]


class TaskStatus(StrEnum):
    """Lifecycle status of a task (ADR 0011 §2), stored as its string value.

    Written by code only, hence a `StrEnum`. Allowed changes are in
    `TASK_TRANSITIONS`.

    Attributes:
        QUEUED: Waiting, never started.
        IN_PROGRESS: The task the agent is working on; at most one per agent
            (kept by the agent loop, not checked here).
        SUSPENDED: Started, set aside by the agent for a more pressing task.
        BLOCKED: Started, waiting on something outside the agent: an unanswered
            `BlockingQuestion` or unfinished subtasks, read from the links.
        DONE: Terminal; the work is done.
        FAILED: Terminal; cannot be retried (a refusal, a truncation, an
            impossible task).
        CANCELLED: Terminal; stopped by a decision, possibly before it started.
    """

    QUEUED = "queued"
    IN_PROGRESS = "in_progress"
    SUSPENDED = "suspended"
    BLOCKED = "blocked"
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"


# Allowed status changes (ADR 0011 §2): from a status to the statuses it may move
# to. DONE and FAILED are reached only from IN_PROGRESS, where the agent works and
# writes the outcome; CANCELLED, a requester's decision, from any non-terminal
# status. A status to itself is not a change.
TASK_TRANSITIONS: Mapping[TaskStatus, frozenset[TaskStatus]] = {
    TaskStatus.QUEUED: frozenset({TaskStatus.IN_PROGRESS, TaskStatus.CANCELLED}),
    TaskStatus.IN_PROGRESS: frozenset(
        {
            TaskStatus.SUSPENDED,
            TaskStatus.BLOCKED,
            TaskStatus.DONE,
            TaskStatus.FAILED,
            TaskStatus.CANCELLED,
        }
    ),
    TaskStatus.SUSPENDED: frozenset({TaskStatus.IN_PROGRESS, TaskStatus.CANCELLED}),
    TaskStatus.BLOCKED: frozenset(
        {TaskStatus.IN_PROGRESS, TaskStatus.SUSPENDED, TaskStatus.CANCELLED}
    ),
    TaskStatus.DONE: frozenset(),
    TaskStatus.FAILED: frozenset(),
    TaskStatus.CANCELLED: frozenset(),
}

_STARTED_STATUSES = frozenset(
    {
        TaskStatus.IN_PROGRESS,
        TaskStatus.SUSPENDED,
        TaskStatus.BLOCKED,
        TaskStatus.DONE,
        TaskStatus.FAILED,
    }
)
_TERMINAL_STATUSES = frozenset(
    {TaskStatus.DONE, TaskStatus.FAILED, TaskStatus.CANCELLED}
)


def can_transition(current: TaskStatus, new: TaskStatus) -> bool:
    """Tell whether a task may move from one status to another.

    Args:
        current: The task's status before the change.
        new: The status to move to.

    Returns:
        True if `TASK_TRANSITIONS` allows the change; False otherwise, including
        for a status to itself and for any change from a terminal status.
    """
    return new in TASK_TRANSITIONS[current]


class Task(BaseModel):
    """One unit of work in an agent's queue (ADR 0011 §1).

    Every field is required, including the nullable ones: a missing key is a
    validation error, not a silent `None`.

    Model checks, at validation: `started_at` is None for `QUEUED`, set for
    `IN_PROGRESS`, `SUSPENDED`, `BLOCKED`, `DONE` and `FAILED`, either for
    `CANCELLED`; `completed_at` and `outcome` are set exactly for terminal
    statuses; `not_before` is strictly before `deadline` when both are set; a task
    is not its own parent. No other order between dates is checked: a deadline
    already past at creation is valid.

    Attributes:
        id: UUID.
        agent_id: The assignee, whose queue holds the task.
        requested_by: Id of the requesting agent, or "user"; the agent's own id
            for a task it gave itself.
        parent_task_id: The task this one was delegated from; None for a
            top-level task.
        project_id: The `Project` the task belongs to (v0.2); None otherwise.
        title: Short statement of what to do.
        description: What to do, in detail.
        status: Current `TaskStatus`.
        priority: `TaskPriority` level, agreed with the requester.
        rank: Order within the agent's priority level, ascending, at least 0.
        complexity: `TaskComplexity`, a routing input (ADR 0015).
        not_before: The task is not eligible before this time; None = now.
        deadline: Time by which the task should be done; None = no deadline.
        created_at: Creation time.
        started_at: First move to `IN_PROGRESS`; None before.
        completed_at: Move to a terminal status; None before.
        outcome: What was done, or why the task failed or was cancelled; None
            before a terminal status.
    """

    model_config = ConfigDict(hide_input_in_errors=True)

    id: str
    agent_id: str
    requested_by: str
    parent_task_id: str | None
    project_id: str | None
    title: str
    description: str
    status: TaskStatus
    priority: TaskPriority
    rank: Annotated[int, Field(ge=0)]
    complexity: TaskComplexity
    not_before: AwareDatetime | None
    deadline: AwareDatetime | None
    created_at: AwareDatetime
    started_at: AwareDatetime | None
    completed_at: AwareDatetime | None
    outcome: str | None

    @model_validator(mode="after")
    def _check_consistency(self) -> Self:
        # Constant messages: quoting a value would bypass `hide_input_in_errors`.
        # The first rule broken is the one reported.
        if self.status == TaskStatus.QUEUED and self.started_at is not None:
            raise ValueError("started_at must be None for a queued task")
        if self.status in _STARTED_STATUSES and self.started_at is None:
            raise ValueError(
                "started_at is required for in_progress, suspended, blocked, done "
                "and failed tasks"
            )
        closed = self.status in _TERMINAL_STATUSES
        if (self.completed_at is not None, self.outcome is not None) != (
            closed,
            closed,
        ):
            raise ValueError(
                "completed_at and outcome are required for done, failed and "
                "cancelled tasks, and must be None otherwise"
            )
        if (
            self.not_before is not None
            and self.deadline is not None
            and self.not_before >= self.deadline
        ):
            raise ValueError("not_before must be strictly before deadline")
        if self.parent_task_id == self.id:
            raise ValueError("a task cannot be its own parent")
        return self


class TaskDependency(BaseModel):
    """A prerequisite of a task: `task_id` cannot start before
    `depends_on_task_id` is `DONE` (ADR 0011 §4).

    One record per prerequisite, identified by the pair. The tasks may belong to
    different agents (delegation crosses queues). A task cannot depend on itself
    (checked at validation); a link that closes a longer cycle is rejected by the
    writer with `creates_cycle()`.

    Attributes:
        task_id: The task that waits.
        depends_on_task_id: The prerequisite task.
    """

    model_config = ConfigDict(hide_input_in_errors=True)

    task_id: str
    depends_on_task_id: str

    @model_validator(mode="after")
    def _check_not_itself(self) -> Self:
        if self.depends_on_task_id == self.task_id:
            raise ValueError("a task cannot depend on itself")
        return self


def creates_cycle(dependencies: Iterable[TaskDependency], new: TaskDependency) -> bool:
    """Tell whether adding a dependency would close a cycle.

    `new` closes a cycle exactly when its task is already reachable from its
    prerequisite by following the existing links: the prerequisite then already
    depends on the task, directly or through other tasks.

    Args:
        dependencies: The existing links, across every agent's tasks. Assumed
            acyclic, each one checked by this function when it was added.
        new: The link to add.

    Returns:
        True if adding `new` closes a cycle. False otherwise, including when `new`
        is already among `dependencies`.
    """
    prerequisites: dict[str, set[str]] = {}
    for link in dependencies:
        prerequisites.setdefault(link.task_id, set()).add(link.depends_on_task_id)
    # Iterative depth-first search: no recursion limit on long chains.
    seen: set[str] = set()
    to_visit = [new.depends_on_task_id]
    while to_visit:
        task_id = to_visit.pop()
        if task_id == new.task_id:
            return True
        if task_id not in seen:
            seen.add(task_id)
            to_visit.extend(prerequisites.get(task_id, ()))
    return False
