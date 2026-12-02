"""Tests for agents domain models: AgentSpec, AgentState, AgentStatus, Skill,
BlockingQuestion."""

from collections.abc import Callable
from datetime import UTC, datetime

import anthropic
import pytest
from pydantic import BaseModel, TypeAdapter, ValidationError

from adjents.agents.models import (
    VISUAL_CHARACTERS,
    AgentSpec,
    AgentState,
    AgentStatus,
    BlockingQuestion,
    ReasoningTier,
    Skill,
    VisualCharacter,
    WorkHours,
)
from adjents.generator.org_generation import VALID_VISUAL_CHARACTERS


def make_skill() -> Skill:
    return Skill(
        id="skill-001",
        name="Draft invoice",
        description="Generates a PDF invoice for a client.",
        inputs=["Client name", "Amount", "Due date"],
        outputs=["Invoice PDF path"],
        requires_human_review=True,
    )


def make_agent_spec() -> AgentSpec:
    return AgentSpec(
        id="agent-001",
        name="Finance Lead",
        level=1,
        parent_id="agent-000",
        domain="Finance",
        role_description="Manages all financial operations.",
        responsibilities=["Invoicing", "Cash flow monitoring"],
        skill_ids=["skill-001"],
        escalation_rules=["Escalate if invoice overdue > 30 days"],
        reasoning_tier="high",
        scheduler_interval_seconds=900,
        work_hours="09:00-18:00",
        is_paused=False,
        visual_character="character_analyst",
        created_at=datetime(2026, 5, 20, tzinfo=UTC),
    )


def make_agent_state() -> AgentState:
    return AgentState(
        agent_id="agent-001",
        status=AgentStatus.WORKING,
        meeting_with=["agent-002"],
        updated_at=datetime(2026, 5, 20, tzinfo=UTC),
    )


def make_blocking_question() -> BlockingQuestion:
    """An answered question, so that every field holds a value."""
    return BlockingQuestion(
        id="bq-001",
        agent_id="agent-001",
        task_id="task-001",
        question="Confirm budget increase for Q3 campaign?",
        context="Current budget is $300.",
        answered=True,
        answer="Yes, approved up to $500.",
        created_at=datetime(2026, 5, 20, 9, 0, tzinfo=UTC),
        answered_at=datetime(2026, 5, 20, 9, 30, tzinfo=UTC),
    )


# --- AgentStatus ---


def test_agent_status_all_values() -> None:
    assert AgentStatus.IDLE.value == "idle"
    assert AgentStatus.WORKING.value == "working"
    assert AgentStatus.IN_MEETING_1ON1.value == "meeting_1on1"
    assert AgentStatus.IN_MEETING_GROUP.value == "meeting_group"
    assert AgentStatus.PAUSED.value == "paused"
    assert AgentStatus.WAITING_FOR_HUMAN.value == "waiting_for_human"


def test_agent_status_is_str_enum() -> None:
    assert isinstance(AgentStatus.IDLE, str)


# --- Skill ---


def test_skill_valid() -> None:
    skill = make_skill()
    assert skill.id == "skill-001"
    assert skill.requires_human_review is True


def test_skill_inputs_outputs_are_lists() -> None:
    skill = make_skill()
    assert isinstance(skill.inputs, list)
    assert isinstance(skill.outputs, list)


# --- AgentSpec ---


def test_agent_spec_valid() -> None:
    spec = make_agent_spec()
    assert spec.id == "agent-001"
    assert spec.level == 1
    assert spec.domain == "Finance"


def test_agent_spec_coo_no_parent_no_domain() -> None:
    spec = AgentSpec(
        id="agent-000",
        name="COO",
        level=0,
        parent_id=None,
        domain=None,
        role_description="Chief of Staff.",
        responsibilities=["Coordinate all N-1 leads"],
        skill_ids=[],
        escalation_rules=[],
        reasoning_tier="medium",
        scheduler_interval_seconds=300,
        work_hours=None,
        is_paused=False,
        visual_character="character_suit",
        created_at=datetime(2026, 5, 20, tzinfo=UTC),
    )
    assert spec.parent_id is None
    assert spec.domain is None
    assert spec.level == 0


