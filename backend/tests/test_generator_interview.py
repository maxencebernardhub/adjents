"""Tests for generator.interview: GeneratorInterview and its errors.

What is tested: the opening turn (the kickoff read from the prompt, the
conversation and its first two messages stored); each reply (the history replayed
in order, a Generator turn stored as its text and its state and replayed as its
compact JSON, nothing stored when a call fails); the retry of invalid output, for
the turns and for the extraction; the business context built in the closing turn
and stored in its commit; `resume()` (one query, the stored order, completion
restored); the errors (calling order, completed interview, unknown or corrupted
conversation, failed commits); the LLM call contract (effort, refusals not
retried).

Idioms:

- The LLM is a `MagicMock(spec=AnthropicClient)` whose `complete_structured` is an
  `AsyncMock`: the tests set the turns it returns and assert the exact arguments of
  the calls. Invalid output is the `LLMOutputValidationError` the client would
  raise for a given reply (`_invalid()`).
- The `loader` fixture writes stub prompts to a temporary directory, so the tests
  check that the interview sends their bodies, whatever the real prompts say.
- The database is the in-memory SQLite of the `async_session` fixture, built by the
  production factories. `_committed()` reads what a commit stored, which a read in
  the writer's session cannot prove; `_recorded_sql()` collects the SQL statements
  sent, to count the queries. Two instances of one conversation share that session;
  `expunge_all()` stands for a resume in a new session.
- Failed commits come from the database itself where possible: an existing business
  context (`UNIQUE`), a message id already taken (`_taken_message()` with a patched
  `uuid`). A failing `COMMIT` itself, which no constraint reaches, is a patched
  `commit()`.
"""

import asyncio
import json
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import BaseModel, ValidationError
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlmodel import SQLModel, select
from sqlmodel.ext.asyncio.session import AsyncSession

from adjents.db.convert import (
    business_context_from_table,
    conversation_from_table,
    message_from_table,
)
from adjents.db.tables import BusinessContextTable, ConversationTable, MessageTable
from adjents.generator.interview import GeneratorInterview
from adjents.generator.interview_errors import (
    ConversationCorruptedError,
    ConversationNotFoundError,
    InterviewAlreadyStartedError,
    InterviewCompletedError,
    InterviewNotStartedError,
)
from adjents.generator.models import BusinessContextExtraction, InterviewTurn
from adjents.llm.anthropic_client import AnthropicClient
from adjents.llm.errors import LLMOutputValidationError, LLMRefusalError
from adjents.prompts.loader import PromptLoader

# --- Test constants ---

_AGENT_TURN = InterviewTurn(
    message="Hello! I am the Generator Agent. Tell me about your business.",
    ready_to_generate=False,
    missing_mandatory_info=["identity", "core_activity", "delegation", "legal_status"],
)

_DONE_TURN = InterviewTurn(
    message="Your team is ready to be generated!",
    ready_to_generate=True,
    missing_mandatory_info=[],
)

_EXTRACTION = BusinessContextExtraction(
    business_name="Acme",
    founder_name="Alex Chen",
    language="en",
    core_activity="UX designer",
    legal_status="LLC",
    target_clients=["Startups"],
    domains_with_human_coverage=[],
    domains_to_staff=["Finance", "Sales"],
    tasks_to_delegate=["Invoicing", "Prospecting"],
    tasks_user_keeps=["UX design"],
    financial_goals="100k/year",
    existing_tools=["Gmail"],
    autonomy_preference="High autonomy except external comms",
    user_availability="09:00-18:00",
    additional_context=None,
)

# The bodies of the stub prompts written by the `loader` fixture, and the kickoff
# its interview prompt sets.
_INTERVIEW_SYSTEM = "# Interview\nConduct the interview."
_EXTRACTION_SYSTEM = "# Extract\nExtract the JSON."
_CORRECTION = "Fix the reply."
_KICKOFF = "Hello."

# The keyword arguments of every turn call.
_TURN_KWARGS: dict[str, object] = {
    "output_type": InterviewTurn,
    "effort": "medium",
    "system": _INTERVIEW_SYSTEM,
    "max_tokens": 16000,
}

# The keyword arguments of the extraction call.
_EXTRACTION_KWARGS: dict[str, object] = {
    "output_type": BusinessContextExtraction,
    "effort": "medium",
    "system": _EXTRACTION_SYSTEM,
    "max_tokens": 16000,
}

# The extraction above with an availability whose start and end are equal: it
# matches the schema sent but fails the `WorkHours` check.
_INVALID_EXTRACTION = json.dumps(
    {**_EXTRACTION.model_dump(), "user_availability": "18:00-18:00"}
)
_INVALID_EXTRACTION_FEEDBACK = (
    f"{_CORRECTION}\n\n- user_availability: Value error, start and end times "
    "must differ"
)

# A complete reply that matches the schema but fails the model check.
_CONCLUDES_WITH_MISSING = (
    '{"message":"Let us build your team.","ready_to_generate":true,'
    '"missing_mandatory_info":["availability"]}'
)
_CONCLUDES_WITH_MISSING_FEEDBACK = (
    f"{_CORRECTION}\n\n- (root): Value error, ready_to_generate is true while "
    "missing_mandatory_info is not empty"
)


def _turn(message: str) -> InterviewTurn:
    """A canned interview turn that does not conclude."""
    return InterviewTurn(
        message=message, ready_to_generate=False, missing_mandatory_info=[]
    )


def _replayed(turn: InterviewTurn) -> dict[str, str]:
    """A Generator turn as a later request replays it: its JSON object."""
    return {"role": "assistant", "content": turn.model_dump_json()}


def _invalid(output_type: type[BaseModel], output: str) -> LLMOutputValidationError:
    """The error the client raises for `output`, a reply failing `output_type`."""
    with pytest.raises(ValidationError) as exc_info:
        output_type.model_validate_json(output)
    return LLMOutputValidationError(
        model="m",
        output_type=output_type.__name__,
        output=output,
        validation_error=exc_info.value,
    )


def _invalid_turn(output: str) -> LLMOutputValidationError:
    """`_invalid()` for an interview turn."""
    return _invalid(InterviewTurn, output)


