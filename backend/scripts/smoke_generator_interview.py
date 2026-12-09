"""Smoke test — Generator Agent interview.

Linked feature : feat/generator-agent-interview
Key files      : adjents/generator/interview.py
                 adjents/prompts/generator/interview.md
                 adjents/prompts/generator/extract_business_context.md
                 adjents/prompts/generator/output_correction.md
                 scripts/_interview_scenarios.py (the scenarios)

Plays one scripted scenario against the real Anthropic API (model chosen by
LLMRouter.get_generator_client()) until the interview concludes, resuming it in a
new session partway through, as after a restart. Then checks automatically where
it concluded, the format of the Generator's replies and the extracted
BusinessContext, prints every field of that context, the checks and a reading list
of what only a human can judge. Exits 1 if a check fails. Uses an in-memory SQLite
DB — does not touch data/adjents.db. Makes paid API calls.

Usage (from backend/):
    uv run python scripts/smoke_generator_interview.py [--scenario NAME] [--llm-debug]

Requirements:
    ANTHROPIC_API_KEY set in .env (backend/ or project root) or in environment.
"""

import argparse
import asyncio
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from _common import LLM_DEBUG_HELP, configure_llm_logging
from _interview_scenarios import SCENARIOS, Expect, Scenario
from dotenv import load_dotenv
from sqlalchemy.ext.asyncio import async_sessionmaker
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from adjents.db.convert import business_context_from_table
from adjents.db.engine import create_db_and_tables, make_engine, make_session_factory
from adjents.db.tables import BusinessContextTable, ConversationTable
from adjents.generator.interview import GeneratorInterview
from adjents.generator.interview_errors import InterviewError
from adjents.generator.models import BusinessContext, InterviewTurn
from adjents.llm.anthropic_client import AnthropicClient
from adjents.llm.errors import LLMOutputValidationError, LLMResponseError
from adjents.prompts.loader import PromptLoader
from adjents.router.router import LLMConfigError, LLMRouter

_WIDTH = 72
_INTERVIEW_ERRORS = (InterviewError, LLMResponseError, LLMOutputValidationError)


@dataclass(frozen=True)
class Check:
    """One automatic check of the run: its name, its outcome, what was found."""

    name: str
    passed: bool
    detail: str = ""


@dataclass(frozen=True)
class Reply:
    """A Generator reply, labelled by the user turn it answers."""

    label: str
    turn: InterviewTurn


def _hr(char: str = "─") -> None:
    print(char * _WIDTH)


def _print_turn(label: str, text: str) -> None:
    print()
    _hr()
    print(f"  {label}")
    _hr()
    print(text)


def _load_env() -> None:
    backend_env = Path(__file__).parent.parent / ".env"
    root_env = Path(__file__).parent.parent.parent / ".env"
    load_dotenv(backend_env)
    load_dotenv(root_env, override=False)


# --- Checks ---


def _normalized(text: str) -> str:
    """`text` for a comparison ignoring case, with hyphens read as spaces."""
    return text.casefold().replace("-", " ")


def _check_expectation(context: BusinessContext, expect: Expect) -> Check:
    """Check one expected fact of the extracted context (rules: `FieldRule`)."""
    values = [getattr(context, name) for name in expect.fields]
    name = f"{' + '.join(expect.fields)} {expect.rule} {expect.value!r}"
    shown = values[0] if len(values) == 1 else values
    if expect.rule == "equals":
        actual = values[0]
        actual = tuple(actual) if isinstance(actual, list) else actual
        return Check(name, actual == expect.value, f"got {shown!r}")
    items = [
        v for value in values for v in (value if isinstance(value, list) else [value])
    ]
    if expect.rule == "not_empty":
        filled = any(item is not None and str(item).strip() for item in items)
        return Check(name, filled, f"got {shown!r}")
    text = _normalized("\n".join(str(item) for item in items if item is not None))
    needles = expect.value if isinstance(expect.value, tuple) else (str(expect.value),)
    found = [_normalized(needle) in text for needle in needles]
    passed = all(found) if expect.rule == "contains_all" else any(found)
    return Check(name, passed, f"got {shown!r}")