def test_agent_spec_serialisation_roundtrip() -> None:
    spec = make_agent_spec()
    data = spec.model_dump()
    restored = AgentSpec.model_validate(data)
    assert restored == spec


def test_agent_spec_invalid_level_type() -> None:
    """The string "N-1" is not an int (lax mode would accept "5")."""
    with pytest.raises(ValidationError) as exc_info:
        _validate_spec(level="N-1")
    assert _error_fields(exc_info) == {"level"}


# --- AgentSpec constraints ---


def _validate_spec(**overrides: object) -> AgentSpec:
    """Build an AgentSpec through validation (`model_copy(update=...)` skips it)."""
    return AgentSpec.model_validate({**make_agent_spec().model_dump(), **overrides})


def _error_fields(exc_info: pytest.ExceptionInfo[ValidationError]) -> set[object]:
    return {error["loc"][0] for error in exc_info.value.errors()}


@pytest.mark.parametrize("level", [0, 1, 7])
def test_agent_spec_accepts_any_non_negative_level(level: int) -> None:
    """Depth has no upper bound (VISION.md §3.1)."""
    assert _validate_spec(level=level).level == level


def test_agent_spec_rejects_negative_level() -> None:
    with pytest.raises(ValidationError) as exc_info:
        _validate_spec(level=-1)
    assert _error_fields(exc_info) == {"level"}


@pytest.mark.parametrize("interval", [300, 3600])
def test_agent_spec_accepts_interval_bounds(interval: int) -> None:
    spec = _validate_spec(scheduler_interval_seconds=interval)
    assert spec.scheduler_interval_seconds == interval


@pytest.mark.parametrize("interval", [0, 299, 3601])
def test_agent_spec_rejects_interval_out_of_bounds(interval: int) -> None:
    with pytest.raises(ValidationError) as exc_info:
        _validate_spec(scheduler_interval_seconds=interval)
    assert _error_fields(exc_info) == {"scheduler_interval_seconds"}


def test_visual_characters_reference_set() -> None:
    """The sprite identifiers the workspace can render."""
    assert VISUAL_CHARACTERS == {
        "character_suit",
        "character_creative",
        "character_tech",
        "character_support",
        "character_analyst",
        "character_sales",
    }


def test_visual_characters_match_org_generation_copy() -> None:
    """Org generation keeps its own copy until it is rewired to the reference set;
    remove this test then."""
    assert VISUAL_CHARACTERS == VALID_VISUAL_CHARACTERS


@pytest.mark.parametrize("character", sorted(VISUAL_CHARACTERS))
def test_agent_spec_accepts_every_reference_visual_character(character: str) -> None:
    assert _validate_spec(visual_character=character).visual_character == character


@pytest.mark.parametrize(
    "character", ["accountant_f", "", "Character_suit", " character_suit"]
)
def test_agent_spec_rejects_unknown_visual_character(character: str) -> None:
    with pytest.raises(ValidationError) as exc_info:
        _validate_spec(visual_character=character)
    assert _error_fields(exc_info) == {"visual_character"}


# --- VisualCharacter ---

_visual_character: TypeAdapter[str] = TypeAdapter(VisualCharacter)


def test_visual_character_validates_on_its_own() -> None:
    """The alias carries the rule, for output models that reuse it (step 7)."""
    assert _visual_character.validate_python("character_tech") == "character_tech"
    with pytest.raises(ValidationError):
        _visual_character.validate_python("accountant_f")


def test_agent_spec_schema_lists_the_visual_characters() -> None:
    """The type stays `str`; the reference set appears as an `enum`."""
    schema = AgentSpec.model_json_schema()["properties"]["visual_character"]
    assert schema == {
        "type": "string",
        "enum": sorted(VISUAL_CHARACTERS),
        "title": "Visual Character",
    }