def _invalid_extraction(output: str) -> LLMOutputValidationError:
    """`_invalid()` for a business context extraction."""
    return _invalid(BusinessContextExtraction, output)


async def _committed[T: SQLModel](session: AsyncSession, table: type[T]) -> Sequence[T]:
    """The rows of `table` that SQLite holds after a commit.

    A read in the writer's session also sees what is only flushed (autoflush) and
    returns the objects it already holds (identity map), so it cannot prove a
    commit. The rollback discards what is not committed; `populate_existing`
    reloads every row from the database.
    """
    await session.rollback()
    query = select(table).execution_options(populate_existing=True)
    return (await session.exec(query)).all()


@contextmanager
def _recorded_sql(session: AsyncSession) -> Iterator[list[str]]:
    """Collect every SQL statement the session's engine sends inside the block."""
    assert isinstance(session.bind, AsyncEngine)
    engine = session.bind.sync_engine
    statements: list[str] = []

    def record(conn: object, cursor: object, statement: str, *rest: object) -> None:
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    try:
        yield statements
    finally:
        event.remove(engine, "before_cursor_execute", record)


# --- Fixtures ---


@pytest.fixture
def mock_client() -> MagicMock:
    """An LLM client whose `complete_structured` returns the opening turn by default."""
    client = MagicMock(spec=AnthropicClient)
    client.complete_structured = AsyncMock(return_value=_AGENT_TURN)
    return client


@pytest.fixture
def loader(tmp_path: Path) -> PromptLoader:
    """A loader on stub `generator/` prompts; the interview prompt's
    `kickoff_message` is `_KICKOFF`."""
    prompts_dir = tmp_path / "prompts"
    (prompts_dir / "generator").mkdir(parents=True)
    (prompts_dir / "generator" / "interview.md").write_text(
        f'---\nversion: 1\nkickoff_message: "{_KICKOFF}"\n---\n{_INTERVIEW_SYSTEM}'
    )
    (prompts_dir / "generator" / "extract_business_context.md").write_text(
        f"---\nversion: 1\n---\n{_EXTRACTION_SYSTEM}"
    )
    (prompts_dir / "generator" / "output_correction.md").write_text(
        f"---\nversion: 1\n---\n{_CORRECTION}\n"
    )
    return PromptLoader(prompts_dir)


@pytest.fixture
def interview(
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
) -> GeneratorInterview:
    """An interview on the mock client, the stub prompts and the test session."""
    return GeneratorInterview(mock_client, loader, async_session)


# --- start() ---


async def test_start_returns_the_opening_turn(
    interview: GeneratorInterview,
) -> None:
    assert await interview.start() == _AGENT_TURN


async def test_start_sends_the_kickoff_with_the_interview_prompt(
    interview: GeneratorInterview,
    mock_client: MagicMock,
) -> None:
    await interview.start()

    mock_client.complete_structured.assert_awaited_once_with(
        [{"role": "user", "content": _KICKOFF}], **_TURN_KWARGS
    )


async def test_start_takes_the_kickoff_from_the_prompt(
    loader: PromptLoader,
    tmp_path: Path,
    mock_client: MagicMock,
    async_session: AsyncSession,
) -> None:
    """The kickoff is the prompt's `kickoff_message`, sent and stored as written."""
    # The loader reads a prompt at its first `get()`: rewriting the file first works.
    (tmp_path / "prompts" / "generator" / "interview.md").write_text(
        f'---\nversion: 1\nkickoff_message: "Bonjour."\n---\n{_INTERVIEW_SYSTEM}'
    )

    await GeneratorInterview(mock_client, loader, async_session).start()

    mock_client.complete_structured.assert_awaited_once_with(
        [{"role": "user", "content": "Bonjour."}], **_TURN_KWARGS
    )
    rows = await _committed(async_session, MessageTable)
    kickoffs = [message_from_table(r).content for r in rows if r.from_agent == "user"]
    assert kickoffs == ["Bonjour."]


@pytest.mark.parametrize(
    "kickoff_line",
    ["", 'kickoff_message: ""\n', 'kickoff_message: "   "\n', "kickoff_message: 42\n"],
    ids=["missing", "empty", "blank", "not-a-string"],
)
async def test_start_without_a_usable_kickoff_raises_before_any_call(
    kickoff_line: str,
    loader: PromptLoader,
    tmp_path: Path,
    mock_client: MagicMock,
    async_session: AsyncSession,
) -> None:
    """The kickoff is prompt text: the code has no fallback for it."""
    (tmp_path / "prompts" / "generator" / "interview.md").write_text(
        f"---\nversion: 1\n{kickoff_line}---\n{_INTERVIEW_SYSTEM}"
    )

    with pytest.raises(ValueError, match="kickoff_message"):
        await GeneratorInterview(mock_client, loader, async_session).start()

    mock_client.complete_structured.assert_not_awaited()
    assert await _committed(async_session, ConversationTable) == []


async def test_start_creates_conversation_in_db(
    interview: GeneratorInterview,
    async_session: AsyncSession,
) -> None:
    await interview.start()
    rows = await _committed(async_session, ConversationTable)
    assert len(rows) == 1
    assert conversation_from_table(rows[0]).participant_agents == ["generator", "user"]


async def test_start_persists_two_messages(
    interview: GeneratorInterview,
    async_session: AsyncSession,
) -> None:
    await interview.start()
    rows = await _committed(async_session, MessageTable)
    assert len(rows) == 2
    roles = {r.from_agent for r in rows}
    assert roles == {"user", "generator"}


async def test_a_generator_turn_stores_its_text_and_its_state(
    interview: GeneratorInterview,
    async_session: AsyncSession,
) -> None:
    """The text in `content`, as the user reads it; the turn's state in
    `metadata`."""
    await interview.start()

    rows = await _committed(async_session, MessageTable)
    stored = {row.from_agent: message_from_table(row) for row in rows}
    assert stored["generator"].content == _AGENT_TURN.message
    assert stored["generator"].metadata == {
        "ready_to_generate": False,
        "missing_mandatory_info": [
            "identity",
            "core_activity",
            "delegation",
            "legal_status",
        ],
    }
    assert stored["user"].content == _KICKOFF
    assert stored["user"].metadata == {}


