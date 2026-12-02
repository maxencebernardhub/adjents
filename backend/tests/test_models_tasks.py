"""Tests for task domain models and rules: Task, TaskDependency, TaskStatus, the
transition table and the cycle check (ADR 0011)."""

from collections.abc import Callable
from datetime import UTC, datetime
from itertools import product

import anthropic
import pytest
from pydantic import BaseModel, TypeAdapter, ValidationError

from adjents.tasks.models import (
    TASK_TRANSITIONS,
    Task,
    TaskComplexity,
    TaskDependency,
    TaskPriority,
    TaskStatus,
    can_transition,
    creates_cycle,
)

_CREATED_AT = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
_STARTED_AT = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
_COMPLETED_AT = datetime(2026, 12, 1, 11, 0, tzinfo=UTC)

# Content the error messages must never quote: a constant message is what keeps
# `hide_input_in_errors` effective for an error raised in a validator.
_SECRET = "SECRET-INPUT"
# Every input date of this module is in this year: a message quoting a date shows it.
_INPUT_YEAR = str(_CREATED_AT.year)


def make_task() -> Task:
    """A done subtask, so that every field holds a value."""
    return Task(
        id="task-002",
        agent_id="agent-002",
        requested_by="agent-001",
        parent_task_id="task-001",
        project_id="project-001",
        title="Draft the Q1 invoice batch",
        description="Prepare one invoice per client billed in Q1.",
        status=TaskStatus.DONE,
        priority="high",
        rank=0,
        complexity="medium",
        not_before=datetime(2026, 12, 1, 8, 0, tzinfo=UTC),
        deadline=datetime(2026, 12, 5, 18, 0, tzinfo=UTC),
        created_at=_CREATED_AT,
        started_at=_STARTED_AT,
        completed_at=_COMPLETED_AT,
        outcome="12 invoices drafted, ready for review.",
    )


def make_task_dependency() -> TaskDependency:
    return TaskDependency(task_id="task-002", depends_on_task_id="task-001")


def _validate_task(**overrides: object) -> Task:
    """Build a Task through validation (`model_copy(update=...)` skips it), with
    content the error messages must never quote."""
    return Task.model_validate(
        {
            **make_task().model_dump(),
            "id": f"{_SECRET}-id",
            "agent_id": f"{_SECRET}-agent",
            "requested_by": f"{_SECRET}-requester",
            "parent_task_id": f"{_SECRET}-parent",
            "project_id": f"{_SECRET}-project",
            "title": f"{_SECRET} title",
            "description": f"{_SECRET} description",
            **overrides,
        }
    )


def _error_fields(exc_info: pytest.ExceptionInfo[ValidationError]) -> set[object]:
    return {error["loc"][0] for error in exc_info.value.errors()}


def _assert_model_error(
    exc_info: pytest.ExceptionInfo[ValidationError], mentions: str
) -> None:
    """One error, located at the model (a rule across fields), naming the rule and
    quoting no input: no sentinel, and no date."""
    errors = exc_info.value.errors()
    assert [(error["loc"], error["type"]) for error in errors] == [((), "value_error")]
    assert mentions in errors[0]["msg"]
    assert _SECRET not in str(exc_info.value)
    assert _INPUT_YEAR not in str(exc_info.value)


# --- TaskStatus ---


def test_task_status_all_values() -> None:
    assert {status.name: status.value for status in TaskStatus} == {
        "QUEUED": "queued",
        "IN_PROGRESS": "in_progress",
        "SUSPENDED": "suspended",
        "BLOCKED": "blocked",
        "DONE": "done",
        "FAILED": "failed",
        "CANCELLED": "cancelled",
    }


def test_task_status_is_str_enum() -> None:
    assert isinstance(TaskStatus.QUEUED, str)


# --- Transitions ---

_QUEUED = TaskStatus.QUEUED
_IN_PROGRESS = TaskStatus.IN_PROGRESS
_SUSPENDED = TaskStatus.SUSPENDED
_BLOCKED = TaskStatus.BLOCKED
_DONE = TaskStatus.DONE
_FAILED = TaskStatus.FAILED
_CANCELLED = TaskStatus.CANCELLED

