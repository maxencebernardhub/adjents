"""Tests for generator.interview_errors: the messages and attributes of the
interview errors.

What is tested: each error's exact message, which holds ids at most, never
content; its attributes; its place under `InterviewError`. When each error is
raised is tested with the interview (`test_generator_interview.py`).

Idioms: the errors are built directly, with ids that stand out in a message.
"""

import pytest

from adjents.generator.interview_errors import (
    ConversationCorruptedError,
    ConversationNotFoundError,
    InterviewAlreadyStartedError,
    InterviewCompletedError,
    InterviewError,
    InterviewNotStartedError,
)


@pytest.mark.parametrize(
    ("error", "message", "attributes"),
    [
        (
            InterviewNotStartedError(),
            "Interview not started: call start() or resume() first.",
            {},
        ),
        (
            ConversationNotFoundError(conversation_id="conv-1"),
            "Conversation 'conv-1' not found.",
            {"conversation_id": "conv-1"},
        ),
        (
            ConversationCorruptedError(
                conversation_id="conv-1", missing_message_ids=["msg-2", "msg-4"]
            ),
            "Conversation 'conv-1' lists 2 message(s) missing from the database: "
            "['msg-2', 'msg-4'].",
            {"conversation_id": "conv-1", "missing_message_ids": ["msg-2", "msg-4"]},
        ),
        (
            InterviewCompletedError(conversation_id="conv-1"),
            "Interview 'conv-1' is complete.",
            {"conversation_id": "conv-1"},
        ),
        (
            InterviewAlreadyStartedError(conversation_id="conv-1"),
            "Interview 'conv-1' already started: use a new instance.",
            {"conversation_id": "conv-1"},
        ),
    ],
    ids=["not-started", "not-found", "corrupted", "completed", "already-started"],
)
def test_an_interview_error_holds_its_ids_in_a_fixed_message(
    error: InterviewError, message: str, attributes: dict[str, object]
) -> None:
    assert isinstance(error, InterviewError)
    assert str(error) == message
    assert {name: getattr(error, name) for name in attributes} == attributes