# --- reply() ---


async def test_stored_messages_hold_their_recipient_and_time(
    interview: GeneratorInterview,
    async_session: AsyncSession,
) -> None:
    """Each message is addressed to the other party, starts no thread and is dated
    when written; the conversation keeps its start time."""
    before = datetime.now(UTC)
    await interview.start()
    (row,) = await _committed(async_session, ConversationTable)
    started_at = conversation_from_table(row).started_at
    await interview.reply("Hi, I am Alex.")
    after = datetime.now(UTC)

    (row,) = await _committed(async_session, ConversationTable)
    conversation = conversation_from_table(row)
    rows = {
        r.id: message_from_table(r)
        for r in await _committed(async_session, MessageTable)
    }
    stored = [rows[i] for i in conversation.message_ids]
    assert [(m.from_agent, m.to_agent) for m in stored] == [
        ("user", "generator"),
        ("generator", "user"),
    ] * 2
    assert all(m.parent_message_id is None for m in stored)
    assert all(before <= m.created_at <= after for m in stored)
    assert conversation.started_at == started_at


async def test_reply_before_start_raises_without_an_llm_call(
    interview: GeneratorInterview,
    mock_client: MagicMock,
) -> None:
    """A calling-order error, raised before any LLM call."""
    with pytest.raises(InterviewNotStartedError):
        await interview.reply("Hi, I am Alex.")

    mock_client.complete_structured.assert_not_called()


async def test_reply_returns_the_turn(
    interview: GeneratorInterview,
    mock_client: MagicMock,
) -> None:
    second = _turn("What do you do?")
    mock_client.complete_structured.side_effect = [_AGENT_TURN, second]
    await interview.start()

    assert await interview.reply("Hi, I am Alex.") == second


async def test_reply_sends_the_whole_history_with_the_interview_prompt(
    interview: GeneratorInterview,
    mock_client: MagicMock,
) -> None:
    """Every earlier message in order, each Generator turn replayed as its JSON
    object, then the new user message."""
    first, second = _turn("Q1?"), _turn("Q2?")
    mock_client.complete_structured.side_effect = [first, second, _turn("Q3?")]
    await interview.start()
    await interview.reply("I am Alex.")

    await interview.reply("I design apps.")

    mock_client.complete_structured.assert_awaited_with(
        [
            {"role": "user", "content": _KICKOFF},
            _replayed(first),
            {"role": "user", "content": "I am Alex."},
            _replayed(second),
            {"role": "user", "content": "I design apps."},
        ],
        **_TURN_KWARGS,
    )


async def test_a_replayed_turn_is_the_compact_json_of_its_fields(
    interview: GeneratorInterview,
    mock_client: MagicMock,
) -> None:
    """One JSON object per earlier turn: the fields in the order of
    `InterviewTurn`, no spaces, non-ASCII text unescaped."""
    mock_client.complete_structured.side_effect = [
        InterviewTurn(
            message="Très bien, Zoé.",
            ready_to_generate=False,
            missing_mandatory_info=["legal_status"],
        ),
        _turn("Q2?"),
    ]
    await interview.start()

    await interview.reply("Je suis auto-entrepreneuse.")

    replayed = mock_client.complete_structured.await_args.args[0][1]
    assert replayed == {
        "role": "assistant",
        "content": (
            '{"message":"Très bien, Zoé.","ready_to_generate":false,'
            '"missing_mandatory_info":["legal_status"]}'
        ),
    }


async def test_reply_persists_user_and_agent_messages(
    interview: GeneratorInterview,
    async_session: AsyncSession,
) -> None:
    await interview.start()
    await interview.reply("Hi, I am Alex.")
    rows = await _committed(async_session, MessageTable)
    # start: 2 messages, reply: 2 more (user + agent)
    assert len(rows) == 4


async def test_reply_updates_conversation_message_ids(
    interview: GeneratorInterview,
    async_session: AsyncSession,
) -> None:
    await interview.start()
    await interview.reply("Hi, I am Alex.")
    rows = await _committed(async_session, ConversationTable)
    assert len(rows) == 1
    assert len(conversation_from_table(rows[0]).message_ids) == 4


def _conversation_reads(statements: list[str]) -> list[str]:
    """The statements that read the `conversations` table."""
    return [
        s for s in statements if s.startswith("SELECT") and "FROM conversations" in s
    ]


async def test_reply_writes_the_conversation_without_reading_it(
    interview: GeneratorInterview,
    async_session: AsyncSession,
) -> None:
    await interview.start()

    with _recorded_sql(async_session) as statements:
        await interview.reply("Hi, I am Alex.")

    assert len(_conversation_reads(statements)) == 0


async def test_reply_after_resume_writes_the_conversation_without_reading_it(
    interview: GeneratorInterview,
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
) -> None:
    await interview.start()
    (row,) = await _committed(async_session, ConversationTable)
    # A resume happens in a new session: drop every object the first instance holds.
    async_session.expunge_all()
    resumed = GeneratorInterview(mock_client, loader, async_session)
    await resumed.resume(row.id)

    with _recorded_sql(async_session) as statements:
        await resumed.reply("Hi, I am Alex.")

    assert len(_conversation_reads(statements)) == 0


async def test_reply_with_a_failed_llm_call_stores_nothing(
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
) -> None:
    mock_client.complete_structured.side_effect = [
        _AGENT_TURN,
        LLMRefusalError(model="m", category=None, explanation=None),
    ]
    iv = GeneratorInterview(mock_client, loader, async_session)
    await iv.start()

    with pytest.raises(LLMRefusalError):
        await iv.reply("Evenings, weekdays only.")

    assert len(await _committed(async_session, MessageTable)) == 2
    (row,) = await _committed(async_session, ConversationTable)
    assert len(conversation_from_table(row).message_ids) == 2


