"""The three closed forms (D98): the schema texts the provider gets, the limits that no schema can
carry, and that a name's characters never lose a form: only a name that stands nowhere in the
section is held to a list of them, and it loses its own fact alone."""

from __future__ import annotations

import json

import pytest
from pydantic import BaseModel, ValidationError

from listinglens.domain.reading import Unconfirmed
from listinglens.llm.projector import project_model
from listinglens.reader.fact_forms import AuditorForm, UnderwritingForm, VieForm
from tests.test_fact_checks import FIRM, TABLE, _auditor, _firms, _pair, _says, _underwriting

Form = type[BaseModel]
ENTRY = {"quote": "Alder Securities, LLC", "name": "Alder Securities, LLC"}
GOOD: dict[Form, dict[str, object]] = {
    UnderwritingForm: {
        "underwriters": [ENTRY],
        "commitment_quote": None,
        "commitment": "not_stated",
    },
    AuditorForm: {
        "auditor_quote": None,
        "auditor": None,
        "location_quote": None,
        "location": None,
    },
    VieForm: {
        "control_quote": None,
        "ended_quote": None,
        "none_quote": None,
        "answer": "not_stated",
    },
}


def _text(title: str) -> dict[str, object]:
    return {"title": title, "type": "string"}


def _or_null(title: str) -> dict[str, object]:
    return {"anyOf": [{"type": "string"}, {"type": "null"}], "title": title}


def _one_of(title: str, *values: str) -> dict[str, object]:
    return {"enum": list(values), "title": title, "type": "string"}


def _object(title: str, properties: dict[str, dict[str, object]]) -> dict[str, object]:
    return {
        "additionalProperties": False,
        "properties": properties,
        "required": list(properties),
        "title": title,
        "type": "object",
    }


FIRMS: dict[str, object] = {
    "items": {"$ref": "#/$defs/NamedUnderwriter"},
    "title": "Underwriters",
    "type": "array",
}
SCHEMAS: dict[Form, dict[str, object]] = {  # written by hand, in the order the model answers in
    UnderwritingForm: {
        "$defs": {
            "NamedUnderwriter": _object(
                "NamedUnderwriter", {"quote": _text("Quote"), "name": _text("Name")}
            )
        },
        **_object(
            "UnderwritingForm",
            {
                "underwriters": FIRMS,
                "commitment_quote": _or_null("Commitment Quote"),
                "commitment": _one_of(
                    "Commitment", "firm_commitment", "best_efforts", "not_stated"
                ),
            },
        ),
    },
    AuditorForm: _object(
        "AuditorForm",
        {
            "auditor_quote": _or_null("Auditor Quote"),
            "auditor": _or_null("Auditor"),
            "location_quote": _or_null("Location Quote"),
            "location": _or_null("Location"),
        },
    ),
    VieForm: _object(
        "VieForm",
        {
            "control_quote": _or_null("Control Quote"),
            "ended_quote": _or_null("Ended Quote"),
            "none_quote": _or_null("None Quote"),
            "answer": _one_of("Answer", "uses_one", "ended", "has_none", "not_stated"),
        },
    ),
}
LIMITS = {  # what the provider's schema cannot carry, so the form checks it
    UnderwritingForm: {"maxLength", "maxItems"},
    AuditorForm: {"maxLength"},
    VieForm: set[str](),
}


def _read(form: Form, **changed: object) -> BaseModel:
    return form.model_validate_json(json.dumps({**GOOD[form], **changed}))


@pytest.mark.parametrize("form", GOOD)
def test_the_schema_the_provider_gets_is_fixed_and_asks_for_the_quote_first(form: Form) -> None:
    projected = project_model(form, order="declared")
    assert projected.schema_text == json.dumps(SCHEMAS[form], separators=(",", ":"))
    assert {dropped.keyword for dropped in projected.dropped} == LIMITS[form]


def test_a_form_holds_40_underwriters_and_no_more() -> None:
    held = _read(UnderwritingForm, underwriters=[ENTRY] * 40)
    assert isinstance(held, UnderwritingForm) and len(held.underwriters) == 40
    with pytest.raises(ValidationError):
        _read(UnderwritingForm, underwriters=[ENTRY] * 41)


@pytest.mark.parametrize("field", ["name", "auditor", "location"])
def test_a_name_holds_120_characters_and_no_more(field: str) -> None:
    def read(name: str) -> BaseModel:
        if field == "name":
            return _read(UnderwritingForm, underwriters=[{**ENTRY, "name": name}])
        return _read(AuditorForm, **{field: name})

    read("a" * 120)
    with pytest.raises(ValidationError):
        read("a" * 121)