# ADR 0011 §2.
_EXPECTED_TRANSITIONS: dict[TaskStatus, frozenset[TaskStatus]] = {
    _QUEUED: frozenset({_IN_PROGRESS, _CANCELLED}),
    _IN_PROGRESS: frozenset({_SUSPENDED, _BLOCKED, _DONE, _FAILED, _CANCELLED}),
    _SUSPENDED: frozenset({_IN_PROGRESS, _CANCELLED}),
    _BLOCKED: frozenset({_IN_PROGRESS, _SUSPENDED, _CANCELLED}),
    _DONE: frozenset(),
    _FAILED: frozenset(),
    _CANCELLED: frozenset(),
}
_PAIRS = list(product(TaskStatus, TaskStatus))
_ALLOWED_PAIRS = [(a, b) for a, b in _PAIRS if b in _EXPECTED_TRANSITIONS[a]]
_REFUSED_PAIRS = [(a, b) for a, b in _PAIRS if b not in _EXPECTED_TRANSITIONS[a]]


def _id(value: object) -> str:
    """Test id: a factory's name without `make_`, any other value as a string."""
    return getattr(value, "__name__", str(value)).removeprefix("make_")


def test_transition_table_is_the_adr_table() -> None:
    assert TASK_TRANSITIONS == _EXPECTED_TRANSITIONS


def test_transition_pair_counts() -> None:
    """12 allowed pairs out of 49; the 37 others include the 7 status-to-itself
    pairs and every pair leaving a terminal status."""
    assert (len(_ALLOWED_PAIRS), len(_REFUSED_PAIRS)) == (12, 37)


@pytest.mark.parametrize(("current", "new"), _ALLOWED_PAIRS, ids=_id)
def test_can_transition_allows(current: TaskStatus, new: TaskStatus) -> None:
    assert can_transition(current, new) is True


@pytest.mark.parametrize(("current", "new"), _REFUSED_PAIRS, ids=_id)
def test_can_transition_refuses(current: TaskStatus, new: TaskStatus) -> None:
    """Status to itself, leaving a terminal status, back to queued, and closing or
    blocking a task without going through in_progress."""
    assert can_transition(current, new) is False


# --- Task ---


def test_task_valid() -> None:
    task = make_task()
    assert task.status == TaskStatus.DONE
    assert task.outcome is not None


def test_task_queued_with_no_optional_value() -> None:
    """A top-level task from the user, not started, without dates or project."""
    task = _validate_task(
        requested_by="user",
        parent_task_id=None,
        project_id=None,
        status=_QUEUED,
        not_before=None,
        deadline=None,
        started_at=None,
        completed_at=None,
        outcome=None,
    )
    assert task.status == _QUEUED
    assert task.started_at is None


def test_task_dates_are_not_ordered() -> None:
    """No order check between dates other than `not_before` / `deadline`: a deadline
    already past at creation is valid (what to do is the loop's policy)."""
    task = _validate_task(
        not_before=None,
        deadline=datetime(2026, 11, 1, tzinfo=UTC),
        completed_at=datetime(2026, 11, 2, tzinfo=UTC),
    )
    assert task.deadline is not None
    assert task.deadline < task.created_at


# --- Task: lifecycle checks (status, started_at, completed_at, outcome) ---

_STARTED_STATUSES = {_IN_PROGRESS, _SUSPENDED, _BLOCKED, _DONE, _FAILED}
_TERMINAL_STATUSES = {_DONE, _FAILED, _CANCELLED}


def _validate_lifecycle(
    status: TaskStatus, *, started: bool, completed: bool, with_outcome: bool
) -> Task:
    return _validate_task(
        status=status,
        started_at=_STARTED_AT if started else None,
        completed_at=_COMPLETED_AT if completed else None,
        outcome=f"{_SECRET} outcome" if with_outcome else None,
    )


# `started_at` by status; `completed_at` and `outcome` consistent with the status.
_ACCEPTED_STARTS = [(s, s in _STARTED_STATUSES) for s in TaskStatus] + [
    (_CANCELLED, True)
]
_REFUSED_STARTS = [
    (s, s not in _STARTED_STATUSES) for s in TaskStatus if s != _CANCELLED
]


