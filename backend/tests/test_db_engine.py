"""Tests for db.engine: database URL, engine and session factories, table creation."""

import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest
from sqlalchemy import insert, inspect, make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from sqlmodel.ext.asyncio.session import AsyncSession

from adjents.db import engine as engine_module
from adjents.db.engine import (
    ForeignDatabaseError,
    SchemaVersionError,
    _async_url,
    create_db_and_tables,
    get_session,
    make_engine,
    make_session_factory,
)
from adjents.db.tables import SCHEMA_VERSION, SkillTable

_REPO_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_DB = _REPO_ROOT / "data" / "adjents.db"


def _run_python(code: str, **env: str) -> subprocess.CompletedProcess[str]:
    """Run `code` in a fresh interpreter, so no module is imported beforehand."""
    return subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        env={**os.environ, **env},
        check=False,
    )


async def _table_names(conn: AsyncConnection) -> set[str]:
    return set(await conn.run_sync(lambda sync: inspect(sync).get_table_names()))


# --- _async_url ---


@pytest.mark.parametrize(
    ("raw", "database"),
    [
        ("sqlite:///./data/a.db", "./data/a.db"),
        ("sqlite:////abs/a.db", "/abs/a.db"),
        ("sqlite://", None),
        ("sqlite:///./aiosqlite-data/a.db", "./aiosqlite-data/a.db"),
    ],
)
def test_async_url_rewrites_plain_sqlite_to_aiosqlite(
    raw: str, database: str | None
) -> None:
    url = _async_url(raw)
    assert url.drivername == "sqlite+aiosqlite"
    assert url.database == database


@pytest.mark.parametrize(
    "raw", ["sqlite+aiosqlite:///x.db", "postgresql+asyncpg://u:secret@h/db"]
)
def test_async_url_keeps_async_urls(raw: str) -> None:
    url = _async_url(raw)
    assert url.render_as_string(hide_password=False) == raw


# --- make_engine ---