def test_visual_character_enum_survives_the_structured_output_transform() -> None:
    """Why the enum is exposed: the Anthropic SDK keeps `enum` in the schema it sends
    for structured outputs (while it moves `pattern` or `minimum` into the
    description), so generation itself is constrained to the reference set."""
    schema = anthropic.transform_schema(AgentSpec)
    assert schema["properties"]["visual_character"]["enum"] == sorted(VISUAL_CHARACTERS)


@pytest.mark.parametrize("tier", ["low", "medium", "high"])
def test_agent_spec_accepts_every_reasoning_tier(tier: str) -> None:
    assert _validate_spec(reasoning_tier=tier).reasoning_tier == tier


@pytest.mark.parametrize("tier", ["extreme", "Medium", "normal", "", None])
def test_agent_spec_rejects_unknown_reasoning_tier(tier: str | None) -> None:
    """A floor on the abstract scale (ADR 0015), never a model name; required, not
    nullable."""
    with pytest.raises(ValidationError) as exc_info:
        _validate_spec(reasoning_tier=tier)
    assert _error_fields(exc_info) == {"reasoning_tier"}


def _expected_reasoning_tier_schema() -> dict[str, object]:
    description = TypeAdapter(ReasoningTier).json_schema()["description"]
    assert isinstance(description, str) and description
    return {
        "type": "string",
        "enum": ["low", "medium", "high"],
        "description": description,
        "title": "Reasoning Tier",
    }


def test_agent_spec_schema_inlines_the_tier_enum_with_the_alias_description() -> None:
    """An inline `enum`, not a `$ref`; the alias description reaches the field (a
    description on the field itself would replace it)."""
    schema = AgentSpec.model_json_schema()["properties"]["reasoning_tier"]
    assert schema == _expected_reasoning_tier_schema()


def test_reasoning_tier_schema_survives_the_structured_output_transform() -> None:
    """The Generator produces the tier (step 7.3): generation is constrained to the
    three values and the model reads what they mean."""
    schema = anthropic.transform_schema(AgentSpec)["properties"]["reasoning_tier"]
    assert schema == _expected_reasoning_tier_schema()


def test_agent_spec_accepts_overnight_work_hours() -> None:
    assert _validate_spec(work_hours="22:00-02:00").work_hours == "22:00-02:00"


def test_agent_spec_rejects_invalid_work_hours() -> None:
    with pytest.raises(ValidationError) as exc_info:
        _validate_spec(work_hours="99:99-25:00")
    assert _error_fields(exc_info) == {"work_hours"}


# --- WorkHours ---

_work_hours: TypeAdapter[str] = TypeAdapter(WorkHours)


@pytest.mark.parametrize(
    "value", ["09:00-18:00", "00:00-23:59", "18:00-23:00", "08:30-12:45"]
)
def test_work_hours_accepts_a_same_day_window(value: str) -> None:
    assert _work_hours.validate_python(value) == value


@pytest.mark.parametrize("value", ["22:00-02:00", "23:59-00:00", "18:00-09:00"])
def test_work_hours_accepts_an_end_before_the_start(value: str) -> None:
    """An end before the start is a window crossing midnight."""
    assert _work_hours.validate_python(value) == value


@pytest.mark.parametrize(
    "value",
    [
        "09:00-09:00",  # start == end: empty or full day, ambiguous
        "24:00-02:00",
        "09:00-24:00",
        "99:99-25:00",
        "09:60-18:00",
        "9:00-18:00",
        "09:00 - 18:00",
        "09:00-18:00\n",
        "09h00-18h00",
        "٠٩:٠٠-١٨:٠٠",  # Arabic-Indic digits
        "evenings",
        "",
    ],
)
def test_work_hours_rejects(value: str) -> None:
    with pytest.raises(ValidationError):
        _work_hours.validate_python(value)


# --- AgentState ---


def test_agent_state_valid() -> None:
    state = AgentState(
        agent_id="agent-001",
        status=AgentStatus.WORKING,
        meeting_with=[],
        updated_at=datetime(2026, 5, 20, tzinfo=UTC),
    )
    assert state.status == AgentStatus.WORKING


