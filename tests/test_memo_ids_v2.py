"""The ids of the v2 kinds (D88, ruling 5): built from the fact's own content, so stable across
tool days. A kind that occurs once has one id, and a filer category part and a search are named
by their content. A flag and a lookup carry what the value does not hold (an accession, a place in
a list), so the value alone calls for no id, and flag_id and lookup_id name them."""

from __future__ import annotations

from datetime import date

import pytest

from listinglens.core.errors import FactInvalid
from listinglens.memo.fact_value import FactValue
from listinglens.memo.ids import SINGLE_IDS, expected_id, flag_id, lookup_id
from listinglens.memo.values_v2 import (
    AuditorNoteValue,
    BusinessAddressValue,
    DeadlinesValue,
    FilerCategoryValue,
    FilerFormsValue,
    FlagValue,
    FlagWindowValue,
    IncorporationValue,
    LookupValue,
    RouteQuestionValue,
    RouteValue,
    SearchValue,
)

DAY = date(2026, 10, 31)


def test_each_kind_that_occurs_once_has_its_one_id() -> None:
    values: list[FactValue] = [
        IncorporationValue(code="E9", place="Cayman Islands", as_of="record_as_served"),
        BusinessAddressValue(city="SHANGHAI", code="F4", place="China", as_of="record_as_served"),
        FilerFormsValue(
            files_as="foreign_issuer_forms", form_type="6-K", filed=DAY, as_of="cutoff"
        ),
        RouteValue(
            outcome="not_established",
            route=None,
            candidates=(),
            reason=None,
            settlement="not_needed",
            settled_by=None,
            phrase=None,
            stage=None,
            stage_on=None,
            counterparty_cik=None,
        ),
        RouteQuestionValue(asked="traditional_ipo", relation="not_established"),
        FlagWindowValue(first_day=date(2023, 11, 1), last_day=DAY),
        DeadlinesValue(status="no_annual_report", side=None, years_checked=0, stopped_by=None),
        AuditorNoteValue(covers=3, business_address="F4", filer_category=None, filer_forms=None),
    ]
    assert [expected_id(value) for value in values] == [
        "issuer.incorporation",
        "issuer.business_address",
        "issuer.filer_forms",
        "route",
        "route.question",
        "flags.window",
        "flags.deadlines",
        "flags.auditor_note",
    ]
    assert len(SINGLE_IDS) == len(values)


def test_a_category_part_and_a_search_are_named_by_their_content() -> None:
    parts = ("Non-accelerated filer", "Emerging growth company", "Large accelerated filer")
    assert [
        expected_id(FilerCategoryValue(category=p, as_of="record_as_served")) for p in parts
    ] == [
        "issuer.filer_category.non-accelerated-filer",
        "issuer.filer_category.emerging-growth-company",
        "issuer.filer_category.large-accelerated-filer",
    ]
    search = SearchValue(
        search="going_concern",
        status="not_needed",
        matched=0,
        read=0,
        after_decision=0,
        limit_reached=0,
        not_in_record=0,
        truncated=False,
        unavailable=0,
        mentions=0,
        kinds_not_looked_for=(),
    )
    assert expected_id(search) == "search.going_concern"


def missed(on: date) -> FlagValue:
    return FlagValue(
        flag="missed_annual_report",
        severity="high",
        window="before",
        on=on,
        form_type="20-F",
        filed=date(2016, 3, 24),
        period=date(on.year - 1, 12, 31),
        report_filed=None,
        detail=None,
        item=None,
        letter=False,
    )


def test_a_flag_and_a_lookup_call_for_no_id_of_their_own() -> None:
    lookup = LookupValue(tool="classify_pathway", lookup="form25", error="upstream_error")
    assert expected_id(missed(date(2017, 5, 29))) is None
    assert expected_id(lookup) is None


def test_a_flag_id_is_its_kind_its_date_and_its_filing() -> None:
    """Credit Suisse's six older missed annual reports cite one 20-F: the date tells them apart.
    A flag of another kind on the same filing differs by its kind."""
    shared = "0001370368-16-000114"
    days = [date(2017, 5, 29), date(2018, 5, 29), date(2019, 5, 29), date(2020, 7, 13)]
    days += [date(2021, 5, 29), date(2022, 5, 29)]
    ids = [flag_id(missed(day), shared) for day in days]
    assert ids[0] == "flag.missed_annual_report.2017-05-29.0001370368-16-000114"
    assert len(set(ids)) == 6
    other = missed(days[0]).model_copy(update={"flag": "late_filing_notice", "severity": "medium"})
    assert flag_id(other, shared) == "flag.late_filing_notice.2017-05-29.0001370368-16-000114"


def test_a_lookup_id_names_its_tool_and_lookup_and_a_listed_one_its_place() -> None:
    header = LookupValue(tool="list_red_flags", lookup="ipo_header", error="rate_limited")
    form25 = LookupValue(tool="classify_pathway", lookup="form25", error="upstream_error")
    document = form25.model_copy(update={"lookup": "settlement_document"})
    assert lookup_id(header, None) == "lookup.list_red_flags.ipo_header"
    assert lookup_id(form25, 2) == "lookup.classify_pathway.form25.2"
    assert lookup_id(document, 1) == "lookup.classify_pathway.settlement_document.1"
    order = LookupValue(tool="classify_pathway", lookup="abandonment", error="limit_reached")
    assert lookup_id(order, 4) == "lookup.classify_pathway.abandonment.4"  # D96
    for value, place in ((header, 1), (form25, None), (form25, 0), (order, None)):
        with pytest.raises(FactInvalid):
            lookup_id(value, place)
