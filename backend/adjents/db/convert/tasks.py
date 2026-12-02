"""Conversions for the task domain models (`tasks/models.py`).

`Task` and `TaskDependency` ↔ their tables, following the conventions of the
`adjents.db.convert` package docstring: `status` stored as its `TaskStatus` value,
`priority` and `complexity` as their `Literal` values (read back with `cast`, the
model validates them), datetimes as ISO 8601 strings.

Place in the flow: no production code calls these functions yet; the agent loop will
(ADR 0011 §7). Callers import them from `adjents.db.convert`.

Entry points: `task_*`, `task_dependency_*` (`_to_table()` / `_from_table()`).

Related ADRs: 0002 (domain models vs tables), 0011 (task entity and queue).
"""

from datetime import datetime
from typing import cast

from adjents.db.tables import TaskDependencyTable, TaskTable
from adjents.tasks.models import (
    Task,
    TaskComplexity,
    TaskDependency,
    TaskPriority,
    TaskStatus,
)


def _optional_iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _optional_datetime(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value is not None else None


# --- Task ---


def task_to_table(task: Task) -> TaskTable:
    return TaskTable(
        id=task.id,
        agent_id=task.agent_id,
        requested_by=task.requested_by,
        parent_task_id=task.parent_task_id,
        project_id=task.project_id,
        title=task.title,
        description=task.description,
        status=str(task.status),
        priority=task.priority,
        rank=task.rank,
        complexity=task.complexity,
        not_before=_optional_iso(task.not_before),
        deadline=_optional_iso(task.deadline),
        created_at=task.created_at.isoformat(),
        started_at=_optional_iso(task.started_at),
        completed_at=_optional_iso(task.completed_at),
        outcome=task.outcome,
    )


def task_from_table(row: TaskTable) -> Task:
    return Task(
        id=row.id,
        agent_id=row.agent_id,
        requested_by=row.requested_by,
        parent_task_id=row.parent_task_id,
        project_id=row.project_id,
        title=row.title,
        description=row.description,
        status=TaskStatus(row.status),
        priority=cast(TaskPriority, row.priority),
        rank=row.rank,
        complexity=cast(TaskComplexity, row.complexity),
        not_before=_optional_datetime(row.not_before),
        deadline=_optional_datetime(row.deadline),
        created_at=datetime.fromisoformat(row.created_at),
        started_at=_optional_datetime(row.started_at),
        completed_at=_optional_datetime(row.completed_at),
        outcome=row.outcome,
    )


# --- TaskDependency ---


def task_dependency_to_table(dependency: TaskDependency) -> TaskDependencyTable:
    return TaskDependencyTable(
        task_id=dependency.task_id,
        depends_on_task_id=dependency.depends_on_task_id,
    )


def task_dependency_from_table(row: TaskDependencyTable) -> TaskDependency:
    return TaskDependency(
        task_id=row.task_id,
        depends_on_task_id=row.depends_on_task_id,
    )
