"""Async SQLite engine and session factories (ADR 0003).

The engine uses the `sqlite+aiosqlite` driver, so database calls never block the
event loop shared by agent loops, API routes and WebSocket handlers. aiosqlite runs
`sqlite3` in a background thread: it does not make queries faster, it lets other
coroutines run while one waits.

Nothing is created at import time: callers build an engine with `make_engine()` and
a session factory with `make_session_factory()`, then pass them on. The database URL
is, in order: the `url` argument, the `DATABASE_URL` variable of the process
environment (an empty value counts as unset), or the default file
`<repository root>/data/adjents.db` (ARCHITECTURE §1). The default is an absolute
path computed from this file's location, so it does not depend on the working
directory; it assumes the code runs from the source tree, as `uv sync` installs it.
A relative path given in a URL stays relative to the working directory, as in
SQLAlchemy. A plain `sqlite` URL is rewritten to the `sqlite+aiosqlite` driver. Any
other database is refused: v0.1 runs on SQLite only (ADR 0003), and the schema
version guard reads an SQLite pragma. The engine's error messages never quote SQL
parameters, which hold the user's business data.

`create_db_and_tables()` is the schema version guard (ADR 0014): it creates the
tables of a new database and writes `SCHEMA_VERSION` into it, and refuses with
`SchemaVersionError` an existing database that holds another version. v0.1 has no
migration: such a database must be deleted. A database whose tables are none of
Adjents's (a wrong `DATABASE_URL`) is refused with `ForeignDatabaseError` instead,
and never written to.

Importing this module imports `adjents.db.tables`, which registers every table in
`SQLModel.metadata`: `create_db_and_tables()` therefore always knows all of them.

Place in the flow: no application code calls this module yet. It is meant for the
FastAPI app — `make_engine()`, `create_db_and_tables()` and `make_session_factory()`
at startup (lifespan), `get_session()` as the session dependency of routes. The
orchestrators receive their `AsyncSession` from their caller.

Entry points: `make_engine()`, `make_session_factory()`, `create_db_and_tables()`,
`get_session()`, `SchemaVersionError`, `ForeignDatabaseError`.

Related ADRs: 0002 (domain models vs tables), 0003 (async SQLite sessions), 0014
(schema version guard).
"""

import os
from collections.abc import AsyncGenerator
from pathlib import Path

from sqlalchemy import URL, inspect, make_url
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlmodel import SQLModel
from sqlmodel.ext.asyncio.session import AsyncSession

# Also registers every table in SQLModel.metadata.
from adjents.db.tables import SCHEMA_VERSION

# backend/adjents/db/engine.py → parents[3] is the repository root.
_DEFAULT_DB_FILE = Path(__file__).resolve().parents[3] / "data" / "adjents.db"


class SchemaVersionError(Exception):
    """An existing database holds another schema version than the code (ADR 0014).

    v0.1 has no migration: the database file must be deleted, and the next start
    creates it again, empty. Raised before anything is created or changed.

    Attributes:
        found: The database's `PRAGMA user_version`; 0 for a database created
            before the guard.
        expected: The code's `SCHEMA_VERSION`.
        database: Absolute path of the database file.
    """

    def __init__(self, *, found: int, expected: int, database: str) -> None:
        self.found = found
        self.expected = expected
        self.database = database
        super().__init__(
            f"Database schema version {found} found in {database}, version "
            f"{expected} expected. v0.1 has no migration (ADR 0014): delete the "
            "file and restart, it is created again, empty."
        )


class ForeignDatabaseError(Exception):
    """The database holds tables, none of them an Adjents table.

    Most likely `DATABASE_URL` points at another application's file. Raised whatever
    the database's `user_version`, before anything is created or changed, so such a
    file is never written to, nor offered for deletion.

    Attributes:
        database: Absolute path of the database file.
    """

    def __init__(self, *, database: str) -> None:
        self.database = database
        super().__init__(
            f"{database} holds no Adjents table: it is not an Adjents database. "
            "Check DATABASE_URL; nothing was changed."
        )


def _async_url(raw: str) -> URL:
    """Parse `raw`, rewriting the plain `sqlite` driver to `sqlite+aiosqlite`.

    Any other driver, including `sqlite+aiosqlite`, is kept unchanged. A `URL` is
    returned rather than a string: rendering one as text masks its password.
    """
    url = make_url(raw)
    if url.drivername == "sqlite":
        return url.set(drivername="sqlite+aiosqlite")
    return url


def _require_sqlite(url: URL) -> None:
    """Refuse a URL that is not SQLite, naming only its backend (never the URL,
    which may hold a password)."""
    backend = url.get_backend_name()
    if backend != "sqlite":
        raise ValueError(
            f"v0.1 runs on SQLite only (ADR 0003); got a {backend!r} database URL"
        )