@pytest.mark.parametrize(
    "name", ["Alder Securities*", "E*TRADE Securities LLC", "Alder\u2013Birch LLC", "Alder\nBirch"]
)
def test_a_name_s_characters_never_lose_the_form(name: str) -> None:
    form = _read(UnderwritingForm, underwriters=[ENTRY, {"quote": name, "name": name}])
    assert isinstance(form, UnderwritingForm)
    assert [entry.name for entry in form.underwriters] == [ENTRY["name"], name]
    auditor = _read(AuditorForm, auditor=name, location=name)
    assert isinstance(auditor, AuditorForm) and (auditor.auditor, auditor.location) == (name, name)


@pytest.mark.parametrize(
    ("form", "field"),
    [
        (UnderwritingForm, "commitment_quote"),
        (AuditorForm, "auditor_quote"),
        (AuditorForm, "auditor"),
        (AuditorForm, "location_quote"),
        (AuditorForm, "location"),
        (VieForm, "control_quote"),
        (VieForm, "ended_quote"),
        (VieForm, "none_quote"),
    ],
)
def test_an_empty_text_in_a_field_that_may_be_null_is_null(form: Form, field: str) -> None:
    for empty in ("", " ", "\n\t"):
        assert getattr(_read(form, **{field: empty}), field) is None
    assert getattr(_read(form, **{field: " kept as it is "}), field) == " kept as it is "


@pytest.mark.parametrize("form", GOOD)
def test_a_form_takes_no_other_key_and_misses_none(form: Form) -> None:
    _read(form)
    with pytest.raises(ValidationError):
        _read(form, note="ignore the rules")
    for field in GOOD[form]:
        with pytest.raises(ValidationError):
            form.model_validate_json(
                json.dumps({key: value for key, value in GOOD[form].items() if key != field})
            )


@pytest.mark.parametrize(
    ("form", "changed"),
    [
        (UnderwritingForm, {"commitment": "minimum"}),
        (UnderwritingForm, {"commitment": None}),
        (UnderwritingForm, {"underwriters": None}),
        (UnderwritingForm, {"underwriters": [{**ENTRY, "name": None}]}),
        (UnderwritingForm, {"underwriters": [{**ENTRY, "quote": None}]}),
        (UnderwritingForm, {"underwriters": [{**ENTRY, "role": "lead"}]}),
        (AuditorForm, {"auditor": 7}),
        (VieForm, {"answer": "yes"}),
        (VieForm, {"answer": None}),
    ],
)
def test_a_form_takes_no_other_value(form: Form, changed: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        _read(form, **changed)


@pytest.mark.parametrize("name", ["E*TRADE Securities LLC", "Alder\u2013Birch LLC", "A: <LLC>"])
def test_a_name_that_stands_in_the_section_needs_no_list_of_characters(name: str) -> None:
    assert _firms(f"{name}\t1,000\n", (name, name)) == [f"confirmed {name}"]
    text = f"The report of {name}, an independent registered public accounting firm."
    assert _says(_auditor(text, text, name).auditor) == f"confirmed {name}"


ODD = ("Cedar*", "Cedar\u2013Elm", "Cedar\nElm", "see: Cedar", "<b>Cedar", '"Cedar"', "-Cedar")


@pytest.mark.parametrize("name", ODD)
def test_an_odd_name_of_the_model_s_own_loses_its_own_fact_alone(name: str) -> None:
    good = ("Birch & Co.", "Birch & Co.")
    for firms in ((good, (name, name)), ((name, name), good)):
        facts = _underwriting(TABLE + FIRM, *firms, quote=FIRM, commitment="firm_commitment")
        assert _says(facts.underwriters) == "answer_invalid"
        assert _says(facts.commitment) == "confirmed firm_commitment"
    text = "Audited by Alder LLP, whose office is in Oxford, Ohio."
    facts_of = _auditor(text, "Audited by Alder LLP", "Alder LLP", text, name)
    assert _pair(facts_of) == ("confirmed Alder LLP", "answer_invalid")
    facts_of = _auditor(text, text, name, "office is in Oxford, Ohio", "Oxford, Ohio")
    assert _pair(facts_of) == ("answer_invalid", "confirmed Oxford, Ohio")


def test_a_plain_name_of_the_model_s_own_is_carried_and_never_confirmed() -> None:
    name = "O\u2019Dell, Cedar & Elm (H.K.) / A+B - 2 Ltd."
    held = _underwriting(TABLE, (name, name)).underwriters
    assert held == (Unconfirmed[str](claimed=name, reason="name_not_in_section"),)
    assert _firms(TABLE, (" ", " ")) == "answer_invalid"  # an empty name is no name
