"""Smoke test — Generator Agent interview.

Linked feature : feat/generator-agent-interview
Key files      : adjents/generator/interview.py
                 adjents/prompts/generator/interview.md
                 adjents/prompts/generator/extract_business_context.md

Runs a scripted conversation with the real Anthropic API (model chosen by
LLMRouter.get_generator_client()) and verifies that a BusinessContext is
produced at the end. Uses an in-memory SQLite DB — does not touch
data/adjents.db. Makes paid API calls.

Usage (from backend/):
    uv run python scripts/smoke_generator_interview.py [--llm-debug]

Requirements:
    ANTHROPIC_API_KEY set in .env (backend/ or project root) or in environment.
"""

import argparse
import asyncio
import os
import sys
from pathlib import Path

from _common import LLM_DEBUG_HELP, configure_llm_logging
from dotenv import load_dotenv
from sqlmodel import select

from adjents.db.convert import business_context_from_table
from adjents.db.engine import create_db_and_tables, make_engine, make_session_factory
from adjents.db.tables import BusinessContextTable
from adjents.generator.interview import GeneratorInterview, InterviewError
from adjents.llm.errors import LLMOutputValidationError, LLMResponseError
from adjents.prompts.loader import PromptLoader
from adjents.router.router import LLMConfigError, LLMRouter

# --- Scripted turns (Alex Chen scenario from the roleplay spec) ---
# Reference: docs/specs/2026-05-20-generator-agent-interview-roleplay.md

_SCRIPTED_TURNS = [
    (
        "Hi, I'm Alex Chen. I'm a salaried UX designer specialised in mobile apps "
        "(iOS / Android) and I want to go freelance."
    ),
    (
        "I've worked on mobile app redesigns for 3 years, about 30 releases. "
        "I use Figma, Miro, Sketch, and Hotjar. "
        "Clients were internal B2C product teams."
    ),
    (
        "I'd like to target startups mainly, but I'm open to SMEs and agencies. "
        "I'm scared of everything non-design: admin, accounting, invoicing, "
        "prospecting, and LinkedIn communication."
        "I live in Paris and would like to work with french companies only."
    ),
    (
        "A friend advised auto-entrepreneur status. "
        "I have about 200 LinkedIn contacts. "
        "I want to start now, working evenings 18:00-23:00 (weekdays only) "
        "while keeping my day job."
    ),
    (
        "For external communications (prospects, clients) I want to validate first. "
        "For everything else agents can go fully autonomous. "
        "My goal is at least 2000€ net per month; fixed costs are about 1000€/month. "
        "My target daily rate is 450€."
    ),
    (
        "No one else covers those domains. "
        "Oh — I'd like to call my company Luminescence. "
        "I've already set up a pro address, alex@luminescence.com, on Google "
        "Workspace, and opened a Qonto business account. "
        "I think that's everything."
    ),
    (
        "For prospecting: find and qualify startup leads, draft outreach messages "
        "for my review. "
        "For LinkedIn: draft posts about UX twice a week for my approval. "
        "For admin and accounting: issue invoices, chase late payments, "
        "handle URSSAF declarations and track expenses."
    ),
]

# Fallback closing answers used if the interview is not complete after _SCRIPTED_TURNS
_CLOSING_TURNS = [
    "Nothing else to add for now.",
    "No, I think we've covered all the domains I want to delegate.",
    "Yes, I'm ready to build my team!",
]

_WIDTH = 72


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


async def run() -> None:
    parser = argparse.ArgumentParser(description="Generator Agent interview smoke")
    parser.add_argument("--llm-debug", action="store_true", help=LLM_DEBUG_HELP)
    configure_llm_logging(parser.parse_args().llm_debug)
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

    total_turns = len(_SCRIPTED_TURNS) + len(_CLOSING_TURNS)
    print()
    _hr("═")
    print("  Smoke test — Generator Agent Interview")
    print(f"  Model: {client.model}  |  Max turns: {total_turns}")
    _hr("═")

    # The production factories: schema version guard, `expire_on_commit=False`.
    engine = make_engine("sqlite+aiosqlite://")
    await create_db_and_tables(engine)

    prompts_dir = Path(__file__).parent.parent / "adjents" / "prompts"
    loader = PromptLoader(prompts_dir)

    async with make_session_factory(engine)() as session:
        interview = GeneratorInterview(client, loader, session)

        try:
            opening = await interview.start()
        except (InterviewError, LLMResponseError, LLMOutputValidationError) as exc:
            print(f"\nERROR during start(): {type(exc).__name__}: {exc}")
            sys.exit(1)

        _print_turn("Agent  (opening)", opening.message)
        completed = False

        for i, user_text in enumerate(_SCRIPTED_TURNS, 1):
            _print_turn(f"User   (turn {i})", user_text)
            try:
                response = await interview.reply(user_text)
            except (InterviewError, LLMResponseError, LLMOutputValidationError) as exc:
                print(f"\nERROR on turn {i}: {type(exc).__name__}: {exc}")
                sys.exit(1)
            _print_turn(f"Agent  (turn {i})", response.message)
            if response.missing_mandatory_info:
                print(f"\n  Still missing: {response.missing_mandatory_info}")
            if response.ready_to_generate:
                print("\n  ✓ ready_to_generate = True")
                completed = True
                break

        if not completed:
            print("\n  — Scripted turns exhausted; running closing sequence —")
            for j, closing_text in enumerate(_CLOSING_TURNS, 1):
                _print_turn(f"User   (closing {j})", closing_text)
                try:
                    response = await interview.reply(closing_text)
                except (
                    InterviewError,
                    LLMResponseError,
                    LLMOutputValidationError,
                ) as exc:
                    print(f"\nERROR on closing turn {j}: {type(exc).__name__}: {exc}")
                    sys.exit(1)
                _print_turn(f"Agent  (closing {j})", response.message)
                if response.ready_to_generate:
                    print("\n  ✓ ready_to_generate = True")
                    completed = True
                    break

        print()
        _hr("═")
        rows = (await session.exec(select(BusinessContextTable))).all()
        if rows:
            bc = business_context_from_table(rows[0])
            print("  ✓ BusinessContext created")
            print(f"  business_name     : {bc.business_name}")
            print(f"  founder_name      : {bc.founder_name}")
            print(f"  language          : {bc.language}")
            print(f"  legal_status      : {bc.legal_status}")
            print(f"  domains_to_staff  : {bc.domains_to_staff}")
            print(f"  user_availability : {bc.user_availability}")
            print(f"  tasks_to_delegate : {len(bc.tasks_to_delegate)} items")
            print(f"  conversation_id   : {bc.conversation_id}")
        else:
            print("  ✗ No BusinessContext — interview did not reach ready_to_generate.")
            print("    Extend _SCRIPTED_TURNS or _CLOSING_TURNS to cover more ground.")
            sys.exit(1)
        _hr("═")
        print()

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(run())