def make_engine(url: str | None = None) -> AsyncEngine:
    """Build an async engine; no connection is opened until it is first used.

    The engine hides SQL parameters from error messages (`hide_parameters=True`):
    rows hold the user's business data, and a failed statement's message then
    names the statement and the constraint only. The values stay on `exc.params`.

    Args:
        url: Database URL. None falls back to `DATABASE_URL`, then to the default
            file (see the module docstring).

    Returns:
        A new engine; the caller disposes of it (`await engine.dispose()`).

    Raises:
        sqlalchemy.exc.ArgumentError: The URL cannot be parsed.
        ValueError: The URL is not SQLite. Checked before the engine is built:
            without it, a missing driver would fail with `ModuleNotFoundError`,
            which points to installing the driver.
    """
    raw = url or os.getenv("DATABASE_URL") or f"sqlite+aiosqlite:///{_DEFAULT_DB_FILE}"
    async_url = _async_url(raw)
    _require_sqlite(async_url)
    return create_async_engine(async_url, hide_parameters=True)


def make_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Build a factory of `AsyncSession`s bound to `engine`.

    Sessions keep loaded objects readable after a commit (`expire_on_commit=False`).
    With SQLAlchemy's default, a commit expires them, and reading an attribute then
    raises `MissingGreenlet`: the implicit reload cannot run in async code. The
    flip side: after a commit, `session.get()` returns the object already in the
    session without querying the database.

    Args:
        engine: Engine the sessions use.

    Returns:
        The session factory; `async with factory() as session:` opens one.
    """
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def create_db_and_tables(engine: AsyncEngine) -> None:
    """Create the tables of a new database, or check the version of an existing one.

    Reads the database's `PRAGMA user_version` and table list, then decides before
    writing anything (ADR 0014):

    - no table (a new database, in-memory ones included, or every table dropped):
      create every table, then write `SCHEMA_VERSION`;
    - tables, none of them an Adjents table: raise `ForeignDatabaseError`, whatever
      the version (a wrong `DATABASE_URL`);
    - Adjents tables and the same version: create only the missing tables, so a
      complete database is unchanged (`create_all` never alters an existing table);
    - Adjents tables and another version, 0 included: raise `SchemaVersionError`.

    These steps are not atomic: SQLite's Python driver applies DDL and `PRAGMA`
    statements at once, even inside `engine.begin()` (checked). The order covers it:
    a refusal writes nothing, and a failure between the creation and the version
    write leaves tables at version 0, refused at the next start.

    SQLite does not create missing parent directories of a database file, so they
    are created here — except for in-memory databases (no database name,
    `:memory:`, or a `file:` URI).

    Args:
        engine: Engine of the database to initialize, built by `make_engine()`.

    Raises:
        ValueError: The engine's URL is not SQLite; raised before any connection.
        ForeignDatabaseError: The database has tables, none of them an Adjents
            table; nothing is created or changed.
        SchemaVersionError: The database has Adjents tables and another schema
            version; nothing is created or changed.
    """
    _require_sqlite(engine.url)
    _create_parent_directory(engine.url)
    async with engine.begin() as conn:
        found = int((await conn.exec_driver_sql("PRAGMA user_version")).scalar_one())
        tables = await conn.run_sync(lambda sync: inspect(sync).get_table_names())
        if tables and not set(tables) & SQLModel.metadata.tables.keys():
            raise ForeignDatabaseError(database=_database_name(engine.url))
        if tables and found != SCHEMA_VERSION:
            raise SchemaVersionError(
                found=found,
                expected=SCHEMA_VERSION,
                database=_database_name(engine.url),
            )
        await conn.run_sync(SQLModel.metadata.create_all)
        if not tables:
            # A pragma takes no bound parameter; SCHEMA_VERSION is an int constant.
            await conn.exec_driver_sql(f"PRAGMA user_version = {SCHEMA_VERSION}")


async def get_session(
    factory: async_sessionmaker[AsyncSession],
) -> AsyncGenerator[AsyncSession]:
    """Yield a session from `factory`, closed when the caller is done with it.

    Args:
        factory: Session factory from `make_session_factory()`.

    Yields:
        A new session.
    """
    async with factory() as session:
        yield session


def _database_file(url: URL) -> Path | None:
    """The database file of a SQLite URL, as given (maybe relative); None for an
    in-memory database (no database name, `:memory:`) or a `file:` URI."""
    database = url.database
    if not database or database == ":memory:" or database.startswith("file:"):
        return None
    return Path(database)


def _database_name(url: URL) -> str:
    """How an error names the database: the file's absolute path, since a relative
    one depends on the working directory; otherwise the URL's database name."""
    database_file = _database_file(url)
    if database_file is None:
        return url.database or ":memory:"
    return str(database_file.resolve())


def _create_parent_directory(url: URL) -> None:
    """Create the parent directories of a SQLite database file, if any."""
    database_file = _database_file(url)
    if database_file is not None:
        database_file.parent.mkdir(parents=True, exist_ok=True)
