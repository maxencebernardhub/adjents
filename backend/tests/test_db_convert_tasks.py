"""Tests for db.convert.tasks: Task and TaskDependency ↔ SQLModel table roundtrips."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta, timezone

import pytest
from pydantic import ValidationError
from sqlalchemy import text
from sqlmodel.ext.asyncio.session import AsyncSession

from adjents.db.convert.tasks import (
    task_dependency_from_table,
    task_dependency_to_table,
    task_from_table,
    task_to_table,
)
from adjents.db.tables import TaskDependencyTable, TaskTable
from adjents.tasks.models import Task, TaskDependency, TaskStatus


def make_done_task() -> Task:
    """A done subtask: every nullable field holds a value."""
    return Task(
        id="task-002",
        agent_id="agent-002",
        requested_by="agent-001",
        parent_task_id="task-001",
        project_id="project-001",
        title="Draft the Q1 invoice batch",
        description="Prepare one invoice per client billed in Q1.",
        status=TaskStatus.DONE,
        priority="urgent",
        rank=3,
        complexity="high",
        not_before=datetime(2026, 12, 1, 8, 0, tzinfo=UTC),
        deadline=datetime(2026, 12, 5, 18, 0, tzinfo=UTC),
        created_at=datetime(2026, 12, 1, 7, 0, tzinfo=UTC),
        started_at=datetime(2026, 12, 1, 10, 0, tzinfo=UTC),
        completed_at=datetime(2026, 12, 1, 11, 0, tzinfo=UTC),
        outcome="12 invoices drafted, ready for review.",
    )


def make_queued_task() -> Task:
    """A queued top-level task from the user: every nullable field is None."""
    return Task(
        id="task-003",
        agent_id="agent-001",
        requested_by="user",
        parent_task_id=None,
        project_id=None,
        title="Review the pricing page",
        description="Check prices against the new offer.",
        status=TaskStatus.QUEUED,
        priority="low",
        rank=0,
        complexity="low",
        not_before=None,
        deadline=None,
        created_at=datetime(2026, 12, 1, 9, 0, tzinfo=UTC),
        started_at=None,
        completed_at=None,
        outcome=None,
    )


async def _store_and_reload_task(session: AsyncSession, task: Task) -> Task:
    session.add(task_to_table(task))
    await session.commit()
    stored = await session.get(TaskTable, task.id, populate_existing=True)
    assert stored is not None
    return task_from_table(stored)


async def _corrupt(session: AsyncSession, statement: str) -> None:
    """Change a committed row behind the ORM's back, as another writer would."""
    conn = await session.connection()
    await conn.execute(text(statement))
    await session.commit()


# --- Task ---


@pytest.mark.parametrize(
    "factory", [make_done_task, make_queued_task], ids=["every_value", "every_none"]
)
async def test_task_roundtrip(
    async_session: AsyncSession, factory: Callable[[], Task]
) -> None:
    task = factory()
    assert await _store_and_reload_task(async_session, task) == task


async def test_task_dates_keep_their_utc_offset(async_session: AsyncSession) -> None:
    """Stored as ISO text with the offset (`db/tables.py`). `==` on aware datetimes
    compares instants, so the roundtrip test alone would miss a lost offset."""
    plus_two = timezone(timedelta(hours=2))
    task = Task.model_validate(
        {
            **make_done_task().model_dump(),
            "created_at": datetime(2026, 12, 1, 9, 0, tzinfo=plus_two),
            "deadline": datetime(2026, 12, 5, 18, 0, tzinfo=plus_two),
        }
    )
    restored = await _store_and_reload_task(async_session, task)
    assert restored.created_at.isoformat() == "2026-12-01T09:00:00+02:00"
    assert restored.deadline is not None
    assert restored.deadline.isoformat() == "2026-12-05T18:00:00+02:00"


async def test_task_status_is_stored_as_its_value(async_session: AsyncSession) -> None:
    """Enums are stored as their value (package docstring), not as the member name."""
    async_session.add(task_to_table(make_done_task()))
    await async_session.commit()
    conn = await async_session.connection()
    stored = (
        await conn.execute(text("SELECT status, priority, complexity FROM tasks"))
    ).one()
    assert tuple(stored) == ("done", "urgent", "high")


# --- Malformed rows: the roundtrip reads must reach SQLite ---


async def test_task_from_table_rejects_unknown_status_stored_in_sqlite(
    async_session: AsyncSession,
) -> None:
    """Guards the roundtrip read pattern: a read served from the session, not from
    SQLite, would return the row as added and this test would not raise."""
    task = make_queued_task()
    async_session.add(task_to_table(task))
    await async_session.commit()
    await _corrupt(async_session, "UPDATE tasks SET status = 'flying'")

    stored = await async_session.get(TaskTable, task.id, populate_existing=True)
    assert stored is not None
    with pytest.raises(ValueError, match="flying"):
        task_from_table(stored)


@pytest.mark.parametrize("column", ["priority", "complexity"])
async def test_task_from_table_rejects_unknown_literal_stored_in_sqlite(
    async_session: AsyncSession, column: str
) -> None:
    """The columns are plain text: the domain model, not the conversion, rejects a
    value outside the `Literal` (and keeps it out of the message)."""
    task = make_queued_task()
    async_session.add(task_to_table(task))
    await async_session.commit()
    await _corrupt(async_session, f"UPDATE tasks SET {column} = 'extreme'")

    stored = await async_session.get(TaskTable, task.id, populate_existing=True)
    assert stored is not None
    with pytest.raises(ValidationError) as exc_info:
        task_from_table(stored)
    errors = exc_info.value.errors()
    assert [(error["loc"], error["type"]) for error in errors] == [
        ((column,), "literal_error")
    ]
    assert "extreme" not in str(exc_info.value)


# --- TaskDependency ---


async def test_task_dependency_roundtrip(async_session: AsyncSession) -> None:
    """Keyed by the pair: read back with a `(task_id, depends_on_task_id)` tuple."""
    dependency = TaskDependency(task_id="task-002", depends_on_task_id="task-001")
    async_session.add(task_dependency_to_table(dependency))
    await async_session.commit()

    stored = await async_session.get(
        TaskDependencyTable, ("task-002", "task-001"), populate_existing=True
    )
    assert stored is not None
    assert task_dependency_from_table(stored) == dependency


async def test_task_dependency_from_table_rejects_a_self_dependency_stored_in_sqlite(
    async_session: AsyncSession,
) -> None:
    """The table has no check constraint: the domain model rejects the row."""
    dependency = TaskDependency(task_id="task-002", depends_on_task_id="task-001")
    async_session.add(task_dependency_to_table(dependency))
    await async_session.commit()
    await _corrupt(
        async_session, "UPDATE task_dependencies SET depends_on_task_id = 'task-002'"
    )

    stored = await async_session.get(
        TaskDependencyTable, ("task-002", "task-002"), populate_existing=True
    )
    assert stored is not None
    with pytest.raises(ValidationError):
        task_dependency_from_table(stored)
