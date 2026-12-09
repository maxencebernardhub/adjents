"""Errors of the Generator Agent's onboarding interview.

`GeneratorInterview` (`generator/interview.py`) raises these errors for its own
failures only: a call made out of order, a conversation `resume()` cannot use, a
reply after the conclusion. Their messages hold ids at most, never content. Errors of
the LLM call and of the database propagate unwrapped; `InterviewError` states the one
exception.

Place in the flow: raised by `GeneratorInterview`; caught by its caller, today
`scripts/smoke_generator_interview.py`, later the onboarding API route.

Entry points: `InterviewError`, the root to catch every interview error, and its
subclasses `InterviewNotStartedError`, `InterviewAlreadyStartedError`,
`ConversationNotFoundError`, `ConversationCorruptedError`, `InterviewCompletedError`.

Related ADRs: 0012 (LLM call contract, amended for the retry of invalid output:
callers do not wrap the final `LLMOutputValidationError`).
"""


class InterviewError(Exception):
    """Root of the interview's own errors; never raised itself.

    Its subclasses report a call made out of order (`InterviewNotStartedError`,
    `InterviewAlreadyStartedError`), a conversation `resume()` cannot use
    (`ConversationNotFoundError`, `ConversationCorruptedError`) and a reply after
    the conclusion
    (`InterviewCompletedError`). Errors of the LLM call (`LLMResponseError`,
    `LLMOutputValidationError`) and of the database are not wrapped: they
    propagate unchanged, except a closing write refused because another instance
    concluded first, raised as `InterviewCompletedError`.
    """


class InterviewNotStartedError(InterviewError):
    """`reply()` was called before `start()` or `resume()`."""

    def __init__(self) -> None:
        super().__init__("Interview not started: call start() or resume() first.")


class InterviewAlreadyStartedError(InterviewError):
    """`start()` or `resume()` was called on an instance that already holds a
    conversation.

    An instance holds one conversation: another conversation needs a new instance.

    Attributes:
        conversation_id: The conversation the instance holds.
    """

    def __init__(self, *, conversation_id: str) -> None:
        super().__init__(
            f"Interview {conversation_id!r} already started: use a new instance."
        )
        self.conversation_id = conversation_id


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
