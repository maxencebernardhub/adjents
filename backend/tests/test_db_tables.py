"""Tests for db.tables: the 14 tables, their schema against the domain, constraints."""

import hashlib
import types
from typing import Any, Union, get_args, get_origin

import pytest
from pydantic import BaseModel
from sqlalchemy import inspect
from sqlalchemy.dialects import sqlite
from sqlalchemy.exc import IntegrityError
from sqlalchemy.schema import CreateTable
from sqlmodel import SQLModel
from sqlmodel.ext.asyncio.session import AsyncSession

from adjents.agents.models import AgentSpec, AgentState, BlockingQuestion, Skill
from adjents.db.tables import (
    SCHEMA_VERSION,
    AgentSpecTable,
    AgentStateTable,
    AgentValidationRecordTable,
    BlockingQuestionTable,
    BusinessContextTable,
    ConversationTable,
    DeliverableTable,
    MemoryTable,
    MessageTable,
    ProjectTable,
    SkillTable,
    TaskDependencyTable,
    TaskTable,
    ValidationSessionTable,
)
from adjents.deliverables.models import Deliverable
from adjents.generator.models import BusinessContext
from adjents.generator.team_setup import AgentValidationRecord, ValidationSession
from adjents.memory.models import Memory
from adjents.messaging.models import Conversation, Message
from adjents.projects.models import Project
from adjents.tasks.models import Task, TaskDependency

_NOW = "2026-05-20T10:00:00+00:00"

# One complete, valid row per table, as `db/convert` would build it.
_VALID_ROWS: dict[type[SQLModel], dict[str, Any]] = {
    AgentSpecTable: {
        "id": "agent-001",
        "name": "Finance Lead",
        "level": 1,
        "parent_id": "agent-000",
        "domain": "Finance",
        "role_description": "Manages all financial operations.",
        "responsibilities": '["Invoicing"]',
        "skill_ids": '["skill-001"]',
        "escalation_rules": "[]",
        "reasoning_tier": "medium",
        "scheduler_interval_seconds": 900,
        "work_hours": "09:00-18:00",
        "is_paused": True,
        "visual_character": "character_analyst",
        "created_at": _NOW,
    },
    AgentStateTable: {
        "agent_id": "agent-001",
        "status": "paused",
        "meeting_with": "[]",
        "updated_at": _NOW,
    },
    SkillTable: {
        "id": "skill-001",
        "name": "Draft invoice",
        "description": "Generates a PDF invoice.",
        "inputs": '["Client name"]',
        "outputs": "[]",
        "requires_human_review": True,
    },
    MessageTable: {
        "id": "msg-001",
        "from_agent": "agent-001",
        "to_agent": "user",
        "content": "Invoice batch ready.",
        "metadata_json": "{}",
        "parent_message_id": None,
        "created_at": _NOW,
    },
    ConversationTable: {
        "id": "conv-001",
        "participant_agents": '["agent-001"]',
        "message_ids": '["msg-001"]',
        "started_at": _NOW,
    },
    MemoryTable: {
        "id": "mem-001",
        "agent_id": None,
        "content": "Company: Acme Corp.",
        "metadata_json": "{}",
        "created_at": _NOW,
    },
    DeliverableTable: {
        "id": "del-001",
        "agent_id": "agent-001",
        "project_id": None,
        "task_id": None,
        "title": "Daily ops note",
        "file_path": "agent-001/2026-05-20_daily-ops.md",
        "created_at": _NOW,
    },
    ProjectTable: {
        "id": "proj-001",
        "title": "Website redesign",
        "objective": "Build a new public website.",
        "deliverable_descriptions": "[]",
        "deadline": None,
        "lead_agent_id": "agent-001",
        "contributor_agent_ids": "[]",
        "status": "active",
        "created_at": _NOW,
    },
    BlockingQuestionTable: {
        "id": "bq-001",
        "agent_id": "agent-001",
        "task_id": "task-001",
        "question": "Approve the Q3 budget?",
        "context": None,
        "answered": False,
        "answer": None,
        "created_at": _NOW,
        "answered_at": None,
    },
    BusinessContextTable: {
        "id": "bc-001",
        "conversation_id": "conv-001",
        "business_name": None,
        "founder_name": "Alex Chen",
        "language": "fr",
        "core_activity": "Freelance UX designer",
        "legal_status": None,
        "target_clients": "[]",
        "domains_with_human_coverage": "[]",
        "domains_to_staff": '["Finance"]',
        "tasks_to_delegate": "[]",
        "tasks_user_keeps": "[]",
        "financial_goals": None,
        "existing_tools": "[]",
        "autonomy_preference": "Validation required for external comms",
        "user_availability": None,
        "additional_context": None,
        "created_at": _NOW,
    },
    ValidationSessionTable: {
        "id": "vs-001",
        "started_at": _NOW,
        "completed_at": None,
        "skipped": False,
    },
    AgentValidationRecordTable: {
        "id": "avr-001",
        "session_id": "vs-001",
        "root_agent_id": "agent-001",
        "status": "pending",
        "active_agent_id": None,
        "active_conversation_id": None,
        "navigation_stack": "[]",
        "conversation_ids": "[]",
        "visited_agent_ids": "[]",
        "validated_at": None,
    },
    TaskTable: {
        "id": "task-001",
        "agent_id": "agent-001",
        "requested_by": "user",
        "parent_task_id": None,
        "project_id": None,
        "title": "Draft the Q1 invoice batch",
        "description": "Prepare one invoice per client billed in Q1.",
        "status": "queued",
        "priority": "normal",
        "rank": 0,
        "complexity": "medium",
        "not_before": None,
        "deadline": None,
        "created_at": _NOW,
        "started_at": None,
        "completed_at": None,
        "outcome": None,
    },
    TaskDependencyTable: {
        "task_id": "task-002",
        "depends_on_task_id": "task-001",
    },
}

