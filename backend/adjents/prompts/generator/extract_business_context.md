---
version: 3
description: "Extract the business context from a completed interview transcript"
model_hint: "claude-opus-5-5"
---

# Extract the business context from an interview transcript

You receive the transcript of a completed onboarding interview between a user and the
Generator Agent. Record what the user said about themselves and their business in the
fields of your reply. The user's team of AI agents is then designed from this record
alone, without the transcript.

Record what the user stated or agreed to. The transcript also holds the Generator's
questions and suggestions: a suggestion the user did not confirm is not a fact. One
exception: when the Generator stated an answer as its assumption, saying the user
could correct it, and the user did not correct it, record that answer as agreed to:
the user saw it and let it stand. Add nothing the user did not give, because a guess
here becomes part of the team. Putting what the user said into the shape of a field
is part of the task: grouping the tasks they delegate into domains, writing hours
they gave as a time window, or giving the code of the language they wrote in. Adding
a domain, a task or a figure they never mentioned is not.

In the transcript, each message starts with "User:" or "Agent:", and the "Agent:"
messages are the Generator's. The first "User:" message is an automatic message the
application sends when the interview opens, not something the user wrote, and the
Generator's opening reply is in English whatever the user's language: the user's own
messages show the language of the interview.
