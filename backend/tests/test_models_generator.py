"""Tests for generator.models: the interview turn and the business context.

`BusinessContext` is tested as a domain model (required and nullable fields, the
`WorkHours` check of `user_availability`, a timezone-aware `created_at`, errors
that hide the input) and as the extension of `BusinessContextExtraction`.
`InterviewTurn` is tested with its model checks and its item keys, which must match
the item table of the real `generator/interview` prompt. Both output types
(`InterviewTurn`, `BusinessContextExtraction`) also get the tests of ARCHITECTURE
§12, on the schema built by `anthropic.transform_schema()` as the client builds it:
a description for the object and for every field, no developer note at any depth;
and an unknown key refused by the validator.
"""

import re
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, get_args

import anthropic
import pytest
from pydantic import BaseModel, ValidationError

from adjents.generator.models import (
    BusinessContext,
    BusinessContextExtraction,
    InterviewTurn,
    MandatoryItem,
)

# --- BusinessContext ---


def make_bc(**overrides: object) -> BusinessContext:
    """A valid `BusinessContext`; keyword arguments replace its fields."""
    defaults: dict[str, object] = {
        "id": "bc-001",
        "conversation_id": "conv-001",
        "business_name": "Luminescence",
        "founder_name": "Alex Chen",
        "language": "fr",
        "core_activity": "Freelance UX designer — mobile apps",
        "legal_status": "Auto-entrepreneur",
        "target_clients": ["Startups", "PMEs"],
        "domains_with_human_coverage": [],
        "domains_to_staff": ["Finance", "Sales", "Marketing"],
        "tasks_to_delegate": ["Invoicing", "Prospecting"],
        "tasks_user_keeps": ["UX design work"],
        "financial_goals": "2000€ net/month",
        "existing_tools": ["Gmail", "LinkedIn"],
        "autonomy_preference": "Validation required for external communications",
        "user_availability": "18:00-23:00",
        "additional_context": None,
        "created_at": datetime(2026, 5, 20, tzinfo=UTC),
    }
    defaults.update(overrides)
    return BusinessContext(**defaults)  # type: ignore[arg-type]


def test_business_context_valid() -> None:
    bc = make_bc()
    assert bc.founder_name == "Alex Chen"
    assert bc.language == "fr"
    assert bc.conversation_id == "conv-001"


def test_business_context_no_company_name() -> None:
    bc = make_bc(business_name=None)
    assert bc.business_name is None


def test_business_context_no_legal_status() -> None:
    bc = make_bc(legal_status=None)
    assert bc.legal_status is None


def test_business_context_no_user_availability() -> None:
    bc = make_bc(user_availability=None)
    assert bc.user_availability is None


def test_business_context_accepts_overnight_user_availability() -> None:
    """Same `WorkHours` type as `AgentSpec`: an end before the start crosses
    midnight."""
    assert make_bc(user_availability="22:00-02:00").user_availability == "22:00-02:00"


@pytest.mark.parametrize("value", ["evenings", "99:99-25:00", "18:00-18:00"])
def test_business_context_rejects_invalid_user_availability(value: str) -> None:
    """Rejected at the interview, not only later when org generation copies the
    value into every agent."""
    with pytest.raises(ValidationError) as exc_info:
        make_bc(user_availability=value)
    assert {error["loc"][0] for error in exc_info.value.errors()} == {
        "user_availability"
    }


def test_business_context_no_financial_goals() -> None:
    bc = make_bc(financial_goals=None)
    assert bc.financial_goals is None


def test_business_context_no_additional_context() -> None:
    bc = make_bc(additional_context=None)
    assert bc.additional_context is None


def test_business_context_empty_lists() -> None:
    bc = make_bc(
        domains_with_human_coverage=[],
        tasks_user_keeps=[],
        existing_tools=[],
    )
    assert bc.domains_with_human_coverage == []
    assert bc.tasks_user_keeps == []
    assert bc.existing_tools == []