# Domain model mirrored by each table, and the field names that differ.
_MIRRORS: list[tuple[type[BaseModel], type[SQLModel], dict[str, str]]] = [
    (AgentSpec, AgentSpecTable, {}),
    (AgentState, AgentStateTable, {}),
    (Skill, SkillTable, {}),
    (Message, MessageTable, {"metadata": "metadata_json"}),
    (Conversation, ConversationTable, {}),
    (Memory, MemoryTable, {"metadata": "metadata_json"}),
    (Deliverable, DeliverableTable, {}),
    (Project, ProjectTable, {}),
    (BlockingQuestion, BlockingQuestionTable, {}),
    (BusinessContext, BusinessContextTable, {}),
    (ValidationSession, ValidationSessionTable, {}),
    (AgentValidationRecord, AgentValidationRecordTable, {}),
    (Task, TaskTable, {}),
    (TaskDependency, TaskDependencyTable, {}),
]


def _required_columns() -> list[tuple[type[SQLModel], str]]:
    """Every `NOT NULL` column that is not the primary key, per table."""
    return [
        (table, column.name)
        for table in _VALID_ROWS
        for column in table.__table__.columns  # type: ignore[attr-defined]
        if not column.nullable and not column.primary_key
    ]


def _is_nullable(annotation: Any) -> bool:
    # `str | None` is a `types.UnionType`, but `Annotated[str, ...] | None` (e.g.
    # `WorkHours | None`) is a `typing.Union`.
    return get_origin(annotation) in (Union, types.UnionType) and type(
        None
    ) in get_args(annotation)


# --- Tables ---


async def test_all_tables_exist(async_session: AsyncSession) -> None:
    """`create_all` creates exactly the 14 tables, one per domain model."""
    conn = await async_session.connection()
    names = await conn.run_sync(lambda sync: inspect(sync).get_table_names())
    assert set(names) == {
        "agent_specs",
        "agent_states",
        "skills",
        "messages",
        "conversations",
        "memories",
        "deliverables",
        "projects",
        "blocking_questions",
        "business_contexts",
        "validation_sessions",
        "agent_validation_records",
        "tasks",
        "task_dependencies",
    }


async def test_task_dependencies_are_keyed_by_the_pair(
    async_session: AsyncSession,
) -> None:
    """A task may have several prerequisites; the same pair twice is refused. The
    generic `NOT NULL` tests skip key columns: both are checked here."""
    columns = TaskDependencyTable.__table__.columns  # type: ignore[attr-defined]
    assert [c.name for c in columns if c.primary_key] == [
        "task_id",
        "depends_on_task_id",
    ]
    assert not any(c.nullable for c in columns)
    async_session.add(TaskDependencyTable(task_id="A", depends_on_task_id="B"))
    async_session.add(TaskDependencyTable(task_id="A", depends_on_task_id="C"))
    await async_session.commit()
    async_session.add(TaskDependencyTable(task_id="A", depends_on_task_id="B"))
    with pytest.raises(IntegrityError, match="UNIQUE"):
        await async_session.commit()


