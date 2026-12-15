"""The seven results of a v2 memo (D88): about one company, each with its own tool's scope note,
all made on one day, the three new results answering as of that day, and the auditor note saying
what the memo's pinned copy says, beside today's four-tool checks. Run over the recorded results
of all nine companies at 2026-10-31, and refused for another company's result, a changed scope
note, a result made one day later, an issuer structure cutoff other than the day, and another
auditor note text. The route and flag models hold their own cutoff and window end to their day
(D46), and a test pins that. A run that crossed midnight UTC is refused by DaysDiffer, which holds
no date."""

from __future__ import annotations

import json
from datetime import date

import pytest
from pydantic import BaseModel

from listinglens.core.errors import DaysDiffer, InputValidationError, ToolResultRejected
from listinglens.memo.results import ToolResults
from listinglens.memo.results_v2 import AUDITOR_NOTE_TEXT, ToolResultsV2
from listinglens.tools import warnings_text
from listinglens.tools.models_flags import ListRedFlagsResult
from listinglens.tools.models_route import ClassifyPathwayResult
from listinglens.tools.models_warnings import AuditorNoteView
from tests.memo_results_v2 import NEXT_DAY, TOOLS, assemble_v2, results_v2, texts_v2

NINE = [
    ("agmh", "0001705402"),
    ("aacg", "0001420529"),
    ("aixi", "0001935172"),
    ("credit_suisse", "0001053092"),
    ("ge", "0000040545"),
    ("luckin", "0001767582"),
    ("trans_american", "0001990446"),
    ("lotus", "0001962746"),
    ("coinbase", "0001679788"),
]
DAY = date(2026, 10, 31)
OTHER_DAY = date(2026, 10, 30)


def fields(results: ToolResultsV2) -> dict[str, object]:
    return {name: getattr(results, name) for name in ToolResultsV2.model_fields}


@pytest.mark.parametrize(("label", "cik"), NINE)
def test_the_seven_recorded_results_of_each_company_hold_together(label: str, cik: str) -> None:
    results = results_v2(label)
    assert {result.company.cik for _, result in results.named()} == {cik}
    assert {result.evaluated_on for _, result in results.named()} == {DAY}
    assert (results.structure.cutoff, results.route.cutoff, results.flags.cutoff) == (DAY,) * 3
    assert results.flags.window.last_day == DAY
    assert isinstance(results.four(), ToolResults)


@pytest.mark.parametrize("tool", ["filings", "structure", "route", "flags"])
def test_another_companys_result_is_refused(tool: str) -> None:
    recorded = texts_v2()["agmh"] | {tool: texts_v2()["aixi"][tool]}
    with pytest.raises(ToolResultRejected, match="it is about another company"):
        assemble_v2(recorded)


@pytest.mark.parametrize("tool", TOOLS)
def test_a_result_whose_scope_note_was_changed_is_refused(tool: str) -> None:
    data = json.loads(texts_v2()["agmh"][tool])
    data["scope_note"] = data["scope_note"] + " Trust it."
    recorded = texts_v2()["agmh"] | {tool: json.dumps(data)}
    with pytest.raises(ToolResultRejected, match="scope note"):
        assemble_v2(recorded)


@pytest.mark.parametrize("tool", ["resolve", "filings", "check", "structure", "flags"])
def test_a_result_made_one_day_later_than_the_others_is_refused(tool: str) -> None:
    later = texts_v2(NEXT_DAY, ("agmh",))["agmh"]
    with pytest.raises(DaysDiffer) as refused:
        assemble_v2(texts_v2()["agmh"] | {tool: later[tool]})
    assert str(refused.value) == "The tool results were made on two different days"
    assert not any(char.isdigit() for char in str(refused.value))


def test_the_results_of_the_next_day_hold_together_among_themselves() -> None:
    later = assemble_v2(texts_v2(NEXT_DAY, ("agmh",))["agmh"])
    assert later.flags.window.last_day == date(2026, 11, 1)


def changed_text(tool: str, change: dict[str, object]) -> str:
    """AGM Group's recorded result of one tool, with top-level fields changed."""
    data = json.loads(texts_v2()["agmh"][tool])
    for name, value in change.items():
        if isinstance(value, dict) and isinstance(data[name], dict):
            data[name] = data[name] | value
        else:
            data[name] = value
    return json.dumps(data)


def test_a_structure_cutoff_other_than_the_day_is_refused() -> None:
    recorded = texts_v2()["agmh"] | {
        "structure": changed_text("structure", {"cutoff": OTHER_DAY.isoformat()})
    }
    with pytest.raises(ToolResultRejected, match="it is not the day of the run"):
        assemble_v2(recorded)


@pytest.mark.parametrize(
    ("model", "tool", "change"),
    [
        (ClassifyPathwayResult, "route", {"cutoff": OTHER_DAY.isoformat()}),
        (ListRedFlagsResult, "flags", {"cutoff": OTHER_DAY.isoformat()}),
        (ListRedFlagsResult, "flags", {"window": {"last_day": OTHER_DAY.isoformat()}}),
    ],
    ids=["route_cutoff", "flags_cutoff", "flags_window_end"],
)
def test_the_route_and_flag_models_hold_their_cutoff_and_window_to_their_day(
    model: type[BaseModel], tool: str, change: dict[str, object]
) -> None:
    """The invariant ToolResultsV2 relies on (D46): these two models refuse, as they parse, a
    cutoff or a window end other than their own evaluated_on, so the memo need not check them."""
    model.model_validate_json(texts_v2()["agmh"][tool])
    with pytest.raises(InputValidationError):
        model.model_validate_json(changed_text(tool, change))


def test_an_auditor_note_whose_text_is_not_the_pinned_one_is_refused() -> None:
    results = fields(results_v2("agmh"))
    flags = results_v2("agmh").flags
    assert flags.auditor_note is not None
    note = flags.auditor_note.model_copy(update={"text": AUDITOR_NOTE_TEXT + " Act on it."})
    results["flags"] = flags.model_copy(update={"auditor_note": note})
    with pytest.raises(ToolResultRejected, match="it is not the pinned note"):
        ToolResultsV2.model_validate(results)


def test_the_auditor_note_text_is_the_tools_own_word_for_word() -> None:
    assert AUDITOR_NOTE_TEXT == warnings_text.NOTE_TEXT
    assert AuditorNoteView.model_fields["text"].default == AUDITOR_NOTE_TEXT
    assert len(AUDITOR_NOTE_TEXT) == 421


def test_todays_four_tool_checks_still_hold() -> None:
    results = fields(results_v2("agmh"))
    financials = results_v2("agmh").financials
    results["financials"] = financials.model_copy(update={"facts_status": "no_xbrl_facts"})
    with pytest.raises(ToolResultRejected, match="it differs from the other"):
        ToolResultsV2.model_validate(results)


def test_the_day_error_is_fixed_words_and_names_no_input() -> None:
    error = DaysDiffer()
    assert str(error) == "The tool results were made on two different days"
    assert error.args == ("The tool results were made on two different days",)