@pytest.mark.parametrize(("status", "started"), _ACCEPTED_STARTS, ids=_id)
def test_task_accepts_started_at_consistent_with_status(
    status: TaskStatus, started: bool
) -> None:
    """None for queued; set once started; either for cancelled (a task can be
    cancelled before it starts)."""
    closed = status in _TERMINAL_STATUSES
    task = _validate_lifecycle(
        status, started=started, completed=closed, with_outcome=closed
    )
    assert (task.started_at is not None) is started


@pytest.mark.parametrize(("status", "started"), _REFUSED_STARTS, ids=_id)
def test_task_rejects_started_at_inconsistent_with_status(
    status: TaskStatus, started: bool
) -> None:
    closed = status in _TERMINAL_STATUSES
    with pytest.raises(ValidationError) as exc_info:
        _validate_lifecycle(
            status, started=started, completed=closed, with_outcome=closed
        )
    _assert_model_error(exc_info, "started_at")


# (status, completed_at set, outcome set); `started_at` consistent with the status.
_CLOSURES = [
    (status, completed, with_outcome)
    for status in TaskStatus
    for completed in (True, False)
    for with_outcome in (True, False)
]
_ACCEPTED_CLOSURES = [
    c for c in _CLOSURES if c[1] == c[2] == (c[0] in _TERMINAL_STATUSES)
]
_REFUSED_CLOSURES = [c for c in _CLOSURES if c not in _ACCEPTED_CLOSURES]


@pytest.mark.parametrize(
    ("status", "completed", "with_outcome"), _ACCEPTED_CLOSURES, ids=_id
)
def test_task_accepts_closure_consistent_with_status(
    status: TaskStatus, completed: bool, with_outcome: bool
) -> None:
    """`completed_at` and `outcome` are set exactly for terminal statuses."""
    task = _validate_lifecycle(
        status,
        started=status != _QUEUED,
        completed=completed,
        with_outcome=with_outcome,
    )
    assert (task.completed_at is not None, task.outcome is not None) == (
        completed,
        with_outcome,
    )


@pytest.mark.parametrize(
    ("status", "completed", "with_outcome"), _REFUSED_CLOSURES, ids=_id
)
def test_task_rejects_closure_inconsistent_with_status(
    status: TaskStatus, completed: bool, with_outcome: bool
) -> None:
    with pytest.raises(ValidationError) as exc_info:
        _validate_lifecycle(
            status,
            started=status != _QUEUED,
            completed=completed,
            with_outcome=with_outcome,
        )
    _assert_model_error(exc_info, "completed_at and outcome")


def test_lifecycle_case_counts() -> None:
    assert (len(_ACCEPTED_STARTS), len(_REFUSED_STARTS)) == (8, 6)
    assert (len(_ACCEPTED_CLOSURES), len(_REFUSED_CLOSURES)) == (7, 21)


# --- Task: not_before / deadline, parent ---

_EARLY = datetime(2026, 12, 2, 9, 0, tzinfo=UTC)
_LATE = datetime(2026, 12, 3, 9, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("not_before", "deadline"),
    [(None, None), (_EARLY, None), (None, _LATE), (_EARLY, _LATE)],
    ids=["neither", "not_before_only", "deadline_only", "before"],
)
def test_task_accepts_not_before_before_deadline(
    not_before: datetime | None, deadline: datetime | None
) -> None:
    task = _validate_task(not_before=not_before, deadline=deadline)
    assert (task.not_before, task.deadline) == (not_before, deadline)


@pytest.mark.parametrize(
    ("not_before", "deadline"),
    [(_EARLY, _EARLY), (_LATE, _EARLY)],
    ids=["equal", "after"],
)
def test_task_rejects_not_before_not_before_deadline(
    not_before: datetime, deadline: datetime
) -> None:
    """Strictly before: an equal deadline leaves no time to do the task."""
    with pytest.raises(ValidationError) as exc_info:
        _validate_task(not_before=not_before, deadline=deadline)
    _assert_model_error(exc_info, "not_before")