def test_agent_state_has_no_task_field() -> None:
    """The current task is the agent's `IN_PROGRESS` task (ADR 0011 §5): no second
    source in the state."""
    assert set(AgentState.model_fields) == {
        "agent_id",
        "status",
        "meeting_with",
        "updated_at",
    }


def test_agent_state_in_meeting() -> None:
    state = AgentState(
        agent_id="agent-001",
        status=AgentStatus.IN_MEETING_1ON1,
        meeting_with=["agent-002"],
        updated_at=datetime(2026, 5, 20, tzinfo=UTC),
    )
    assert "agent-002" in state.meeting_with


def test_agent_state_invalid_status() -> None:
    with pytest.raises(ValidationError) as exc_info:
        AgentState(
            agent_id="agent-001",
            status="flying",  # type: ignore[arg-type]
            meeting_with=[],
            updated_at=datetime(2026, 5, 20, tzinfo=UTC),
        )
    assert _error_fields(exc_info) == {"status"}


def test_agent_state_serialisation_roundtrip() -> None:
    state = AgentState(
        agent_id="agent-001",
        status=AgentStatus.PAUSED,
        meeting_with=[],
        updated_at=datetime(2026, 5, 20, tzinfo=UTC),
    )
    data = state.model_dump()
    restored = AgentState.model_validate(data)
    assert restored == state


# --- BlockingQuestion ---


def test_blocking_question_valid() -> None:
    bq = BlockingQuestion(
        id="bq-001",
        agent_id="agent-001",
        task_id="task-001",
        question="Should I send the overdue invoice reminder to Acme Corp?",
        context="Invoice #42 is 15 days overdue. Escalation threshold is 14 days.",
        answered=False,
        answer=None,
        created_at=datetime(2026, 5, 20, 10, 0, tzinfo=UTC),
        answered_at=None,
    )
    assert bq.id == "bq-001"
    assert bq.task_id == "task-001"
    assert bq.answered is False
    assert bq.answer is None
    assert bq.answered_at is None


def test_blocking_question_answered_state() -> None:
    bq = BlockingQuestion(
        id="bq-002",
        agent_id="agent-001",
        task_id=None,
        question="Confirm budget increase for Q3 campaign?",
        context=None,
        answered=True,
        answer="Yes, approved up to $500.",
        created_at=datetime(2026, 5, 20, 9, 0, tzinfo=UTC),
        answered_at=datetime(2026, 5, 20, 9, 30, tzinfo=UTC),
    )
    assert bq.answered is True
    assert bq.answer == "Yes, approved up to $500."
    assert bq.answered_at is not None


def test_blocking_question_no_context() -> None:
    bq = BlockingQuestion(
        id="bq-003",
        agent_id="agent-002",
        task_id=None,
        question="Proceed with vendor switch?",
        context=None,
        answered=False,
        answer=None,
        created_at=datetime(2026, 5, 20, tzinfo=UTC),
        answered_at=None,
    )
    assert bq.context is None


def test_blocking_question_outside_a_task() -> None:
    """None when the question arises outside a task, e.g. while the agent reviews its
    objectives at a scheduled wake-up (ADR 0004 amendment)."""
    data = {**make_blocking_question().model_dump(), "task_id": None}
    assert BlockingQuestion.model_validate(data).task_id is None


def test_blocking_question_serialisation_roundtrip() -> None:
    bq = BlockingQuestion(
        id="bq-001",
        agent_id="agent-001",
        task_id="task-002",
        question="Approve the new pricing tier?",
        context="Current tier expires end of month.",
        answered=False,
        answer=None,
        created_at=datetime(2026, 5, 20, tzinfo=UTC),
        answered_at=None,
    )
    restored = BlockingQuestion.model_validate(bq.model_dump())
    assert restored == bq


_ANSWERED_AT = datetime(2026, 5, 20, 9, 30, tzinfo=UTC)


def _validate_answer_state(
    answered: bool, answer: str | None, answered_at: datetime | None
) -> BlockingQuestion:
    return BlockingQuestion.model_validate(
        {
            **make_blocking_question().model_dump(),
            "answered": answered,
            "answer": answer,
            "answered_at": answered_at,
        }
    )