async def test_business_contexts_allow_one_row_per_conversation(
    async_session: AsyncSession,
) -> None:
    """One interview gives one context: SQLite refuses a second row for the same
    conversation, whatever the writer; another conversation is accepted."""
    row = _VALID_ROWS[BusinessContextTable]
    async_session.add(BusinessContextTable(**row))
    async_session.add(
        BusinessContextTable(**{**row, "id": "bc-002", "conversation_id": "conv-002"})
    )
    await async_session.commit()
    async_session.add(BusinessContextTable(**{**row, "id": "bc-003"}))
    with pytest.raises(
        IntegrityError,
        match="UNIQUE constraint failed: business_contexts.conversation_id",
    ):
        await async_session.commit()


# --- Schema drift (ADR 0002) ---


@pytest.mark.parametrize(
    ("domain", "table", "renames"),
    _MIRRORS,
    ids=[table.__name__ for _, table, _ in _MIRRORS],
)
def test_table_columns_mirror_domain_fields(
    domain: type[BaseModel], table: type[SQLModel], renames: dict[str, str]
) -> None:
    """Same fields, same nullability; a field added on one side only fails here."""
    domain_fields = {
        renames.get(name, name): _is_nullable(field.annotation)
        for name, field in domain.model_fields.items()
    }
    columns = {
        column.name: column.nullable
        for column in table.__table__.columns  # type: ignore[attr-defined]
    }
    assert columns == domain_fields


# --- Constraints ---


@pytest.mark.parametrize(
    "table", list(_VALID_ROWS), ids=[table.__name__ for table in _VALID_ROWS]
)
def test_valid_row_names_every_column(table: type[SQLModel]) -> None:
    """A table class drops an unknown keyword silently (checked): a misspelt or
    renamed key would leave a nullable column at None, unnoticed by the tests below."""
    columns = {c.name for c in table.__table__.columns}  # type: ignore[attr-defined]
    assert set(_VALID_ROWS[table]) == columns


@pytest.mark.parametrize(
    "table", list(_VALID_ROWS), ids=[table.__name__ for table in _VALID_ROWS]
)
async def test_complete_row_is_stored(
    async_session: AsyncSession, table: type[SQLModel]
) -> None:
    async_session.add(table(**_VALID_ROWS[table]))
    await async_session.commit()


@pytest.mark.parametrize(
    ("table", "column"),
    _required_columns(),
    ids=[f"{table.__name__}.{column}" for table, column in _required_columns()],
)
async def test_omitted_required_column_fails_at_commit(
    async_session: AsyncSession, table: type[SQLModel], column: str
) -> None:
    """Table classes do not validate: an omitted field must not get a silent value."""
    values = {k: v for k, v in _VALID_ROWS[table].items() if k != column}
    async_session.add(table(**values))
    with pytest.raises(IntegrityError, match="NOT NULL"):
        await async_session.commit()


# --- Schema version (ADR 0014) ---

# The schema version and the sha256 of the table definitions it numbers. A table
# change fails the test below until SCHEMA_VERSION is bumped and this pair updated.
_PINNED_SCHEMA = (
    2,
    "25d269aeba95be0a793f83ff6f2096400a716a114a30fbe464a211693cfee543",
)


def _ddl_fingerprint() -> str:
    """sha256 of the sorted `CREATE TABLE` statements, compiled for SQLite."""
    statements = sorted(
        str(CreateTable(table).compile(dialect=sqlite.dialect())).strip()
        for table in SQLModel.metadata.sorted_tables
    )
    return hashlib.sha256("\n".join(statements).encode()).hexdigest()


def test_schema_version_changes_with_the_table_definitions() -> None:
    """An outdated database is refused only if the version moves with the DDL."""
    assert (SCHEMA_VERSION, _ddl_fingerprint()) == _PINNED_SCHEMA, (
        "The table definitions changed: bump SCHEMA_VERSION in db/tables.py "
        "(ADR 0014) and update _PINNED_SCHEMA with the new version and hash. If "
        "only the rendering of the DDL changed (a SQLAlchemy or SQLModel upgrade) "
        "and no table did, update the hash alone: existing databases still match."
    )