async def test_reply_resent_after_a_failed_call_sends_one_user_turn(
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
) -> None:
    first = _turn("Q1?")
    mock_client.complete_structured.side_effect = [
        first,
        LLMRefusalError(model="m", category=None, explanation=None),
        _turn("Q2?"),
    ]
    iv = GeneratorInterview(mock_client, loader, async_session)
    await iv.start()
    with pytest.raises(LLMRefusalError):
        await iv.reply("Evenings, weekdays only.")

    await iv.reply("Evenings, weekdays only.")

    assert mock_client.complete_structured.await_args.args[0] == [
        {"role": "user", "content": _KICKOFF},
        _replayed(first),
        {"role": "user", "content": "Evenings, weekdays only."},
    ]
    assert len(await _committed(async_session, MessageTable)) == 4


# --- Invalid output ---


async def test_an_invalid_turn_is_retried_with_the_failures(
    interview: GeneratorInterview,
    mock_client: MagicMock,
    async_session: AsyncSession,
) -> None:
    """The retry shows the model its invalid reply, then the correction prompt and
    what failed; neither is stored nor sent with later turns."""
    mock_client.complete_structured.side_effect = [
        _invalid_turn(_CONCLUDES_WITH_MISSING),
        _AGENT_TURN,
        _turn("Q2?"),
    ]

    assert await interview.start() == _AGENT_TURN

    retry = mock_client.complete_structured.await_args_list[1]
    assert retry.args == (
        [
            {"role": "user", "content": _KICKOFF},
            {"role": "assistant", "content": _CONCLUDES_WITH_MISSING},
            {"role": "user", "content": _CONCLUDES_WITH_MISSING_FEEDBACK},
        ],
    )
    assert retry.kwargs == _TURN_KWARGS
    assert len(await _committed(async_session, MessageTable)) == 2
    await interview.reply("I am Alex.")
    assert mock_client.complete_structured.await_args.args[0] == [
        {"role": "user", "content": _KICKOFF},
        _replayed(_AGENT_TURN),
        {"role": "user", "content": "I am Alex."},
    ]


async def test_a_turn_invalid_twice_raises_its_error_and_stores_nothing(
    interview: GeneratorInterview,
    mock_client: MagicMock,
    async_session: AsyncSession,
) -> None:
    """The second error propagates unchanged: its message names locations and
    error types, never the reply."""
    final = _invalid_turn(_CONCLUDES_WITH_MISSING)
    mock_client.complete_structured.side_effect = [
        _AGENT_TURN,
        _invalid_turn(_CONCLUDES_WITH_MISSING),
        final,
    ]
    await interview.start()

    with pytest.raises(LLMOutputValidationError) as exc_info:
        await interview.reply("Ready.")

    assert exc_info.value is final
    assert mock_client.complete_structured.await_count == 3
    assert len(await _committed(async_session, MessageTable)) == 2


# --- BusinessContext persistence ---


async def test_reply_ready_to_generate_persists_business_context(
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
) -> None:
    mock_client.complete_structured.side_effect = [
        _AGENT_TURN,
        _DONE_TURN,
        _EXTRACTION,
    ]
    iv = GeneratorInterview(mock_client, loader, async_session)
    await iv.start()
    response = await iv.reply("I am ready to build my team.")

    assert response.ready_to_generate is True
    rows = await _committed(async_session, BusinessContextTable)
    assert len(rows) == 1
    assert rows[0].founder_name == "Alex Chen"