@pytest.mark.parametrize(
    ("answered", "answer", "answered_at"),
    [(True, "Yes.", _ANSWERED_AT), (False, None, None)],
)
def test_blocking_question_accepts_consistent_answer_state(
    answered: bool, answer: str | None, answered_at: datetime | None
) -> None:
    question = _validate_answer_state(answered, answer, answered_at)
    assert (question.answered, question.answer) == (answered, answer)


@pytest.mark.parametrize(
    ("answered", "answer", "answered_at"),
    [
        (True, None, None),
        (True, "Yes.", None),
        (True, None, _ANSWERED_AT),
        (False, "Yes.", None),
        (False, None, _ANSWERED_AT),
        (False, "Yes.", _ANSWERED_AT),
    ],
)
def test_blocking_question_rejects_inconsistent_answer_state(
    answered: bool, answer: str | None, answered_at: datetime | None
) -> None:
    """Answered ⇔ `answer` and `answered_at` both set; unanswered ⇔ both None."""
    with pytest.raises(ValidationError) as exc_info:
        _validate_answer_state(answered, answer, answered_at)
    assert [error["loc"] for error in exc_info.value.errors()] == [()]


# --- Contracts shared by every model of the module ---

_FACTORIES: list[Callable[[], BaseModel]] = [
    make_skill,
    make_agent_spec,
    make_agent_state,
    make_blocking_question,
]
_FIELDS = [
    (factory, field) for factory in _FACTORIES for field in type(factory()).model_fields
]
_DATETIME_FIELDS = [
    (make_agent_spec, "created_at"),
    (make_agent_state, "updated_at"),
    (make_blocking_question, "created_at"),
    (make_blocking_question, "answered_at"),
]
# A free-text field per model, where user or LLM content lands. `AgentState` has
# none.
_CONTENT_FIELDS = [
    (make_skill, "description"),
    (make_agent_spec, "role_description"),
    (make_blocking_question, "question"),
]


def _id(value: object) -> str:
    return getattr(value, "__name__", str(value)).removeprefix("make_")


@pytest.mark.parametrize(("factory", "field"), _FIELDS, ids=_id)
def test_every_field_is_required(factory: Callable[[], BaseModel], field: str) -> None:
    """Nullable fields included: a JSON that omits a key fails instead of
    defaulting to None."""
    data = factory().model_dump()
    del data[field]
    with pytest.raises(ValidationError) as exc_info:
        type(factory()).model_validate(data)
    errors = exc_info.value.errors()
    assert [(error["loc"], error["type"]) for error in errors] == [
        ((field,), "missing")
    ]


@pytest.mark.parametrize("factory", _FACTORIES, ids=_id)
def test_json_mode_roundtrip(factory: Callable[[], BaseModel]) -> None:
    """The path of the API and the WebSocket: through JSON text, not Python
    objects."""
    model = factory()
    assert type(model).model_validate_json(model.model_dump_json()) == model


@pytest.mark.parametrize(("factory", "field"), _DATETIME_FIELDS, ids=_id)
def test_naive_datetime_is_rejected(
    factory: Callable[[], BaseModel], field: str
) -> None:
    data = {**factory().model_dump(), field: datetime(2026, 5, 20, 10, 0)}
    with pytest.raises(ValidationError) as exc_info:
        type(factory()).model_validate(data)
    errors = exc_info.value.errors()
    assert [(error["loc"], error["type"]) for error in errors] == [
        ((field,), "timezone_aware")
    ]


@pytest.mark.parametrize(("factory", "field"), _CONTENT_FIELDS, ids=_id)
def test_validation_error_hides_the_input(
    factory: Callable[[], BaseModel], field: str
) -> None:
    """Error messages reach exceptions and logs: they name the field, never the
    value."""
    data = {**factory().model_dump(), field: ["SECRET-INPUT"]}
    with pytest.raises(ValidationError) as exc_info:
        type(factory()).model_validate(data)
    assert field in str(exc_info.value)
    assert "SECRET-INPUT" not in str(exc_info.value)
