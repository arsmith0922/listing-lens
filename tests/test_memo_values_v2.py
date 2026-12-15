"""The values of the twelve v2 kinds (D88), and the two optional fields v1's values gain: each
value takes what fits its kind and refuses what does not, and an absent optional field is left
out of every serialized form, so a v1 value dumps byte for byte as before (D69's precedent)."""

from __future__ import annotations

from datetime import date

import pytest
from pydantic import ValidationError

from listinglens.core.errors import FactInvalid, IdentityRefused
from listinglens.memo.canonical import dumps
from listinglens.memo.values import CountValue, FigureValue
from listinglens.memo.values_v2 import (
    AuditorNoteValue,
    BusinessAddressValue,
    DeadlinesValue,
    FilerFormsValue,
    FlagValue,
    FlagWindowValue,
    IncorporationValue,
    RouteValue,
    SearchValue,
)
from listinglens.tools.models_financials import PeriodView

DAY = date(2026, 10, 31)
ROUTE = {
    "outcome": "route",
    "route": "traditional_ipo",
    "candidates": ("traditional_ipo", "direct_listing"),
    "reason": "offering_forms_alike",
    "settlement": "read",
    "settled_by": "phrase",
    "phrase": "this is an initial public offering",
    "stage": "listed",
    "stage_on": date(2018, 4, 17),
    "counterparty_cik": None,
}
FLAG = {
    "flag": "reported_auditor_change",
    "severity": "medium",
    "window": "in",
    "on": date(2024, 5, 10),
    "form_type": "6-K",
    "filed": date(2024, 5, 10),
    "period": None,
    "report_filed": None,
    "detail": "resigned",
    "item": None,
    "letter": True,
}
SEARCH = {
    "search": "auditor",
    "status": "read",
    "matched": 10,
    "read": 10,
    "after_decision": 0,
    "limit_reached": 0,
    "not_in_record": 0,
    "truncated": False,
    "unavailable": 0,
    "mentions": 4,
    "kinds_not_looked_for": (),
}


def figure(older: bool | None) -> FigureValue:
    period = PeriodView(
        kind="duration", instant=None, start=date(2021, 1, 1), end=date(2021, 12, 31)
    )
    return FigureValue(
        concept="income_from_continuing_operations",
        amount="-110531000",
        unit="USD",
        period=period,
        translation=False,
        twins=(),
        basis="net_income_by_identity",
        disagreements=(),
        older=True if older else None,
    )


def test_an_absent_older_mark_is_left_out_of_every_serialized_form() -> None:
    plain, marked = figure(None), figure(True)
    assert "older" not in plain.model_dump() and "older" not in plain.model_dump(mode="json")
    assert '"older"' not in plain.model_dump_json()
    assert marked.model_dump(mode="json")["older"] is True
    assert FigureValue.model_validate_json(marked.model_dump_json()) == marked
    with pytest.raises(ValidationError):
        FigureValue.model_validate({**plain.model_dump(), "older": False})


def test_a_flag_is_set_exactly_on_a_count_of_one_kind_and_left_out_when_absent() -> None:
    kind = CountValue(
        name="flags.window.kind.late_filing_notice", count=3, flag="late_filing_notice"
    )
    assert kind.model_dump(mode="json")["flag"] == "late_filing_notice"
    plain = CountValue(name="flags.window.all", count=14)
    assert (
        dumps(plain.model_dump(mode="json"))
        == '{"count":14,"name":"flags.window.all","type":"count"}'
    )


@pytest.mark.parametrize(
    ("name", "flag", "why"),
    [
        ("flags.window.kind.late_filing_notice", None, "flag is set exactly"),
        ("flags.window.all", "auditor_change", "flag is set exactly"),
        ("flags.window.kind.late_filing_notice", "auditor_change", "not the kind it names"),
    ],
    ids=["kind_count_without_flag", "flag_on_another_count", "flag_not_the_named_kind"],
)
def test_a_count_whose_flag_does_not_fit_its_name_is_refused(
    name: str, flag: str | None, why: str
) -> None:
    with pytest.raises(FactInvalid, match=why):
        CountValue.model_validate({"name": name, "count": 1, "flag": flag})