def _format_checks(replies: list[Reply]) -> list[Check]:
    """The chat window shows the text as written, markdown symbols included.

    Only the symbols that read badly as plain text fail a check: bold and headings.
    """
    rules = (
        ("no bold (**) in any reply", lambda line: "**" in line),
        ("no line starting with #", lambda line: line.lstrip().startswith("#")),
    )
    checks = []
    for name, breaks in rules:
        offending = [
            r.label
            for r in replies
            if any(breaks(line) for line in r.turn.message.splitlines())
        ]
        checks.append(Check(name, not offending, ", ".join(offending)))
    return checks


def _emoji_count(replies: list[Reply]) -> int:
    """Characters in the main emoji blocks: information only, never a failure."""
    return sum(
        1
        for r in replies
        for char in r.turn.message
        if 0x1F000 <= ord(char) <= 0x1FAFF or 0x2600 <= ord(char) <= 0x27BF
    )


def _dash_lines(replies: list[Reply]) -> str:
    """Lines starting with "-": a plain-text list reads as written, so information
    only, never a failure. Returns their number and the replies holding them."""
    counts = {
        r.label: sum(
            line.lstrip().startswith("-") for line in r.turn.message.splitlines()
        )
        for r in replies
    }
    labels = [label for label, count in counts.items() if count]
    where = f" ({', '.join(labels)})" if labels else ""
    return f"{sum(counts.values())}{where}"


def _turn_checks(
    scenario: Scenario, replies: list[Reply], concluded_on: int | None
) -> list[Check]:
    """Where the interview concluded, and the items each marked turn leaves missing."""
    if concluded_on is None:
        conclusion = Check("concludes on a 'yes' turn", False, "never concluded")
    else:
        turn = scenario.turns[concluded_on]
        conclusion = Check(
            "concludes on a 'yes' turn",
            turn.may_conclude,
            f"concluded on turn {concluded_on + 1}: {turn.text!r}",
        )
    checks = [conclusion]
    # replies[0] answers the kickoff; replies[i] answers turns[i - 1].
    for index, turn in enumerate(scenario.turns):
        if not turn.expect_missing:
            continue
        name = f"turn {index + 1} leaves {list(turn.expect_missing)} missing"
        if index + 1 >= len(replies):
            checks.append(Check(name, False, "turn not reached"))
            continue
        missing = replies[index + 1].turn.missing_mandatory_info
        passed = set(turn.expect_missing) <= set(missing)
        checks.append(Check(name, passed, f"missing: {missing}"))
    return checks


# --- Run ---


async def _resume(
    factory: async_sessionmaker[AsyncSession],
    client: AnthropicClient,
    loader: PromptLoader,
) -> tuple[AsyncSession, GeneratorInterview, str]:
    """A new session and a new instance resuming the only stored conversation."""
    session = factory()
    conversation_id = (await session.exec(select(ConversationTable.id))).one()
    interview = GeneratorInterview(client, loader, session)
    await interview.resume(conversation_id)
    return session, interview, conversation_id


async def _play(
    scenario: Scenario,
    factory: async_sessionmaker[AsyncSession],
    client: AnthropicClient,
    loader: PromptLoader,
) -> tuple[list[Reply], int | None, str]:
    """Play the scenario; return the replies, the concluding turn and the id."""
    session = factory()
    interview = GeneratorInterview(client, loader, session)
    replies: list[Reply] = []
    concluded_on: int | None = None
    conversation_id = ""
    try:
        opening = await interview.start()
        replies.append(Reply("opening", opening))
        _print_turn("Agent  (opening)", opening.message)
        for index, turn in enumerate(scenario.turns):
            if index == scenario.resume_after:
                await session.close()
                session, interview, conversation_id = await _resume(
                    factory, client, loader
                )
                print(
                    f"\n  — Resumed conversation {conversation_id} in a new session —"
                )
            label = f"turn {index + 1}"
            _print_turn(f"User   ({label})", turn.text)
            response = await interview.reply(turn.text)
            replies.append(Reply(label, response))
            _print_turn(f"Agent  ({label})", response.message)
            if response.missing_mandatory_info:
                print(f"\n  Still missing: {response.missing_mandatory_info}")
            if response.ready_to_generate:
                print("\n  ✓ ready_to_generate = True")
                concluded_on = index
                break
    except _INTERVIEW_ERRORS as exc:
        print(f"\nERROR after {len(replies)} replies: {type(exc).__name__}: {exc}")
        sys.exit(1)
    finally:
        await session.close()
    return replies, concluded_on, conversation_id


