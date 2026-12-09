"""Generator Agent models: the interview turn and the extracted business context.

`InterviewTurn` and `BusinessContextExtraction` are LLM output types (ARCHITECTURE §3,
"LLM output types"), meant as the `output_type` of `complete_structured()`: their
class docstrings and field descriptions are the JSON Schema the model reads, so they
are written for the LLM. Notes for developers live here and in comments.

- `InterviewTurn`: one turn of the onboarding interview. `MandatoryItem` lists the
  keys of the 12 mandatory items; what each item means for the interview is in the
  `generator/interview` prompt, whose table a test compares with these keys.
- `BusinessContextExtraction`: the business context extracted from the transcript.
  `BusinessContext` inherits its 15 fields and adds the 3 the interview sets, so each
  field has one definition, read by the domain and by the LLM.

Output types refuse unknown keys (`extra="forbid"`): the schema sent declares no
other property (`additionalProperties: false`), and the validator enforces the same
contract for a provider that does not enforce the schema. `BusinessContext` inherits
the setting. Validation errors never include the input value, and the model checks
raise constant messages: a validator's own message reaches `str(exc)` as is.

Place in the flow: domain / API layer (ADR 0002). `GeneratorInterview`
(`generator/interview.py`) builds a `BusinessContext` once the interview is complete
and persists it; `GeneratorOrgGeneration` (`generator/org_generation.py`) reads it to
generate the org. Persistence goes through `db/convert/generator.py`. The interview
gets its turns as `InterviewTurn` and the extraction as `BusinessContextExtraction`
from `complete_structured()`, through the retry helper (`llm/retry.py`).

Entry points: `InterviewTurn`, `MandatoryItem`, `BusinessContextExtraction`,
`BusinessContext`.

Related ADRs: 0002 (domain models vs tables), 0012 (LLM call contract, amended for
structured outputs and LLM output types).
"""

from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from adjents.agents.models import WorkHours

MandatoryItem = Annotated[
    Literal[
        "identity",
        "core_activity",
        "delegation",
        "legal_status",
        "target_clients",
        "human_coverage",
        "financial_goals",
        "task_intentions",
        "autonomy",
        "availability",
        "existing_tools",
        "closing",
    ],
    Field(
        description=(
            "Key of a mandatory interview item, as listed in the interview "
            "instructions."
        )
    ),
]


class InterviewTurn(BaseModel):
    """One turn of the onboarding interview: the reply to the user and the state of
    the mandatory items after it."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    message: str = Field(
        description=(
            "Your reply to the user, in plain text: sentences and paragraphs "
            "separated by line breaks, without markdown, because the chat window "
            "displays the text exactly as written, markdown symbols included."
        )
    )
    ready_to_generate: bool = Field(
        description=(
            "True only in the turn where the user answers yes to the last closing "
            "question, ready to build their team; the team is then generated and "
            "the interview ends. False in every other turn."
        )
    )
    missing_mandatory_info: list[MandatoryItem] = Field(
        description=(
            "Keys of the mandatory items still not collected after this turn; empty "
            "once all are collected, and always empty when ready_to_generate is "
            "true."
        )
    )

    # Outside the schema sent: a reply that matches the schema can still fail here.
    @model_validator(mode="after")
    def _check_consistency(self) -> Self:
        if not self.message.strip():
            raise ValueError("message is empty")
        if self.ready_to_generate and self.missing_mandatory_info:
            raise ValueError(
                "ready_to_generate is true while missing_mandatory_info is not empty"
            )
        return self


class BusinessContextExtraction(BaseModel):
    """What the user said about themselves and their business during the onboarding
    interview. Their team of AI agents is designed from it."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    business_name: str | None = Field(
        description=(
            "The name of the user's business or brand; null if the user works "
            "under their own name or has none."
        )
    )
    founder_name: str = Field(
        description=(
            "The name the user chose to be called by: full name, first name or "
            "nickname, as they gave it."
        )
    )
    language: str = Field(
        description=(
            "ISO 639-1 code of the language the interview was held in, the user's "
            'language (for example "fr", "en").'
        )
    )
    core_activity: str = Field(
        description=(
            "The user's main professional activity, with its context and the "
            "user's experience in it."
        )
    )
    legal_status: str | None = Field(
        description=(
            "The legal or tax status the user works under (for example sole "
            "trader, auto-entrepreneur, LLC); null if the user did not state one."
        )
    )
    target_clients: list[str] = Field(
        description=(
            "The kinds of clients the user serves or targets (types, sectors, B2B "
            "or B2C), one per item."
        )
    )
    domains_with_human_coverage: list[str] = Field(
        description=(
            "Business domains already handled by people, which get no agent; empty "
            "if none."
        )
    )
    domains_to_staff: list[str] = Field(
        description=(
            "Business domains where agents are to be created, following what the "
            "user wants to delegate; never a domain already handled by people."
        )
    )
    tasks_to_delegate: list[str] = Field(
        description=(
            "Tasks the user wants to delegate, one per item, stated as what to "
            "achieve rather than how."
        )
    )
    tasks_user_keeps: list[str] = Field(
        description=(
            "Tasks the user wants to keep doing themselves, one per item; empty if "
            "none."
        )
    )
    financial_goals: str | None = Field(
        description=(
            "The user's financial objectives and constraints (revenue target, "
            "fixed costs, expected income), as they stated them; null if they gave "
            "none."
        )
    )
    existing_tools: list[str] = Field(
        description=(
            "Tools, apps and services the user already uses, one per item; empty "
            "if none."
        )
    )
    autonomy_preference: str = Field(
        description=(
            "What the agents may do on their own and what needs the user's "
            "approval first, as the user described it."
        )
    )
    # `WorkHours`, the type of `AgentSpec.work_hours`: org generation still copies
    # this value into every agent.
    user_availability: WorkHours | None = Field(
        description=(
            "The user's main regular daily window for answering questions and "
            'reviewing work, as "HH:MM-HH:MM" in 24-hour time (an end before the '
            "start crosses midnight): the window that covers most days. Working "
            "days and any other windows go to additional_context. Null if the user "
            "has no regular window (always available or irregular hours)."
        )
    )
    additional_context: str | None = Field(
        description=(
            "Anything else relevant the user said that fits no other field, "
            "including working days and other availability windows; null if "
            "nothing remains."
        )
    )


class BusinessContext(BusinessContextExtraction):
    """What the Generator Agent learned about the user's business, as stored.

    The 15 extracted fields, and their meanings, come from
    `BusinessContextExtraction`; this model adds the fields the interview sets.
    Every field is required, including the nullable ones: a missing key fails
    validation instead of defaulting to None. Unknown keys are refused (inherited).
    `created_at` must carry a timezone.

    Attributes:
        id: UUID.
        conversation_id: Id of the interview `Conversation`; one context per
            conversation (`business_contexts.conversation_id` is unique).
        created_at: Creation time.
    """

    id: str
    conversation_id: str
    created_at: AwareDatetime