async def test_make_engine_default_path_is_anchored_on_repo_root(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Not relative to the working directory: `make dev` runs from `backend/`."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.chdir(tmp_path)
    engine = make_engine()
    assert engine.url.drivername == "sqlite+aiosqlite"
    assert engine.url.database == str(_DEFAULT_DB)
    await engine.dispose()


async def test_make_engine_empty_database_url_uses_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", "")
    engine = make_engine()
    assert engine.url.database == str(_DEFAULT_DB)
    await engine.dispose()


async def test_make_engine_reads_database_url(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'env.db'}")
    engine = make_engine()
    assert engine.url.drivername == "sqlite+aiosqlite"
    assert engine.url.database == str(tmp_path / "env.db")
    await engine.dispose()


async def test_make_engine_explicit_url_takes_priority_over_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./from-env.db")
    engine = make_engine("sqlite://")
    assert engine.url.drivername == "sqlite+aiosqlite"
    assert engine.url.database is None
    await engine.dispose()


async def test_make_engine_hides_sql_parameters_from_error_messages() -> None:
    """Rows hold the user's business data: a failed statement's message names the
    constraint, never the values (they stay on `exc.params`)."""
    engine = make_engine("sqlite+aiosqlite://")
    await create_db_and_tables(engine)
    row = {
        "id": "skill-001",
        "name": "Draft invoice",
        "description": "SECRET-BUSINESS-DATA",
        "inputs": "[]",
        "outputs": "[]",
        "requires_human_review": False,
    }
    async with engine.begin() as conn:
        await conn.execute(insert(SkillTable).values(**row))
    with pytest.raises(IntegrityError) as exc_info:
        async with engine.begin() as conn:
            await conn.execute(insert(SkillTable).values(**row))
    await engine.dispose()
    message = str(exc_info.value)
    assert "UNIQUE constraint failed: skills.id" in message
    assert "SECRET-BUSINESS-DATA" not in message
    assert "[SQL parameters hidden due to hide_parameters=True]" in message


def test_module_creates_no_engine_at_import() -> None:
    """An empty DATABASE_URL used to make the import itself fail."""
    result = _run_python("import adjents.db.engine", DATABASE_URL="")
    assert result.returncode == 0, result.stderr
    assert not hasattr(engine_module, "engine")


# --- create_db_and_tables ---


def test_create_db_and_tables_registers_tables_by_itself() -> None:
    """Callers no longer need to import `adjents.db.tables` first."""
    code = (
        "import asyncio\n"
        "from sqlalchemy import inspect\n"
        "from adjents.db.engine import create_db_and_tables, make_engine\n"
        "async def main():\n"
        "    engine = make_engine('sqlite+aiosqlite://')\n"
        "    await create_db_and_tables(engine)\n"
        "    async with engine.connect() as conn:\n"
        "        names = await conn.run_sync(\n"
        "            lambda c: inspect(c).get_table_names()\n"
        "        )\n"
        "    await engine.dispose()\n"
        "    print(len(names))\n"
        "asyncio.run(main())\n"
    )
    result = _run_python(code)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "14"


async def test_create_db_and_tables_creates_missing_parent_directories(
    tmp_path: Path,
) -> None:
    db_file = tmp_path / "sub" / "dir" / "a.db"
    engine = make_engine(f"sqlite+aiosqlite:///{db_file}")
    await create_db_and_tables(engine)
    async with engine.connect() as conn:
        assert "skills" in await _table_names(conn)
    await engine.dispose()
    assert db_file.is_file()


@pytest.mark.parametrize(
    "url",
    [
        "sqlite+aiosqlite://",
        "sqlite+aiosqlite:///:memory:",
        # SQLAlchemy warns that it will stop picking StaticPool from `mode=memory`;
        # the pool is irrelevant here, only the directory handling is tested.
        pytest.param(
            "sqlite+aiosqlite:///file:mem1?mode=memory&cache=shared&uri=true",
            marks=pytest.mark.filterwarnings(
                "ignore::sqlalchemy.exc.SADeprecationWarning"
            ),
        ),
    ],
)
async def test_create_db_and_tables_creates_no_directory_for_in_memory_urls(
    url: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    engine = make_engine(url)
    await create_db_and_tables(engine)
    await engine.dispose()
    assert list(tmp_path.iterdir()) == []


# --- make_session_factory / get_session ---


async def test_session_factory_keeps_attributes_readable_after_commit() -> None:
    """With expire_on_commit=True, this read raised MissingGreenlet in async code."""
    engine = make_engine("sqlite+aiosqlite://")
    await create_db_and_tables(engine)
    factory = make_session_factory(engine)
    async with factory() as session:
        row = SkillTable(
            id="skill-001",
            name="Draft invoice",
            description="Generates an invoice.",
            inputs="[]",
            outputs="[]",
            requires_human_review=False,
        )
        session.add(row)
        await session.commit()
        assert row.name == "Draft invoice"
    await engine.dispose()


async def test_get_session_yields_a_session_bound_to_the_factory_engine() -> None:
    engine = make_engine("sqlite+aiosqlite://")
    sessions = get_session(make_session_factory(engine))
    session = await anext(sessions)
    assert isinstance(session, AsyncSession)
    assert session.bind is engine
    await sessions.aclose()
    await engine.dispose()


# --- Schema version guard (ADR 0014) ---

_ALL_TABLES = 14


async def _version_and_tables(engine: AsyncEngine) -> tuple[int, set[str]]:
    async with engine.connect() as conn:
        version = (await conn.exec_driver_sql("PRAGMA user_version")).scalar_one()
        return int(version), await _table_names(conn)


async def _execute(engine: AsyncEngine, statement: str) -> None:
    async with engine.begin() as conn:
        await conn.exec_driver_sql(statement)


def _file_engine(tmp_path: Path) -> AsyncEngine:
    return make_engine(f"sqlite+aiosqlite:///{tmp_path / 'adjents.db'}")


async def test_create_db_and_tables_writes_the_version_into_a_new_database(
    tmp_path: Path,
) -> None:
    engine = _file_engine(tmp_path)
    await create_db_and_tables(engine)
    version, tables = await _version_and_tables(engine)
    await engine.dispose()
    assert (version, len(tables)) == (SCHEMA_VERSION, _ALL_TABLES)


async def test_create_db_and_tables_writes_the_version_into_an_in_memory_database() -> (
    None
):
    """An in-memory database is always new: the guard writes the version, passes."""
    engine = make_engine("sqlite+aiosqlite://")
    await create_db_and_tables(engine)
    version, tables = await _version_and_tables(engine)
    await engine.dispose()
    assert (version, len(tables)) == (SCHEMA_VERSION, _ALL_TABLES)


async def test_create_db_and_tables_leaves_a_current_database_unchanged(
    tmp_path: Path,
) -> None:
    """Rows included: a second start must not recreate the tables."""
    engine = _file_engine(tmp_path)
    await create_db_and_tables(engine)
    await _execute(
        engine,
        "INSERT INTO skills VALUES ('skill-001', 'Draft', 'Drafts.', '[]', '[]', 0)",
    )
    before = await _version_and_tables(engine)
    await create_db_and_tables(engine)
    after = await _version_and_tables(engine)
    async with engine.connect() as conn:
        rows = (await conn.exec_driver_sql("SELECT id FROM skills")).all()
    await engine.dispose()
    assert after == before
    assert [tuple(row) for row in rows] == [("skill-001",)]


async def test_create_db_and_tables_creates_a_missing_table_at_the_current_version(
    tmp_path: Path,
) -> None:
    """Same version: `create_all` creates only the missing tables."""
    engine = _file_engine(tmp_path)
    await create_db_and_tables(engine)
    await _execute(engine, "DROP TABLE tasks")
    await create_db_and_tables(engine)
    version, tables = await _version_and_tables(engine)
    await engine.dispose()
    assert (version, "tasks" in tables) == (SCHEMA_VERSION, True)


async def test_create_db_and_tables_treats_a_version_without_tables_as_new(
    tmp_path: Path,
) -> None:
    """Every table dropped by hand: nothing left to protect."""
    engine = _file_engine(tmp_path)
    await _execute(engine, f"PRAGMA user_version = {SCHEMA_VERSION + 4}")
    await create_db_and_tables(engine)
    version, tables = await _version_and_tables(engine)
    await engine.dispose()
    assert (version, len(tables)) == (SCHEMA_VERSION, _ALL_TABLES)


@pytest.mark.parametrize(
    "found", [0, SCHEMA_VERSION + 1], ids=["before_the_guard", "newer"]
)
async def test_create_db_and_tables_refuses_another_version_and_changes_nothing(
    tmp_path: Path, found: int
) -> None:
    """Version 0 is a database created before the guard. A dropped table proves
    that nothing is created before the refusal."""
    engine = _file_engine(tmp_path)
    await create_db_and_tables(engine)
    await _execute(engine, "DROP TABLE tasks")
    await _execute(engine, f"PRAGMA user_version = {found}")
    before = await _version_and_tables(engine)

    with pytest.raises(SchemaVersionError) as exc_info:
        await create_db_and_tables(engine)

    after = await _version_and_tables(engine)
    await engine.dispose()
    assert after == before
    error = exc_info.value
    database = str((tmp_path / "adjents.db").resolve())
    assert (error.found, error.expected, error.database) == (
        found,
        SCHEMA_VERSION,
        database,
    )
    message = str(error)
    assert all(part in message for part in (str(found), str(SCHEMA_VERSION), database))


async def test_schema_version_error_names_the_file_by_its_absolute_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A relative URL depends on the working directory (`make dev` runs from
    `backend/`): the file to delete is named without ambiguity."""
    monkeypatch.chdir(tmp_path)
    engine = make_engine("sqlite+aiosqlite:///rel/adjents.db")
    await create_db_and_tables(engine)
    await _execute(engine, "PRAGMA user_version = 0")

    with pytest.raises(SchemaVersionError) as exc_info:
        await create_db_and_tables(engine)

    await engine.dispose()
    assert exc_info.value.database == str((tmp_path / "rel" / "adjents.db").resolve())


@pytest.mark.parametrize(
    "found", [0, SCHEMA_VERSION], ids=["no_version", "same_version"]
)
async def test_create_db_and_tables_refuses_a_database_without_adjents_tables(
    tmp_path: Path, found: int
) -> None:
    """A `DATABASE_URL` pointing at another application's file: refused whatever its
    version, nothing written, and no advice to delete it."""
    engine = _file_engine(tmp_path)
    await _execute(engine, "CREATE TABLE invoices (id INTEGER PRIMARY KEY)")
    await _execute(engine, f"PRAGMA user_version = {found}")

    with pytest.raises(ForeignDatabaseError) as exc_info:
        await create_db_and_tables(engine)

    after = await _version_and_tables(engine)
    await engine.dispose()
    assert after == (found, {"invoices"})
    database = str((tmp_path / "adjents.db").resolve())
    assert exc_info.value.database == database
    message = str(exc_info.value)
    assert database in message
    assert "DATABASE_URL" in message
    assert "delete" not in message


# --- SQLite only (ADR 0003, 0014) ---

_POSTGRES_URL = "postgresql+asyncpg://user:secret@db.example/adjents"


def test_make_engine_refuses_a_non_sqlite_url() -> None:
    """Without this check the error is `ModuleNotFoundError: asyncpg`, which points
    to installing a driver rather than to SQLite only."""
    with pytest.raises(ValueError, match="SQLite") as exc_info:
        make_engine(_POSTGRES_URL)
    assert "secret" not in str(exc_info.value)


def test_make_engine_refuses_a_non_sqlite_database_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", _POSTGRES_URL)
    with pytest.raises(ValueError, match="SQLite"):
        make_engine()


async def test_create_db_and_tables_refuses_a_non_sqlite_engine_before_connecting() -> (
    None
):
    """An engine built without `make_engine()`. The stand-in only has a `url`: any
    connection attempt would raise `AttributeError`, not the expected error."""
    stand_in = cast(AsyncEngine, SimpleNamespace(url=make_url(_POSTGRES_URL)))
    with pytest.raises(ValueError, match="SQLite") as exc_info:
        await create_db_and_tables(stand_in)
    assert "secret" not in str(exc_info.value)