def _report(scenario: Scenario, checks: list[Check], info: list[str]) -> bool:
    """Print the checks, the information and the reading list; True if all passed."""
    print()
    _hr("═")
    print(f"  Checks — scenario {scenario.name}")
    _hr("═")
    for check in checks:
        status = "PASS" if check.passed else "FAIL"
        print(f"  {status}  {check.name}")
        if check.detail:
            print(f"        {check.detail}")
    for line in info:
        print(f"  INFO  {line}")
    print("\n  To read in the transcript above:")
    for item in scenario.read_by_a_human:
        print(f"  - {item}")
    failed = sum(not check.passed for check in checks)
    print(f"\n  {len(checks) - failed} passed, {failed} failed")
    _hr("═")
    print()
    return failed == 0


async def run() -> None:
    parser = argparse.ArgumentParser(description="Generator Agent interview smoke")
    parser.add_argument("--scenario", choices=sorted(SCENARIOS), default="alex")
    parser.add_argument("--llm-debug", action="store_true", help=LLM_DEBUG_HELP)
    args = parser.parse_args()
    configure_llm_logging(args.llm_debug)
    scenario = SCENARIOS[args.scenario]
    # A misspelt field would only fail after the paid calls: refuse it before.
    unknown = {
        name
        for expect in scenario.expectations
        for name in expect.fields
        if name not in BusinessContext.model_fields
    }
    if unknown:
        print(
            f"ERROR: unknown BusinessContext fields in the scenario: {sorted(unknown)}"
        )
        sys.exit(1)
    _load_env()

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        print("ERROR: ANTHROPIC_API_KEY is not set. Add it to .env or export it.")
        sys.exit(1)

    try:
        client = LLMRouter(anthropic_api_key=api_key).get_generator_client()
    except LLMConfigError as exc:
        print(f"ERROR: {exc}")
        sys.exit(1)

    print()
    _hr("═")
    print(f"  Smoke test — Generator Agent Interview — scenario {scenario.name}")
    print(f"  Model: {client.model}  |  Max turns: {len(scenario.turns)}")
    _hr("═")

    # The production factories: schema version guard, `expire_on_commit=False`.
    # In memory, every session shares one connection, so a new session sees the
    # conversation stored by the first one.
    engine = make_engine("sqlite+aiosqlite://")
    await create_db_and_tables(engine)
    factory = make_session_factory(engine)
    loader = PromptLoader(Path(__file__).parent.parent / "adjents" / "prompts")

    replies, concluded_on, conversation_id = await _play(
        scenario, factory, client, loader
    )
    checks = _turn_checks(scenario, replies, concluded_on)
    checks += _format_checks(replies)

    async with factory() as session:
        rows = (await session.exec(select(BusinessContextTable))).all()
    if rows:
        context = business_context_from_table(rows[0])
        print()
        _hr("═")
        print("  BusinessContext")
        _hr("═")
        for name, value in context.model_dump().items():
            print(f"  {name:<28}: {value}")
        checks.append(
            Check(
                "context of the resumed conversation",
                context.conversation_id == conversation_id,
                f"context {context.conversation_id}, resumed {conversation_id}",
            )
        )
        checks += [_check_expectation(context, e) for e in scenario.expectations]
    else:
        checks.append(Check("a BusinessContext exists", False, "none stored"))

    await engine.dispose()
    info = [
        f"emoji in the Generator's replies: {_emoji_count(replies)}",
        f"lines starting with - (plain-text lists): {_dash_lines(replies)}",
    ]
    if not _report(scenario, checks, info):
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(run())