@pytest.mark.parametrize("field", list(BusinessContext.model_fields))
def test_business_context_every_field_is_required(field: str) -> None:
    """Nullable fields included: an extraction JSON that omits a key fails instead
    of defaulting to None."""
    data = make_bc().model_dump()
    del data[field]
    with pytest.raises(ValidationError) as exc_info:
        BusinessContext.model_validate(data)
    errors = exc_info.value.errors()
    assert [(error["loc"], error["type"]) for error in errors] == [
        ((field,), "missing")
    ]


def test_business_context_json_mode_roundtrip() -> None:
    bc = make_bc()
    assert BusinessContext.model_validate_json(bc.model_dump_json()) == bc


def test_business_context_rejects_naive_datetime() -> None:
    with pytest.raises(ValidationError) as exc_info:
        make_bc(created_at=datetime(2026, 5, 20, 10, 0))
    errors = exc_info.value.errors()
    assert [(error["loc"], error["type"]) for error in errors] == [
        (("created_at",), "timezone_aware")
    ]


def test_business_context_validation_error_hides_the_input() -> None:
    """A validation error can reach logs and error reports: it names the field,
    never the business data it holds."""
    with pytest.raises(ValidationError) as exc_info:
        make_bc(target_clients="Patients of Dr X")
    assert "target_clients" in str(exc_info.value)
    assert "Patients of Dr X" not in str(exc_info.value)


def test_business_context_serialisation_roundtrip() -> None:
    bc = make_bc()
    restored = BusinessContext.model_validate(bc.model_dump())
    assert restored == bc


def test_business_context_full_example() -> None:
    bc = make_bc(
        domains_to_staff=["Finance", "Sales", "Marketing", "Operations"],
        tasks_to_delegate=[
            "Invoicing and payment tracking",
            "URSSAF declarations",
            "LinkedIn prospecting (draft for validation)",
        ],
        additional_context="Currently employed full-time. Freelance evenings.",
    )
    assert len(bc.domains_to_staff) == 4
    assert bc.additional_context is not None


def test_business_context_adds_only_its_own_fields() -> None:
    """One definition per extracted field: the domain model inherits them and
    adds only the fields the interview sets."""
    assert issubclass(BusinessContext, BusinessContextExtraction)
    own = set(BusinessContext.model_fields) - set(
        BusinessContextExtraction.model_fields
    )
    assert own == {"id", "conversation_id", "created_at"}


# --- InterviewTurn and MandatoryItem ---

_INTERVIEW_PROMPT = (
    Path(__file__).resolve().parents[1]
    / "adjents"
    / "prompts"
    / "generator"
    / "interview.md"
)


def make_turn(**overrides: object) -> InterviewTurn:
    """A valid turn that does not conclude; keyword arguments replace its fields."""
    data: dict[str, object] = {
        "message": "What is your business called?",
        "ready_to_generate": False,
        "missing_mandatory_info": ["identity", "closing"],
    }
    data.update(overrides)
    return InterviewTurn.model_validate(data)


def _errors(exc_info: pytest.ExceptionInfo[ValidationError]) -> list[tuple[Any, str]]:
    """The `(loc, type)` pair of each error."""
    return [(error["loc"], error["type"]) for error in exc_info.value.errors()]


def test_mandatory_item_keys_match_the_interview_prompt_table() -> None:
    """The keys a turn may report are the items the interview prompt describes."""
    text = _INTERVIEW_PROMPT.read_text(encoding="utf-8")
    table_keys = re.findall(r"^\| `(\w+)` \|", text, flags=re.MULTILINE)
    assert len(table_keys) == 12
    (keys, _description) = get_args(MandatoryItem)
    assert set(get_args(keys)) == set(table_keys)


def test_interview_turn_accepts_a_turn() -> None:
    assert make_turn().missing_mandatory_info == ["identity", "closing"]


def test_interview_turn_accepts_the_concluding_turn() -> None:
    assert make_turn(
        ready_to_generate=True, missing_mandatory_info=[]
    ).ready_to_generate


