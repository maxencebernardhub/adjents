"""Generator Agent interview orchestration."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from pydantic import ValidationError
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from adjents.db.convert import (
    business_context_to_table,
    conversation_from_table,
    conversation_to_table,
    message_from_table,
    message_to_table,
)
from adjents.db.tables import BusinessContextTable, ConversationTable, MessageTable
from adjents.generator.models import BusinessContext
from adjents.llm.anthropic_client import AnthropicClient
from adjents.llm.types import Effort
from adjents.messaging.models import Conversation, Message
from adjents.prompts.loader import PromptLoader

_GENERATOR_ID = "generator"
_MAX_RETRIES = 3
# Interim: moves into the router's per-role table in step 10 (ADR 0012).
_TURN_EFFORT: Effort = "medium"
_EXTRACTION_EFFORT: Effort = "medium"


@dataclass
class InterviewResponse:
    message: str
    ready_to_generate: bool
    missing_mandatory_info: list[str]


class InterviewError(Exception): ...


class InterviewNotStartedError(InterviewError):
    """`reply()` was called before `start()` or `resume()`."""

    def __init__(self) -> None:
        super().__init__("Interview not started: call start() or resume() first.")


class ConversationNotFoundError(InterviewError):
    """No stored conversation has the id given to `resume()`.

    Attributes:
        conversation_id: The id that was looked up.
    """

    def __init__(self, *, conversation_id: str) -> None:
        super().__init__(f"Conversation {conversation_id!r} not found.")
        self.conversation_id = conversation_id


class ConversationCorruptedError(InterviewError):
    """A stored conversation lists messages that are not in the database.

    Raised by `resume()` instead of resuming from an incomplete transcript. The
    message names ids only, never content.

    Attributes:
        conversation_id: The conversation being resumed.
        missing_message_ids: Ids listed by the conversation without a stored
            message, in conversation order.
    """

    def __init__(self, *, conversation_id: str, missing_message_ids: list[str]) -> None:
        super().__init__(
            f"Conversation {conversation_id!r} lists {len(missing_message_ids)} "
            f"message(s) missing from the database: {missing_message_ids}."
        )
        self.conversation_id = conversation_id
        self.missing_message_ids = missing_message_ids


class InterviewCompletedError(InterviewError):
    """The interview is complete (its business context exists): no reply accepted.

    Attributes:
        conversation_id: The completed conversation.
    """

    def __init__(self, *, conversation_id: str) -> None:
        super().__init__(f"Interview {conversation_id!r} is complete.")
        self.conversation_id = conversation_id


class GeneratorInterview:
    def __init__(
        self,
        client: AnthropicClient,
        prompt_loader: PromptLoader,
        session: AsyncSession,
    ) -> None:
        self._client = client
        self._loader = prompt_loader
        self._session = session
        self._conversation: Conversation | None = None
        self._messages: list[Message] = []
        self._completed: bool = False
        # Never read: holding the row keeps it in the session's identity map, which
        # holds weak references, so `merge()` updates it without a SELECT.
        self._conversation_row: ConversationTable | None = None

    async def start(self) -> str:
        prompt = self._loader.get("generator/interview")
        kickoff = str(prompt.frontmatter.get("kickoff_message", "Hello."))
        raw = await self._call_llm(
            prompt.content, [{"role": "user", "content": kickoff}]
        )
        response = self._parse_response(raw)

        # Not set on the instance yet: the interview starts once the commit succeeded.
        conversation = Conversation(
            id=str(uuid.uuid4()),
            participant_agents=[_GENERATOR_ID, "user"],
            message_ids=[],
            started_at=datetime.now(UTC),
        )
        kickoff_msg = self._make_message("user", _GENERATOR_ID, kickoff)
        agent = self._make_message(_GENERATOR_ID, "user", raw)
        await self._persist_messages(conversation, [kickoff_msg, agent])
        return response.message

    async def reply(self, user_message: str) -> InterviewResponse:
        if self._conversation is None:
            raise InterviewNotStartedError()
        if self._completed:
            raise InterviewCompletedError(conversation_id=self._conversation.id)

        # A turn is all or nothing: the user message is stored with the reply, so a
        # failed call stores nothing and the caller can send the same text again.
        user_msg = self._make_message("user", _GENERATOR_ID, user_message)
        system = self._loader.get("generator/interview").content
        history = [
            *self._build_llm_messages(),
            {"role": "user", "content": user_message},
        ]
        raw = await self._call_llm(system, history)
        response = self._parse_response(raw)

        agent_msg = self._make_message(_GENERATOR_ID, "user", raw)
        turn = [user_msg, agent_msg]
        # The closing turn includes its product: a failed extraction stores nothing
        # either, and resending the same answer runs turn and extraction again.
        business_context = None
        if response.ready_to_generate:
            business_context = await self._build_business_context(
                [*self._messages, *turn]
            )
        await self._persist_messages(self._conversation, turn, business_context)
        if business_context is not None:
            self._completed = True

        return response

    async def resume(self, conversation_id: str) -> None:
        result = await self._session.exec(
            select(ConversationTable).where(ConversationTable.id == conversation_id)
        )
        row = result.first()
        if row is None:
            raise ConversationNotFoundError(conversation_id=conversation_id)
        conversation = conversation_from_table(row)
        msg_result = await self._session.exec(
            select(MessageTable).where(
                col(MessageTable.id).in_(conversation.message_ids)
            )
        )
        # SQLite returns the rows in primary key order: `message_ids` gives the order.
        rows_by_id = {msg_row.id: msg_row for msg_row in msg_result.all()}
        missing = [i for i in conversation.message_ids if i not in rows_by_id]
        if missing:
            raise ConversationCorruptedError(
                conversation_id=conversation_id, missing_message_ids=missing
            )
        # Complete once its business context exists (one per interview).
        self._completed = await self._context_exists(conversation_id)
        self._conversation = conversation
        self._conversation_row = row
        self._messages = [
            message_from_table(rows_by_id[i]) for i in conversation.message_ids
        ]

    async def _call_llm(self, system: str, messages: list[dict[str, str]]) -> str:
        current = list(messages)
        last_raw = ""
        for attempt in range(_MAX_RETRIES):
            last_raw = await self._client.complete(
                current, effort=_TURN_EFFORT, system=system
            )
            try:
                json.loads(last_raw)
                return last_raw
            except json.JSONDecodeError:
                if attempt < _MAX_RETRIES - 1:
                    current = [
                        *current,
                        {"role": "assistant", "content": last_raw},
                        {
                            "role": "user",
                            "content": "Respond with a valid JSON object only.",
                        },
                    ]
        raise InterviewError(
            f"LLM failed to return valid JSON after {_MAX_RETRIES} attempts. "
            f"Last response: {last_raw[:200]!r}"
        )

    def _parse_response(self, raw: str) -> InterviewResponse:
        try:
            data = json.loads(raw)
            return InterviewResponse(
                message=str(data["message"]),
                ready_to_generate=bool(data.get("ready_to_generate", False)),
                missing_mandatory_info=list(data.get("missing_mandatory_info", [])),
            )
        except (json.JSONDecodeError, KeyError, TypeError) as exc:
            raise InterviewError(f"Invalid LLM response: {exc}") from exc

    def _build_llm_messages(self) -> list[dict[str, str]]:
        result: list[dict[str, str]] = []
        for msg in self._messages:
            if msg.from_agent == "user":
                result.append({"role": "user", "content": msg.content})
            elif msg.from_agent == _GENERATOR_ID:
                result.append({"role": "assistant", "content": msg.content})
        return result

    def _make_message(self, from_agent: str, to_agent: str, content: str) -> Message:
        return Message(
            id=str(uuid.uuid4()),
            from_agent=from_agent,
            to_agent=to_agent,
            content=content,
            metadata={},
            parent_message_id=None,
            created_at=datetime.now(UTC),
        )

    async def _persist_messages(
        self,
        base: Conversation,
        messages: list[Message],
        business_context: BusinessContext | None = None,
    ) -> None:
        conversation = Conversation(
            id=base.id,
            participant_agents=base.participant_agents,
            message_ids=[*base.message_ids, *(m.id for m in messages)],
            started_at=base.started_at,
        )
        # `merge()` autoflushes the pending rows, so a constraint can fail there as
        # well as at the commit: the whole write is guarded.
        try:
            for msg in messages:
                self._session.add(message_to_table(msg))
            if business_context is not None:
                self._session.add(business_context_to_table(business_context))
            row = await self._session.merge(conversation_to_table(conversation))
            await self._session.commit()
        except Exception as exc:
            # The session refuses every query until it is rolled back.
            await self._session.rollback()
            # Only a closing turn can break "one context per conversation": another
            # instance of this conversation concluded first.
            if business_context is not None and await self._context_exists(
                conversation.id
            ):
                self._completed = True
                raise InterviewCompletedError(conversation_id=conversation.id) from exc
            raise
        # Memory follows the database: updated only once the commit succeeded.
        self._conversation = conversation
        self._conversation_row = row
        self._messages.extend(messages)

    async def _context_exists(self, conversation_id: str) -> bool:
        result = await self._session.exec(
            select(BusinessContextTable.id).where(
                BusinessContextTable.conversation_id == conversation_id
            )
        )
        return result.first() is not None

    async def _build_business_context(self, messages: list[Message]) -> BusinessContext:
        if self._conversation is None:
            raise InterviewError("Interview not started. Call start() first.")
        system = self._loader.get("generator/extract_business_context").content
        transcript = self._build_transcript(messages)
        raw = await self._client.complete(
            [{"role": "user", "content": transcript}],
            effort=_EXTRACTION_EFFORT,
            system=system,
        )
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise InterviewError(
                "BusinessContext extraction failed: invalid JSON"
            ) from exc
        data.pop("id", None)
        data.pop("conversation_id", None)
        data.pop("created_at", None)
        try:
            bc = BusinessContext(
                id=str(uuid.uuid4()),
                conversation_id=self._conversation.id,
                created_at=datetime.now(UTC),
                **data,
            )
        except ValidationError as exc:
            raise InterviewError(
                f"BusinessContext extraction failed: invalid fields — {exc}"
            ) from exc
        return bc

    def _build_transcript(self, messages: list[Message]) -> str:
        parts: list[str] = []
        for msg in messages:
            if msg.from_agent == "user":
                parts.append(f"User: {msg.content}")
            elif msg.from_agent == _GENERATOR_ID:
                try:
                    parsed = json.loads(msg.content)
                    text = str(parsed.get("message", msg.content))
                except json.JSONDecodeError:
                    text = msg.content
                parts.append(f"Agent: {text}")
        return "\n\n".join(parts)
