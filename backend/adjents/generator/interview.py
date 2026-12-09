"""The Generator Agent's onboarding interview, stored turn by turn.

`GeneratorInterview` holds one conversation between the user and the Generator
Agent. Each turn is one structured LLM call returning an `InterviewTurn`: the
Generator's reply, the mandatory items still missing, and whether the user has
agreed to build their team. When they agree, a second call extracts what the user
said (`BusinessContextExtraction`), stored as the conversation's `BusinessContext`.
Both calls go through `complete_structured_with_retry()` (`llm/retry.py`), which
retries once, with the `generator/output_correction` prompt, a reply that fails
validation.

Each turn is written in one transaction once its LLM calls have succeeded: the
user message, the reply and, on the closing turn, the business context. A failed
turn stores nothing, so the caller can send the same text again, and the
instance's memory follows what is stored. `resume()` reloads a stored
conversation, its completion included, without an LLM call.

Place in the flow: onboarding → interview → `BusinessContext` → org generation
(`generator/org_generation.py`), which designs the team from it. The caller (today
`scripts/smoke_generator_interview.py`, later the onboarding API route) passes a
client from `LLMRouter.get_generator_client()`, a `PromptLoader` and an
`AsyncSession`. Prompts: `generator/interview` (system prompt of the turns; its
`kickoff_message` frontmatter key opens the conversation),
`generator/extract_business_context` (system prompt of the extraction) and
`generator/output_correction`. Persistence goes through `db/convert`.

Entry points: `GeneratorInterview` (`start()`, `reply()`, `resume()`) and
`InterviewError` with its subclasses.

Related ADRs: 0002 (domain models vs tables), 0012 (LLM call contract, amended for
structured outputs and the retry of invalid output).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from pydantic import JsonValue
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
from adjents.generator.models import (
    BusinessContext,
    BusinessContextExtraction,
    InterviewTurn,
)
from adjents.llm.anthropic_client import AnthropicClient
from adjents.llm.retry import complete_structured_with_retry
from adjents.llm.types import Effort
from adjents.messaging.models import Conversation, Message
from adjents.prompts.loader import PromptLoader

# The Generator Agent's sentinel in messages: it has no `AgentSpec`.
_GENERATOR_ID = "generator"
# Interim: moves into the router's per-role table in step 10 (ADR 0012).
_TURN_EFFORT: Effort = "medium"
_EXTRACTION_EFFORT: Effort = "medium"


class InterviewError(Exception):
    """Root of the interview's own errors; never raised itself.

    Its subclasses report a call made out of order (`InterviewNotStartedError`), a
    conversation `resume()` cannot use (`ConversationNotFoundError`,
    `ConversationCorruptedError`) and a reply after the conclusion
    (`InterviewCompletedError`). Errors of the LLM call (`LLMResponseError`,
    `LLMOutputValidationError`) and of the database are not wrapped: they
    propagate unchanged, except a closing write refused because another instance
    concluded first, raised as `InterviewCompletedError`.
    """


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
    """One onboarding interview: a conversation held in memory and stored in SQLite.

    Lifecycle: `start()` opens a new conversation, or `resume()` reloads a stored
    one; then `reply()` sends each user message until a turn concludes
    (`ready_to_generate`). From then on the interview is complete and `reply()`
    raises `InterviewCompletedError`. An instance holds one conversation: `start()`
    is called once, on a new instance.

    Storage: a `Conversation` row lists the message ids in order. The kickoff, the
    first `user` turn, is stored as a user message. A Generator message holds the
    reply text in `content` and the turn's state (`ready_to_generate`,
    `missing_mandatory_info`) in `metadata`; later requests replay it as an
    `InterviewTurn` JSON object rebuilt from both. A completed interview has its
    `business_contexts` row, one per conversation.

    The interview commits the session it is given after each turn and rolls it back
    when a write fails: changes the caller left pending in that session are
    committed or discarded with the turn. A missing or malformed `generator/`
    prompt raises the error of `PromptLoader.get()` at the first call reading it;
    `start()` raises `ValueError` when its `kickoff_message` is missing, blank or not
    text.

    Args:
        client: LLM client of the turns and the extraction.
        prompt_loader: Loader of the `generator/` prompts.
        session: Session of every read and write.
    """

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

    async def start(self) -> InterviewTurn:
        """Open a new conversation and return the Generator's opening turn.

        The prompt's `kickoff_message` is sent as the first `user` turn, so that the
        Generator speaks first. The conversation, the kickoff and the reply are
        committed together once the call has succeeded; the interview is started
        only then.

        Returns:
            The opening turn.

        Raises:
            ValueError: The interview prompt's `kickoff_message` is missing, blank
                or not text; raised before any LLM call.
            LLMResponseError: The response is refused, truncated or otherwise
                unusable.
            LLMOutputValidationError: The reply fails validation twice.
            SQLAlchemyError: The write fails; the session is rolled back.
        """
        prompt = self._loader.get("generator/interview")
        kickoff = prompt.frontmatter.get("kickoff_message")
        if not isinstance(kickoff, str) or not kickoff.strip():
            raise ValueError(
                "Prompt 'generator/interview' needs a non-blank kickoff_message."
            )
        turn = await self._next_turn(
            prompt.content, [{"role": "user", "content": kickoff}]
        )

        # Not set on the instance yet: the interview starts once the commit succeeded.
        conversation = Conversation(
            id=str(uuid.uuid4()),
            participant_agents=[_GENERATOR_ID, "user"],
            message_ids=[],
            started_at=datetime.now(UTC),
        )
        kickoff_msg = self._make_message("user", _GENERATOR_ID, kickoff)
        agent = self._turn_message(turn)
        await self._persist_messages(conversation, [kickoff_msg, agent])
        return turn

    async def reply(self, user_message: str) -> InterviewTurn:
        """Send the user's message and return the Generator's next turn.

        The request replays the whole conversation, then `user_message`. The user
        message and the reply are committed together once the calls have
        succeeded. When the turn concludes (`ready_to_generate`), the business
        context is extracted from the transcript before the commit and written in
        the same transaction; the interview is then complete.

        Args:
            user_message: The user's text, sent and stored as written.

        Returns:
            The Generator's turn; when `ready_to_generate` is true, the business
            context is stored.

        Raises:
            InterviewNotStartedError: Neither `start()` nor `resume()` has
                succeeded.
            InterviewCompletedError: The interview is complete, or another
                instance of this conversation concluded first; nothing is stored.
            LLMResponseError: A response (turn or extraction) is refused,
                truncated or otherwise unusable.
            LLMOutputValidationError: A reply (turn or extraction) fails validation
                twice.
            ValidationError: A stored Generator message no longer forms a valid
                turn.
            SQLAlchemyError: Any other write failure; the session is rolled back.
        """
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
        turn = await self._next_turn(system, history)

        exchange = [user_msg, self._turn_message(turn)]
        # The closing turn includes its product: a failed extraction stores nothing
        # either, and resending the same answer runs turn and extraction again.
        business_context = None
        if turn.ready_to_generate:
            business_context = await self._build_business_context(
                self._conversation.id, [*self._messages, *exchange]
            )
        await self._persist_messages(self._conversation, exchange, business_context)
        if business_context is not None:
            self._completed = True

        return turn

    async def resume(self, conversation_id: str) -> None:
        """Load a stored conversation into this instance, without an LLM call.

        The messages are read in one query and put back in the conversation's
        order. A conversation whose business context exists is complete: `reply()`
        then raises `InterviewCompletedError`.

        Args:
            conversation_id: Id of the interview's `Conversation`.

        Raises:
            ConversationNotFoundError: No conversation has this id.
            ConversationCorruptedError: The conversation lists messages missing
                from the database.
            ValueError: A stored row is malformed (`db/convert`).
        """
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

    async def _next_turn(
        self, system: str, messages: list[dict[str, str]]
    ) -> InterviewTurn:
        """One turn call: `messages` sent with `system`, retried once if invalid."""
        return await complete_structured_with_retry(
            self._client,
            messages,
            output_type=InterviewTurn,
            effort=_TURN_EFFORT,
            correction=self._loader.get("generator/output_correction").content,
            system=system,
        )

    def _build_llm_messages(self) -> list[dict[str, str]]:
        """The stored conversation as LLM turns, in order."""
        result: list[dict[str, str]] = []
        for msg in self._messages:
            if msg.from_agent == "user":
                result.append({"role": "user", "content": msg.content})
            elif msg.from_agent == _GENERATOR_ID:
                # Replayed as the JSON object the model produced, rebuilt from the
                # text and the stored state, so the model sees its own format.
                turn = InterviewTurn.model_validate(
                    {"message": msg.content, **msg.metadata}
                )
                result.append({"role": "assistant", "content": turn.model_dump_json()})
        return result

    def _turn_message(self, turn: InterviewTurn) -> Message:
        """The Generator message of `turn`: its text and, in `metadata`, its state."""
        return self._make_message(
            _GENERATOR_ID,
            "user",
            turn.message,
            metadata=turn.model_dump(mode="json", exclude={"message"}),
        )

    def _make_message(
        self,
        from_agent: str,
        to_agent: str,
        content: str,
        metadata: dict[str, JsonValue] | None = None,
    ) -> Message:
        """A new message with a fresh id, the current time and no parent message."""
        return Message(
            id=str(uuid.uuid4()),
            from_agent=from_agent,
            to_agent=to_agent,
            content=content,
            metadata=metadata or {},
            parent_message_id=None,
            created_at=datetime.now(UTC),
        )

    async def _persist_messages(
        self,
        base: Conversation,
        messages: list[Message],
        business_context: BusinessContext | None = None,
    ) -> None:
        """Commit `messages`, and the business context if any, with the conversation.

        `base` is the conversation before this write; the stored conversation lists
        `messages` after its ids. After the commit the instance holds the new
        state. After a failure the session is rolled back and the memory is
        unchanged, except that an `InterviewCompletedError` marks the interview
        complete.

        Raises:
            InterviewCompletedError: The write carried a business context and one
                now exists for the conversation.
        """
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
        """Whether a business context is stored for the conversation."""
        result = await self._session.exec(
            select(BusinessContextTable.id).where(
                BusinessContextTable.conversation_id == conversation_id
            )
        )
        return result.first() is not None

    async def _build_business_context(
        self, conversation_id: str, messages: list[Message]
    ) -> BusinessContext:
        """Extract the business context from `messages`, the whole conversation.

        The extracted fields come from the LLM; the id, the conversation id and the
        creation time are set here.
        """
        extraction = await complete_structured_with_retry(
            self._client,
            [{"role": "user", "content": self._build_transcript(messages)}],
            output_type=BusinessContextExtraction,
            effort=_EXTRACTION_EFFORT,
            correction=self._loader.get("generator/output_correction").content,
            system=self._loader.get("generator/extract_business_context").content,
        )
        return BusinessContext(
            id=str(uuid.uuid4()),
            conversation_id=conversation_id,
            created_at=datetime.now(UTC),
            **extraction.model_dump(),
        )

    def _build_transcript(self, messages: list[Message]) -> str:
        """The conversation as `User:` and `Agent:` blocks, a blank line apart."""
        parts: list[str] = []
        for msg in messages:
            if msg.from_agent == "user":
                parts.append(f"User: {msg.content}")
            elif msg.from_agent == _GENERATOR_ID:
                parts.append(f"Agent: {msg.content}")
        return "\n\n".join(parts)