def test_the_company_values_hold_codes_and_labels_and_refuse_anything_else() -> None:
    IncorporationValue(code="D8", place="Virgin Islands, British", as_of="record_as_served")
    BusinessAddressValue(city="WANCHAI", code="K3", place="Hong Kong", as_of="record_as_served")
    with pytest.raises(FactInvalid):
        BusinessAddressValue(city=None, code=None, place="Hong Kong", as_of="record_as_served")
    with pytest.raises(ValidationError):
        IncorporationValue(code="d8", place=None, as_of="record_as_served")
    with pytest.raises(IdentityRefused):
        IncorporationValue(code="D8", place="Ile\u00a0de France", as_of="record_as_served")
    FilerFormsValue(files_as="no_deciding_filing", form_type=None, filed=None, as_of="cutoff")
    with pytest.raises(FactInvalid):
        FilerFormsValue(files_as="domestic_forms", form_type=None, filed=None, as_of="cutoff")
    with pytest.raises(FactInvalid):
        FilerFormsValue(files_as="no_deciding_filing", form_type="8-K", filed=DAY, as_of="cutoff")


@pytest.mark.parametrize(
    "change",
    [
        {"route": None},
        {"settled_by": None},
        {"phrase": None},
        {"settled_by": "forms"},
        {"reason": None},
        {"stage_on": None},
        {
            "outcome": "candidates",
            "route": None,
            "settled_by": None,
            "phrase": None,
            "candidates": (),
        },
        {"outcome": "not_established", "candidates": (), "reason": None},
    ],
)
def test_a_route_whose_parts_do_not_fit_its_outcome_is_refused(change: dict[str, object]) -> None:
    RouteValue.model_validate(ROUTE)
    with pytest.raises(FactInvalid):
        RouteValue.model_validate({**ROUTE, **change})


def test_a_route_refuses_a_phrase_that_is_not_calibrated() -> None:
    with pytest.raises(ValidationError):
        RouteValue.model_validate({**ROUTE, "phrase": "direct listing"})


def test_the_window_flag_deadline_and_note_values_check_their_parts() -> None:
    FlagValue.model_validate(FLAG)
    with pytest.raises(FactInvalid):
        FlagValue.model_validate({**FLAG, "flag": "auditor_change"})
    with pytest.raises(ValidationError):
        FlagValue.model_validate({**FLAG, "item": "Item 4.01"})
    with pytest.raises(FactInvalid):
        FlagWindowValue(first_day=DAY, last_day=date(2023, 11, 1))
    DeadlinesValue(status="no_annual_report", side=None, years_checked=0, stopped_by=None)
    with pytest.raises(FactInvalid):
        DeadlinesValue(status="computed", side=None, years_checked=8, stopped_by=None)
    with pytest.raises(FactInvalid):
        DeadlinesValue(status="no_annual_report", side=None, years_checked=1, stopped_by=None)
    with pytest.raises(FactInvalid):
        AuditorNoteValue(
            covers=2, business_address="F4", filer_category=None, filer_forms="domestic_forms"
        )
    with pytest.raises(ValidationError):
        AuditorNoteValue(covers=0, business_address="F4", filer_category=None, filer_forms=None)


@pytest.mark.parametrize(
    "change",
    [
        {"after_decision": None},
        {"search": "notice"},
        {"kinds_not_looked_for": ("reported_auditor_change",)},
        {"status": "unavailable", "kinds_not_looked_for": ("going_concern_doubt",)},
    ],
)
def test_a_search_whose_parts_do_not_fit_it_is_refused(change: dict[str, object]) -> None:
    SearchValue.model_validate(SEARCH)
    failed = {
        **SEARCH,
        "status": "unavailable",
        "kinds_not_looked_for": ("reported_auditor_change",),
    }
    SearchValue.model_validate(failed)
    with pytest.raises(FactInvalid):
        SearchValue.model_validate({**SEARCH, **change})


@pytest.mark.parametrize(
    ("flag", "severity"),
    [
        ("reported_auditor_change", "high"),
        ("late_filing_notice", "high"),
        ("going_concern_doubt", "medium"),
        ("missed_annual_report", "medium"),
    ],
)
def test_a_flag_whose_severity_is_not_its_kinds_is_refused(flag: str, severity: str) -> None:
    changed = {**FLAG, "flag": flag, "severity": severity, "detail": None, "letter": False}
    with pytest.raises(FactInvalid, match="severity"):
        FlagValue.model_validate(changed)