async def test_the_business_context_holds_the_extraction_and_its_interview(
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The 15 extracted fields as the model gave them; the id, the conversation
    and the creation time set by the interview."""
    ids = iter(["conv", "kickoff", "opening", "user", "closing", "context"])
    monkeypatch.setattr(
        "adjents.generator.interview.uuid", SimpleNamespace(uuid4=lambda: next(ids))
    )
    mock_client.complete_structured.side_effect = [
        _AGENT_TURN,
        _DONE_TURN,
        _EXTRACTION,
    ]
    iv = GeneratorInterview(mock_client, loader, async_session)
    await iv.start()
    before = datetime.now(UTC)

    await iv.reply("I am ready to build my team.")

    after = datetime.now(UTC)
    (row,) = await _committed(async_session, BusinessContextTable)
    context = business_context_from_table(row)
    assert context.id == "context"
    assert context.conversation_id == "conv"
    assert before <= context.created_at <= after
    extracted = context.model_dump(exclude={"id", "conversation_id", "created_at"})
    assert extracted == _EXTRACTION.model_dump()


async def test_the_extraction_receives_the_whole_transcript(
    interview: GeneratorInterview,
    mock_client: MagicMock,
) -> None:
    """One user turn holding every message as text, a Generator turn without its
    state; the extraction prompt as the system prompt."""
    mock_client.complete_structured.side_effect = [
        _AGENT_TURN,
        _turn("What do you do?"),
        _DONE_TURN,
        _EXTRACTION,
    ]
    await interview.start()
    await interview.reply("I am Alex.")

    await interview.reply("Ready.")

    transcript = (
        "User: Hello.\n\n"
        "Agent: Hello! I am the Generator Agent. Tell me about your business.\n\n"
        "User: I am Alex.\n\n"
        "Agent: What do you do?\n\n"
        "User: Ready.\n\n"
        "Agent: Your team is ready to be generated!"
    )
    mock_client.complete_structured.assert_awaited_with(
        [{"role": "user", "content": transcript}], **_EXTRACTION_KWARGS
    )
    mock_client.complete.assert_not_called()


async def test_an_invalid_extraction_is_retried_with_the_failures(
    interview: GeneratorInterview,
    mock_client: MagicMock,
    async_session: AsyncSession,
) -> None:
    """The same retry as a turn's: the invalid extraction, then the correction
    prompt and what failed."""
    mock_client.complete_structured.side_effect = [
        _AGENT_TURN,
        _DONE_TURN,
        _invalid_extraction(_INVALID_EXTRACTION),
        _EXTRACTION,
    ]
    await interview.start()

    await interview.reply("Ready.")

    (transcript,) = mock_client.complete_structured.await_args_list[2].args[0]
    mock_client.complete_structured.assert_awaited_with(
        [
            transcript,
            {"role": "assistant", "content": _INVALID_EXTRACTION},
            {"role": "user", "content": _INVALID_EXTRACTION_FEEDBACK},
        ],
        **_EXTRACTION_KWARGS,
    )
    assert len(await _committed(async_session, BusinessContextTable)) == 1


async def test_an_extraction_invalid_twice_raises_its_error_and_stores_nothing(
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
) -> None:
    """Nothing of the closing turn is stored; the error propagates unchanged."""
    final = _invalid_extraction(_INVALID_EXTRACTION)
    mock_client.complete_structured.side_effect = [
        _AGENT_TURN,
        _DONE_TURN,
        _invalid_extraction(_INVALID_EXTRACTION),
        final,
    ]
    iv = GeneratorInterview(mock_client, loader, async_session)
    await iv.start()

    with pytest.raises(LLMOutputValidationError) as exc_info:
        await iv.reply("I am ready.")

    assert exc_info.value is final
    assert len(await _committed(async_session, MessageTable)) == 2
    assert len(await _committed(async_session, BusinessContextTable)) == 0


async def test_a_refused_extraction_is_not_retried_and_stores_nothing(
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
) -> None:
    mock_client.complete_structured.side_effect = [
        _AGENT_TURN,
        _DONE_TURN,
        LLMRefusalError(model="m", category=None, explanation=None),
    ]
    iv = GeneratorInterview(mock_client, loader, async_session)
    await iv.start()

    with pytest.raises(LLMRefusalError):
        await iv.reply("I am ready.")

    assert mock_client.complete_structured.await_count == 3
    assert len(await _committed(async_session, MessageTable)) == 2
    assert len(await _committed(async_session, BusinessContextTable)) == 0


async def test_interrupted_interview_no_business_context(
    interview: GeneratorInterview,
    async_session: AsyncSession,
) -> None:
    await interview.start()
    await interview.reply("Hi, I am Alex.")
    rows = (await async_session.exec(select(BusinessContextTable))).all()
    assert len(rows) == 0


async def test_closing_reply_resent_after_a_failed_extraction_creates_the_context(
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
) -> None:
    mock_client.complete_structured.side_effect = [
        _AGENT_TURN,
        _DONE_TURN,
        _invalid_extraction(_INVALID_EXTRACTION),
        _invalid_extraction(_INVALID_EXTRACTION),
        _DONE_TURN,
        _EXTRACTION,
    ]
    iv = GeneratorInterview(mock_client, loader, async_session)
    await iv.start()
    with pytest.raises(LLMOutputValidationError):
        await iv.reply("I am ready.")

    await iv.reply("I am ready.")

    calls = mock_client.complete_structured.await_args_list
    assert calls[4].args[0] == [
        {"role": "user", "content": _KICKOFF},
        _replayed(_AGENT_TURN),
        {"role": "user", "content": "I am ready."},
    ]
    transcript = calls[5].args[0][0]["content"]
    assert transcript.endswith(
        "User: I am ready.\n\nAgent: Your team is ready to be generated!"
    )
    assert len(await _committed(async_session, MessageTable)) == 4
    assert len(await _committed(async_session, BusinessContextTable)) == 1


# --- resume() ---


async def test_resume_then_reply_sends_the_stored_history_in_order(
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Decreasing ids: rows sorted by id come back in reverse insertion order, so a
    # reload that does not follow `message_ids` sends a reordered history.
    ids = (f"id-{n:04d}" for n in range(9999, 0, -1))
    monkeypatch.setattr(
        "adjents.generator.interview.uuid", SimpleNamespace(uuid4=lambda: next(ids))
    )
    first, second, third = _turn("Q1?"), _turn("Q2?"), _turn("Q3?")
    mock_client.complete_structured.side_effect = [first, second, third]
    iv1 = GeneratorInterview(mock_client, loader, async_session)
    await iv1.start()
    await iv1.reply("I am Alex.")
    (row,) = await _committed(async_session, ConversationTable)

    iv2 = GeneratorInterview(mock_client, loader, async_session)
    await iv2.resume(row.id)
    await iv2.reply("I design apps.")

    assert mock_client.complete_structured.await_args.args[0] == [
        {"role": "user", "content": _KICKOFF},
        _replayed(first),
        {"role": "user", "content": "I am Alex."},
        _replayed(second),
        {"role": "user", "content": "I design apps."},
    ]
    (row,) = await _committed(async_session, ConversationTable)
    assert len(conversation_from_table(row).message_ids) == 6


async def test_resume_loads_the_messages_in_one_query(
    interview: GeneratorInterview,
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
) -> None:
    await interview.start()
    await interview.reply("Hi, I am Alex.")
    (row,) = await _committed(async_session, ConversationTable)

    with _recorded_sql(async_session) as statements:
        await GeneratorInterview(mock_client, loader, async_session).resume(row.id)

    message_reads = [
        s for s in statements if s.startswith("SELECT") and "FROM messages" in s
    ]
    assert len(message_reads) == 1
    assert message_reads[0].endswith("WHERE messages.id IN (?, ?, ?, ?)")


async def test_resume_of_an_open_interview_while_another_is_complete(
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
) -> None:
    """Completion is per conversation: another interview's context does not count."""
    asked = _turn("What is your business?")
    mock_client.complete_structured.side_effect = [
        _AGENT_TURN,
        _AGENT_TURN,
        _DONE_TURN,
        _EXTRACTION,
        asked,
    ]
    await GeneratorInterview(mock_client, loader, async_session).start()
    (open_row,) = await _committed(async_session, ConversationTable)
    done = GeneratorInterview(mock_client, loader, async_session)
    await done.start()
    await done.reply("Ready.")
    # A resume happens in a new session: drop every object the instances hold.
    async_session.expunge_all()
    resumed = GeneratorInterview(mock_client, loader, async_session)
    await resumed.resume(open_row.id)

    assert await resumed.reply("Hi, I am Alex.") == asked


async def test_resume_unknown_conversation_raises(
    interview: GeneratorInterview,
) -> None:
    with pytest.raises(ConversationNotFoundError) as excinfo:
        await interview.resume("nonexistent-id")
    assert excinfo.value.conversation_id == "nonexistent-id"


async def test_resume_with_a_missing_message_raises(
    interview: GeneratorInterview,
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
) -> None:
    await interview.start()
    await interview.reply("Hi, I am Alex.")
    (row,) = await _committed(async_session, ConversationTable)
    conversation = conversation_from_table(row)
    lost = conversation.message_ids[3]  # the Generator's reply to "Hi, I am Alex."
    await async_session.delete(await async_session.get_one(MessageTable, lost))
    await async_session.commit()

    resumed = GeneratorInterview(mock_client, loader, async_session)
    with pytest.raises(ConversationCorruptedError) as excinfo:
        await resumed.resume(conversation.id)
    assert excinfo.value.conversation_id == conversation.id
    assert excinfo.value.missing_message_ids == [lost]

    # The failed resume left the instance unstarted.
    with pytest.raises(InterviewNotStartedError):
        await resumed.reply("Hi again.")
    assert mock_client.complete_structured.await_count == 2


async def _malform_the_kickoff(session: AsyncSession) -> str:
    """Store a malformed `created_at` on the kickoff row of the only conversation,
    so that converting the row raises `ValueError`; return the conversation id."""
    (row,) = await _committed(session, ConversationTable)
    kickoff = await session.get_one(
        MessageTable, conversation_from_table(row).message_ids[0]
    )
    kickoff.created_at = "not-a-date"
    await session.commit()
    return row.id


async def test_resume_with_a_malformed_row_leaves_the_interview_unstarted(
    interview: GeneratorInterview,
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
) -> None:
    await interview.start()
    conversation_id = await _malform_the_kickoff(async_session)
    resumed = GeneratorInterview(mock_client, loader, async_session)

    with pytest.raises(ValueError):
        await resumed.resume(conversation_id)

    with pytest.raises(InterviewNotStartedError):
        await resumed.reply("Hi, I am Alex.")
    assert mock_client.complete_structured.await_count == 1


async def test_a_failed_resume_of_a_completed_interview_leaves_no_completion(
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
) -> None:
    """The instance can still open its own interview, which is not complete."""
    asked = _turn("What is your business?")
    mock_client.complete_structured.side_effect = [
        _AGENT_TURN,
        _DONE_TURN,
        _EXTRACTION,
        _AGENT_TURN,
        asked,
    ]
    iv = GeneratorInterview(mock_client, loader, async_session)
    await iv.start()
    await iv.reply("Ready.")
    conversation_id = await _malform_the_kickoff(async_session)
    # A resume happens in a new session: drop every object the first instance holds.
    async_session.expunge_all()
    resumed = GeneratorInterview(mock_client, loader, async_session)

    with pytest.raises(ValueError):
        await resumed.resume(conversation_id)

    await resumed.start()
    assert await resumed.reply("Hi, I am Alex.") == asked


async def _store_generator_metadata(
    session: AsyncSession, metadata: dict[str, object]
) -> str:
    """Store `metadata` on the Generator message of the only conversation, opened by
    `start()`; return the conversation id."""
    (row,) = await _committed(session, ConversationTable)
    reply = await session.get_one(
        MessageTable, conversation_from_table(row).message_ids[1]
    )
    reply.metadata_json = json.dumps(metadata)
    await session.commit()
    return row.id


async def test_resume_with_a_stored_turn_no_longer_valid_raises(
    interview: GeneratorInterview,
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
) -> None:
    """The turn fails at the resume, once; the instance stays unstarted."""
    await interview.start()
    conversation_id = await _store_generator_metadata(
        async_session, {"ready_to_generate": False}
    )
    resumed = GeneratorInterview(mock_client, loader, async_session)

    with pytest.raises(ValidationError):
        await resumed.resume(conversation_id)

    with pytest.raises(InterviewNotStartedError):
        await resumed.reply("Hi, I am Alex.")
    assert mock_client.complete_structured.await_count == 1


async def test_a_resumed_turn_replays_its_stored_text(
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
) -> None:
    """The stored text wins over a `message` key in the stored state."""
    opening = _turn("Who are you?")
    mock_client.complete_structured.side_effect = [opening, _turn("Q2?")]
    await GeneratorInterview(mock_client, loader, async_session).start()
    conversation_id = await _store_generator_metadata(
        async_session,
        {
            "ready_to_generate": False,
            "missing_mandatory_info": [],
            "message": "Injected.",
        },
    )
    resumed = GeneratorInterview(mock_client, loader, async_session)
    await resumed.resume(conversation_id)

    await resumed.reply("I am Alex.")

    assert mock_client.complete_structured.await_args.args[0] == [
        {"role": "user", "content": _KICKOFF},
        _replayed(opening),
        {"role": "user", "content": "I am Alex."},
    ]


# --- Error handling ---


async def test_reply_after_the_conclusion_raises_without_an_llm_call(
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
) -> None:
    mock_client.complete_structured.side_effect = [
        _AGENT_TURN,
        _DONE_TURN,
        _EXTRACTION,
    ]
    iv = GeneratorInterview(mock_client, loader, async_session)
    await iv.start()
    await iv.reply("Ready.")
    (row,) = await _committed(async_session, ConversationTable)

    with pytest.raises(InterviewCompletedError) as excinfo:
        await iv.reply("One more thing.")

    assert excinfo.value.conversation_id == row.id
    assert mock_client.complete_structured.await_count == 3
    assert len(await _committed(async_session, BusinessContextTable)) == 1


async def test_reply_after_resuming_a_completed_interview_raises(
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
) -> None:
    mock_client.complete_structured.side_effect = [
        _AGENT_TURN,
        _DONE_TURN,
        _EXTRACTION,
    ]
    iv = GeneratorInterview(mock_client, loader, async_session)
    await iv.start()
    await iv.reply("Ready.")
    (row,) = await _committed(async_session, ConversationTable)
    # A resume happens in a new session: drop every object the first instance holds.
    async_session.expunge_all()
    resumed = GeneratorInterview(mock_client, loader, async_session)
    await resumed.resume(row.id)

    with pytest.raises(InterviewCompletedError):
        await resumed.reply("One more thing.")

    assert mock_client.complete_structured.await_count == 3
    assert len(await _committed(async_session, BusinessContextTable)) == 1


async def test_resume_reads_the_completion_from_the_business_context(
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
) -> None:
    """The context row, not the last turn's flag, makes an interview complete: once
    the row is gone, a concluded conversation accepts a reply again."""
    asked = _turn("Anything else?")
    mock_client.complete_structured.side_effect = [
        _AGENT_TURN,
        _DONE_TURN,
        _EXTRACTION,
        asked,
    ]
    iv = GeneratorInterview(mock_client, loader, async_session)
    await iv.start()
    await iv.reply("Ready.")
    (context,) = await _committed(async_session, BusinessContextTable)
    await async_session.delete(context)
    await async_session.commit()
    # A resume happens in a new session: drop every object the first instance holds.
    async_session.expunge_all()
    resumed = GeneratorInterview(mock_client, loader, async_session)
    await resumed.resume(context.conversation_id)

    assert await resumed.reply("One more thing.") == asked


async def test_a_second_start_raises_without_an_llm_call(
    interview: GeneratorInterview,
    mock_client: MagicMock,
    async_session: AsyncSession,
) -> None:
    """An instance holds one conversation: a second `start()` is refused."""
    await interview.start()
    (row,) = await _committed(async_session, ConversationTable)

    with pytest.raises(InterviewAlreadyStartedError) as excinfo:
        await interview.start()

    assert excinfo.value.conversation_id == row.id
    assert mock_client.complete_structured.await_count == 1
    assert len(await _committed(async_session, ConversationTable)) == 1


async def test_start_after_resume_raises_without_an_llm_call(
    interview: GeneratorInterview,
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
) -> None:
    await interview.start()
    (row,) = await _committed(async_session, ConversationTable)
    resumed = GeneratorInterview(mock_client, loader, async_session)
    await resumed.resume(row.id)

    with pytest.raises(InterviewAlreadyStartedError) as excinfo:
        await resumed.start()

    assert excinfo.value.conversation_id == row.id
    assert mock_client.complete_structured.await_count == 1
    assert len(await _committed(async_session, ConversationTable)) == 1


async def test_resume_on_a_started_interview_raises_without_a_query(
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
) -> None:
    """The instance keeps its own conversation: its next reply replays it alone."""
    opening = _turn("Who are you?")
    mock_client.complete_structured.side_effect = [opening, _turn("Hi!"), _turn("Q2?")]
    first = GeneratorInterview(mock_client, loader, async_session)
    await first.start()
    (first_row,) = await _committed(async_session, ConversationTable)
    await GeneratorInterview(mock_client, loader, async_session).start()
    rows = await _committed(async_session, ConversationTable)
    (other_id,) = [row.id for row in rows if row.id != first_row.id]

    with _recorded_sql(async_session) as statements:
        with pytest.raises(InterviewAlreadyStartedError) as excinfo:
            await first.resume(other_id)

    assert statements == []
    assert excinfo.value.conversation_id == first_row.id
    await first.reply("I am Alex.")
    assert mock_client.complete_structured.await_args.args[0] == [
        {"role": "user", "content": _KICKOFF},
        _replayed(opening),
        {"role": "user", "content": "I am Alex."},
    ]


# --- Failed commit ---


def _taken_message(message_id: str) -> MessageTable:
    """A stored message whose id the next interview message will reuse."""
    return MessageTable(
        id=message_id,
        from_agent="user",
        to_agent="generator",
        content="Earlier message.",
        metadata_json="{}",
        parent_message_id=None,
        created_at="2026-12-08T10:00:00+00:00",
    )


async def test_closing_reply_after_another_instance_concluded_raises_completed(
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
) -> None:
    """Two instances of one conversation both conclude: the database refuses the
    second context, the turn is rolled back and the instance becomes complete."""
    mock_client.complete_structured.side_effect = [
        _AGENT_TURN,
        _DONE_TURN,
        _EXTRACTION,
        _DONE_TURN,
        _EXTRACTION,
    ]
    first = GeneratorInterview(mock_client, loader, async_session)
    await first.start()
    (row,) = await _committed(async_session, ConversationTable)
    second = GeneratorInterview(mock_client, loader, async_session)
    await second.resume(row.id)
    await first.reply("Ready.")

    with pytest.raises(InterviewCompletedError):
        await second.reply("Ready too.")

    # No rollback before this query: it fails unless the interview rolled back.
    assert len((await async_session.exec(select(MessageTable))).all()) == 4
    with pytest.raises(InterviewCompletedError):
        await second.reply("One more thing.")
    assert mock_client.complete_structured.await_count == 5
    assert len(await _committed(async_session, BusinessContextTable)) == 1
    (row,) = await _committed(async_session, ConversationTable)
    assert len(conversation_from_table(row).message_ids) == 4


async def test_reply_cancelled_during_its_commit_stores_nothing(
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A cancellation in `commit()` is rolled back: the next turn, which commits the
    session, stores none of the cancelled turn's rows."""
    first = _turn("Q1?")
    mock_client.complete_structured.side_effect = [first, _turn("Q2?"), _turn("Q2?")]
    iv = GeneratorInterview(mock_client, loader, async_session)
    await iv.start()
    entered = asyncio.Event()

    async def blocked_commit() -> None:
        entered.set()
        await asyncio.Event().wait()  # never set: only the cancellation ends it

    monkeypatch.setattr(async_session, "commit", blocked_commit)
    task = asyncio.create_task(iv.reply("Evenings, weekdays only."))
    await entered.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    monkeypatch.undo()
    await iv.reply("Evenings, weekdays only.")
    assert mock_client.complete_structured.await_args.args[0] == [
        {"role": "user", "content": _KICKOFF},
        _replayed(first),
        {"role": "user", "content": "Evenings, weekdays only."},
    ]
    assert len(await _committed(async_session, MessageTable)) == 4
    (row,) = await _committed(async_session, ConversationTable)
    assert len(conversation_from_table(row).message_ids) == 4


async def test_reply_with_a_failed_commit_rolls_back_and_keeps_memory(
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A commit failing for another reason (a message id already taken) is rolled
    back and re-raised; nothing of the turn is stored or kept in memory, so the
    same text can be sent again."""
    first = _turn("Q1?")
    mock_client.complete_structured.side_effect = [
        first,
        _turn("Q2?"),
        _turn("Q2?"),
    ]
    iv = GeneratorInterview(mock_client, loader, async_session)
    await iv.start()
    async_session.add(_taken_message("taken"))
    await async_session.commit()
    ids = iter(["taken", "id-a", "id-b", "id-c"])
    monkeypatch.setattr(
        "adjents.generator.interview.uuid", SimpleNamespace(uuid4=lambda: next(ids))
    )

    with pytest.raises(IntegrityError) as exc_info:
        await iv.reply("Evenings, weekdays only.")
    assert "Evenings, weekdays only." not in str(exc_info.value)

    # No rollback before this query: it fails unless the interview rolled back.
    assert len((await async_session.exec(select(MessageTable))).all()) == 3
    await iv.reply("Evenings, weekdays only.")
    assert mock_client.complete_structured.await_args.args[0] == [
        {"role": "user", "content": _KICKOFF},
        _replayed(first),
        {"role": "user", "content": "Evenings, weekdays only."},
    ]
    assert len(await _committed(async_session, MessageTable)) == 5
    (row,) = await _committed(async_session, ConversationTable)
    assert len(conversation_from_table(row).message_ids) == 4


async def test_start_with_a_failed_commit_leaves_the_interview_unstarted(
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Nothing stored, nothing started: `reply()` is refused before any LLM call,
    and `start()` can be called again on the same session."""
    async_session.add(_taken_message("taken"))
    await async_session.commit()
    ids = iter(["conv-1", "taken", "id-a", "conv-2", "id-b", "id-c"])
    monkeypatch.setattr(
        "adjents.generator.interview.uuid", SimpleNamespace(uuid4=lambda: next(ids))
    )
    iv = GeneratorInterview(mock_client, loader, async_session)

    with pytest.raises(IntegrityError):
        await iv.start()

    with pytest.raises(InterviewNotStartedError):
        await iv.reply("Hello?")
    assert mock_client.complete_structured.await_count == 1
    await iv.start()
    assert len(await _committed(async_session, ConversationTable)) == 1
    assert len(await _committed(async_session, MessageTable)) == 3


async def test_reply_whose_commit_fails_keeps_memory_and_the_stored_conversation(
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The COMMIT itself can fail (SQLite's "database is locked" while another
    process writes) after `merge()` flushed the turn's rows: the rollback undoes
    them, and memory stays as it was. No constraint reaches this path, hence the
    patched commit."""
    first = _turn("Q1?")
    mock_client.complete_structured.side_effect = [
        first,
        _turn("Q2?"),
        _turn("Q2?"),
    ]
    iv = GeneratorInterview(mock_client, loader, async_session)
    await iv.start()
    locked = OperationalError("COMMIT", None, Exception("database is locked"))

    with monkeypatch.context() as patch:
        patch.setattr(async_session, "commit", AsyncMock(side_effect=locked))
        with pytest.raises(OperationalError):
            await iv.reply("Evenings, weekdays only.")

    # No rollback before this query: it fails unless the interview rolled back.
    assert len((await async_session.exec(select(MessageTable))).all()) == 2
    await iv.reply("Evenings, weekdays only.")
    assert mock_client.complete_structured.await_args.args[0] == [
        {"role": "user", "content": _KICKOFF},
        _replayed(first),
        {"role": "user", "content": "Evenings, weekdays only."},
    ]
    assert len(await _committed(async_session, MessageTable)) == 4
    (row,) = await _committed(async_session, ConversationTable)
    assert len(conversation_from_table(row).message_ids) == 4


async def test_ordinary_reply_failing_while_a_context_exists_raises_the_db_error(
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only a closing turn can break "one context per conversation": another
    failure is not reported as a completed interview, even once a context exists."""
    mock_client.complete_structured.side_effect = [
        _AGENT_TURN,
        _DONE_TURN,
        _EXTRACTION,
        _turn("Q?"),
    ]
    first = GeneratorInterview(mock_client, loader, async_session)
    await first.start()
    (row,) = await _committed(async_session, ConversationTable)
    second = GeneratorInterview(mock_client, loader, async_session)
    await second.resume(row.id)
    await first.reply("Ready.")
    async_session.add(_taken_message("taken"))
    await async_session.commit()
    ids = iter(["taken", "id-a"])
    monkeypatch.setattr(
        "adjents.generator.interview.uuid", SimpleNamespace(uuid4=lambda: next(ids))
    )

    with pytest.raises(IntegrityError, match="messages.id"):
        await second.reply("Not quite ready.")


# --- LLM call contract (ADR 0012) ---


async def test_interview_turns_use_medium_effort(
    interview: GeneratorInterview,
    mock_client: MagicMock,
) -> None:
    await interview.start()
    await interview.reply("Hi, I am Alex.")
    efforts = [
        call.kwargs["effort"]
        for call in mock_client.complete_structured.await_args_list
    ]
    assert efforts == ["medium", "medium"]


async def test_business_context_extraction_uses_medium_effort(
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
) -> None:
    mock_client.complete_structured.side_effect = [
        _AGENT_TURN,
        _DONE_TURN,
        _EXTRACTION,
    ]
    iv = GeneratorInterview(mock_client, loader, async_session)
    await iv.start()
    await iv.reply("I am ready to build my team.")
    extraction = mock_client.complete_structured.await_args
    assert extraction.kwargs["output_type"] is BusinessContextExtraction
    assert extraction.kwargs["effort"] == "medium"


async def test_refusal_propagates_without_retry(
    mock_client: MagicMock,
    loader: PromptLoader,
    async_session: AsyncSession,
) -> None:
    """Retrying a refused request would likely be refused again — and paid."""
    mock_client.complete_structured.side_effect = LLMRefusalError(
        model="m", category="cyber", explanation=None
    )
    iv = GeneratorInterview(mock_client, loader, async_session)
    with pytest.raises(LLMRefusalError):
        await iv.start()
    assert mock_client.complete_structured.await_count == 1