def test_interview_turn_refuses_ready_with_missing_items() -> None:
    """A concluding turn starts the extraction: it must not leave an item behind."""
    with pytest.raises(ValidationError) as exc_info:
        make_turn(ready_to_generate=True, missing_mandatory_info=["closing"])
    assert _errors(exc_info) == [((), "value_error")]
    assert exc_info.value.errors()[0]["msg"] == (
        "Value error, ready_to_generate is true while missing_mandatory_info is "
        "not empty"
    )


@pytest.mark.parametrize("message", ["", "  \n"])
def test_interview_turn_refuses_an_empty_message(message: str) -> None:
    with pytest.raises(ValidationError) as exc_info:
        make_turn(message=message)
    assert _errors(exc_info) == [((), "value_error")]
    assert exc_info.value.errors()[0]["msg"] == "Value error, message is empty"


def test_interview_turn_refuses_an_unknown_item_key() -> None:
    with pytest.raises(ValidationError) as exc_info:
        make_turn(missing_mandatory_info=["work_hours"])
    assert _errors(exc_info) == [(("missing_mandatory_info", 0), "literal_error")]


def test_interview_turn_refuses_a_string_for_the_item_list() -> None:
    """A string is refused, never read as a list of its characters."""
    with pytest.raises(ValidationError) as exc_info:
        make_turn(missing_mandatory_info="identity")
    assert _errors(exc_info) == [(("missing_mandatory_info",), "list_type")]


def test_interview_turn_validation_error_hides_the_input() -> None:
    """The message holds what the user told the interview."""
    with pytest.raises(ValidationError) as exc_info:
        make_turn(message=["Patients of Dr X"])
    assert "message" in str(exc_info.value)
    assert "Patients of Dr X" not in str(exc_info.value)


# --- Output types (ARCHITECTURE §3 "LLM output types") ---

_OUTPUT_TYPES: list[type[BaseModel]] = [InterviewTurn, BusinessContextExtraction]
_DEVELOPER_NOTE_MARKERS = (
    "Attributes:",
    "Args:",
    "Returns:",
    "Raises:",
    "ADR",
    ".py",
    "`",
)


def _descriptions(schema: object) -> Iterator[str]:
    """Every description at any depth of a JSON Schema."""
    if isinstance(schema, dict):
        for key, value in schema.items():
            if key == "description" and isinstance(value, str):
                yield value
            else:
                yield from _descriptions(value)
    elif isinstance(schema, list):
        for item in schema:
            yield from _descriptions(item)


def _valid_output(output_type: type[BaseModel]) -> dict[str, object]:
    """A valid output of `output_type`, as the dict the model would send."""
    if output_type is InterviewTurn:
        return make_turn().model_dump()
    return make_bc().model_dump(exclude={"id", "conversation_id", "created_at"})


@pytest.mark.parametrize("output_type", _OUTPUT_TYPES, ids=lambda t: t.__name__)
def test_output_type_describes_itself_and_every_field(
    output_type: type[BaseModel],
) -> None:
    """The LLM reads the schema sent: what the object is and what each field means."""
    schema = anthropic.transform_schema(output_type)
    assert schema.get("description")
    assert schema["properties"]
    assert all(prop.get("description") for prop in schema["properties"].values())


@pytest.mark.parametrize("output_type", _OUTPUT_TYPES, ids=lambda t: t.__name__)
def test_output_type_schema_holds_no_developer_note(
    output_type: type[BaseModel],
) -> None:
    """Notes for developers go in the module docstring and in comments."""
    schema = anthropic.transform_schema(output_type)
    notes = [
        text
        for text in _descriptions(schema)
        if any(marker in text for marker in _DEVELOPER_NOTE_MARKERS)
    ]
    assert notes == []


@pytest.mark.parametrize("output_type", _OUTPUT_TYPES, ids=lambda t: t.__name__)
def test_output_type_refuses_an_unknown_key(output_type: type[BaseModel]) -> None:
    """The validator enforces what the schema sent declares (no other property)."""
    with pytest.raises(ValidationError) as exc_info:
        output_type.model_validate({**_valid_output(output_type), "notes": "x"})
    assert _errors(exc_info) == [(("notes",), "extra_forbidden")]