def test_task_rejects_itself_as_parent() -> None:
    with pytest.raises(ValidationError) as exc_info:
        _validate_task(id=f"{_SECRET}-id", parent_task_id=f"{_SECRET}-id")
    _assert_model_error(exc_info, "own parent")


# --- Task: rank, priority, complexity ---


@pytest.mark.parametrize("rank", [0, 1, 10_000])
def test_task_accepts_non_negative_rank(rank: int) -> None:
    assert _validate_task(rank=rank).rank == rank


def test_task_rejects_negative_rank() -> None:
    with pytest.raises(ValidationError) as exc_info:
        _validate_task(rank=-1)
    assert _error_fields(exc_info) == {"rank"}


_PRIORITIES = ["low", "normal", "high", "urgent"]
_COMPLEXITIES = ["low", "medium", "high"]


@pytest.mark.parametrize("priority", _PRIORITIES)
def test_task_accepts_every_priority(priority: str) -> None:
    assert _validate_task(priority=priority).priority == priority


@pytest.mark.parametrize("priority", ["critical", "URGENT", "Normal", ""])
def test_task_rejects_unknown_priority(priority: str) -> None:
    with pytest.raises(ValidationError) as exc_info:
        _validate_task(priority=priority)
    assert _error_fields(exc_info) == {"priority"}


@pytest.mark.parametrize("complexity", _COMPLEXITIES)
def test_task_accepts_every_complexity(complexity: str) -> None:
    assert _validate_task(complexity=complexity).complexity == complexity


@pytest.mark.parametrize("complexity", ["extreme", "Medium", "normal", ""])
def test_task_rejects_unknown_complexity(complexity: str) -> None:
    with pytest.raises(ValidationError) as exc_info:
        _validate_task(complexity=complexity)
    assert _error_fields(exc_info) == {"complexity"}


# --- Task: JSON Schema of the values an LLM produces ---

_LLM_VALUE_FIELDS = [
    ("priority", TypeAdapter(TaskPriority), _PRIORITIES),
    ("complexity", TypeAdapter(TaskComplexity), _COMPLEXITIES),
]
_LLM_IDS = [field for field, _, _ in _LLM_VALUE_FIELDS]


def _expected_field_schema(
    field: str, alias: TypeAdapter[str], values: list[str]
) -> dict[str, object]:
    description = alias.json_schema()["description"]
    assert isinstance(description, str) and description
    return {
        "type": "string",
        "enum": values,
        "description": description,
        "title": field.title(),
    }


@pytest.mark.parametrize(("field", "alias", "values"), _LLM_VALUE_FIELDS, ids=_LLM_IDS)
def test_task_schema_inlines_the_enum_with_the_alias_description(
    field: str, alias: TypeAdapter[str], values: list[str]
) -> None:
    """An inline `enum`, not a `$ref`; the alias description reaches the field (a
    description on the field itself would replace it)."""
    schema = Task.model_json_schema()["properties"][field]
    assert schema == _expected_field_schema(field, alias, values)


@pytest.mark.parametrize(("field", "alias", "values"), _LLM_VALUE_FIELDS, ids=_LLM_IDS)
def test_task_enum_and_description_survive_the_structured_output_transform(
    field: str, alias: TypeAdapter[str], values: list[str]
) -> None:
    """Why `Literal` aliases: the Anthropic SDK keeps an inline `enum` and its
    description in the schema it sends, so generation is constrained to the values
    and the model reads what they mean."""
    schema = anthropic.transform_schema(Task)["properties"][field]
    assert schema == _expected_field_schema(field, alias, values)


# --- TaskDependency ---


def test_task_dependency_valid() -> None:
    dependency = make_task_dependency()
    assert (dependency.task_id, dependency.depends_on_task_id) == (
        "task-002",
        "task-001",
    )


def test_task_dependency_rejects_itself() -> None:
    with pytest.raises(ValidationError) as exc_info:
        TaskDependency(task_id=f"{_SECRET}-id", depends_on_task_id=f"{_SECRET}-id")
    _assert_model_error(exc_info, "depend on itself")


# --- creates_cycle ---

# (task, prerequisite) pairs: ("A", "B") means A depends on B.
_Link = tuple[str, str]


def _links(*pairs: _Link) -> list[TaskDependency]:
    return [TaskDependency(task_id=t, depends_on_task_id=p) for t, p in pairs]


@pytest.mark.parametrize(
    ("existing", "new"),
    [
        ([("A", "B")], ("B", "A")),
        ([("A", "B"), ("B", "C")], ("C", "A")),
        ([("A", "B"), ("B", "C"), ("C", "D")], ("D", "A")),
        ([("A", "B"), ("A", "C"), ("C", "D")], ("D", "A")),
    ],
    ids=["direct", "indirect", "through_several_tasks", "through_a_branch"],
)
def test_creates_cycle_detects_a_cycle(existing: list[_Link], new: _Link) -> None:
    assert creates_cycle(_links(*existing), _links(new)[0]) is True


@pytest.mark.parametrize(
    ("existing", "new"),
    [
        ([], ("A", "B")),
        ([("A", "B")], ("B", "C")),
        ([("A", "B")], ("C", "D")),
        ([("A", "B"), ("B", "C")], ("A", "C")),
        ([("A", "B"), ("A", "C"), ("B", "D"), ("C", "D")], ("A", "D")),
        ([("A", "B")], ("A", "B")),
    ],
    ids=[
        "empty",
        "chain_extended",
        "unrelated",
        "shortcut",
        "shared_prerequisite",
        "already_present",
    ],
)
def test_creates_cycle_accepts_an_acyclic_link(
    existing: list[_Link], new: _Link
) -> None:
    """A shared prerequisite or a shortcut is not a cycle; a link already present
    adds none."""
    assert creates_cycle(_links(*existing), _links(new)[0]) is False


# --- Contracts shared by every model of the module ---

_FACTORIES: list[Callable[[], BaseModel]] = [make_task, make_task_dependency]
_FIELDS = [
    (factory, field) for factory in _FACTORIES for field in type(factory()).model_fields
]
_DATETIME_FIELDS = [
    (make_task, field)
    for field in ("not_before", "deadline", "created_at", "started_at", "completed_at")
]
# A free-text field per model, where user or LLM content lands. `TaskDependency`
# holds ids only.
_CONTENT_FIELDS = [(make_task, "description")]


@pytest.mark.parametrize(("factory", "field"), _FIELDS, ids=_id)
def test_every_field_is_required(factory: Callable[[], BaseModel], field: str) -> None:
    """Nullable fields included: a JSON that omits a key fails instead of
    defaulting to None."""
    data = factory().model_dump()
    del data[field]
    with pytest.raises(ValidationError) as exc_info:
        type(factory()).model_validate(data)
    errors = exc_info.value.errors()
    assert [(error["loc"], error["type"]) for error in errors] == [
        ((field,), "missing")
    ]


@pytest.mark.parametrize("factory", _FACTORIES, ids=_id)
def test_json_mode_roundtrip(factory: Callable[[], BaseModel]) -> None:
    """The path of the API and the WebSocket: through JSON text, not Python
    objects."""
    model = factory()
    assert type(model).model_validate_json(model.model_dump_json()) == model


@pytest.mark.parametrize(("factory", "field"), _DATETIME_FIELDS, ids=_id)
def test_naive_datetime_is_rejected(
    factory: Callable[[], BaseModel], field: str
) -> None:
    data = {**factory().model_dump(), field: datetime(2026, 12, 1, 10, 0)}
    with pytest.raises(ValidationError) as exc_info:
        type(factory()).model_validate(data)
    errors = exc_info.value.errors()
    assert [(error["loc"], error["type"]) for error in errors] == [
        ((field,), "timezone_aware")
    ]


@pytest.mark.parametrize(("factory", "field"), _CONTENT_FIELDS, ids=_id)
def test_validation_error_hides_the_input(
    factory: Callable[[], BaseModel], field: str
) -> None:
    """Error messages reach exceptions and logs: they name the field, never the
    value."""
    data = {**factory().model_dump(), field: [_SECRET]}
    with pytest.raises(ValidationError) as exc_info:
        type(factory()).model_validate(data)
    assert field in str(exc_info.value)
    assert _SECRET not in str(exc_info.value)
