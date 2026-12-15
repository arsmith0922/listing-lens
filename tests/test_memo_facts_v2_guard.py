"""The memo-facts-v1 guard (D88): a v1 fact set holds v1's fifteen kinds only, no older mark on a
figure, no count of flags and no quote. Each name the v1 pin leaves out
(test_memo_facts_format.V2_ONLY) is put into the golden Xiao-I set here, and each is refused, so
v1's stored shape really is what the pin says it is."""

from __future__ import annotations

import json
from datetime import date
from functools import cache

import pytest

from listinglens.core.errors import FactInvalid
from listinglens.memo import rules
from listinglens.memo.build import build_fact_set
from listinglens.memo.fact_value import FactValue
from listinglens.memo.facts import FactSet
from listinglens.memo.ids import expected_id, flag_id, lookup_id
from listinglens.memo.values import CountValue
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
from tests.memo_results import results_for
from tests.test_memo_facts_format import V2_ONLY

REFUSED = "memo-facts-v1 holds no v2 kind and no v2 field"
DAY = date(2026, 10, 31)
FLAG = FlagValue(
    flag="late_filing_notice",
    severity="medium",
    window="in",
    on=date(2026, 4, 29),
    form_type="NT 20-F",
    filed=date(2026, 4, 29),
    period=date(2025, 12, 31),
    report_filed=None,
    detail=None,
    item=None,
    letter=False,
)
LOOKUP = LookupValue(tool="classify_pathway", lookup="ipo_header", error="upstream_error")
# One fact of each v2 kind, with its id.
V2_FACTS: dict[str, tuple[str, FactValue]] = {
    "IncorporationValue": (
        "issuer.incorporation",
        IncorporationValue(code="E9", place="Cayman Islands", as_of="record_as_served"),
    ),
    "BusinessAddressValue": (
        "issuer.business_address",
        BusinessAddressValue(city="SHANGHAI", code="F4", place="China", as_of="record_as_served"),
    ),
    "FilerFormsValue": (
        "issuer.filer_forms",
        FilerFormsValue(
            files_as="foreign_issuer_forms", form_type="6-K", filed=DAY, as_of="cutoff"
        ),
    ),
    "FilerCategoryValue": (
        "issuer.filer_category.non-accelerated-filer",
        FilerCategoryValue(category="Non-accelerated filer", as_of="record_as_served"),
    ),
    "RouteValue": (
        "route",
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
    ),
    "RouteQuestionValue": (
        "route.question",
        RouteQuestionValue(asked="traditional_ipo", relation="not_established"),
    ),
    "LookupValue": (lookup_id(LOOKUP, None), LOOKUP),
    "FlagWindowValue": ("flags.window", FlagWindowValue(first_day=date(2023, 11, 1), last_day=DAY)),
    "FlagValue": (flag_id(FLAG, "0001213900-26-049353"), FLAG),
    "DeadlinesValue": (
        "flags.deadlines",
        DeadlinesValue(
            status="computed", side="foreign_issuer_forms", years_checked=3, stopped_by=None
        ),
    ),
    "SearchValue": (
        "search.notice",
        SearchValue(
            search="notice",
            status="read",
            matched=6,
            read=6,
            after_decision=None,
            limit_reached=0,
            not_in_record=0,
            truncated=False,
            unavailable=0,
            mentions=1,
            kinds_not_looked_for=(),
        ),
    ),
    "AuditorNoteValue": (
        "flags.auditor_note",
        AuditorNoteValue(
            covers=2,
            business_address="F4",
            filer_category="Non-accelerated filer",
            filer_forms="foreign_issuer_forms",
        ),
    ),
}


QUOTE: dict[str, object] = {
    "kind": "text",
    "cik": "0001935172",
    "accession_no": "0001213900-26-049353",
    "document_name": "ea0201234-6k.htm",
    "section_label": "Exchange notice",
    "anchor_text": "received a letter from the Listing Qualifications Department",
    "char_start": 10,
    "char_end": 70,
}
PASSAGE: dict[str, object] = QUOTE | {
    "kind": "passage",
    "section_label": "Going concern",
    "byte_start": 12,
    "byte_end": 72,
}


@cache
def golden_json() -> str:
    return build_fact_set(results_for("aixi", "check_dir")).facts.model_dump_json()


def golden() -> dict[str, list[dict[str, object]]]:
    data: dict[str, list[dict[str, object]]] = json.loads(golden_json())
    return data


def with_fact(fact_id: str, value: FactValue) -> str:
    """The golden set with one more fact, placed last in the reading order, citing what the
    company's CIK fact cites."""
    data = golden()
    facts = data["facts"]
    cik = next(fact for fact in facts if fact["id"] == "company.cik")
    facts.append(
        {
            "id": fact_id,
            "kind": value.type,
            "lead": rules.expected_lead(value.type, value),
            "order": len(facts),
            "value": value.model_dump(mode="json"),
            "citations": cik["citations"],
            "rests_on": [],
        }
    )
    facts.sort(key=lambda fact: str(fact["id"]))
    return json.dumps(data)


def with_older_figure() -> str:
    data = golden()
    figure = next(fact for fact in data["facts"] if fact["kind"] == "figure")
    value = figure["value"]
    assert isinstance(value, dict)
    value["older"] = True
    return json.dumps(data)


def with_quote(quote: dict[str, object]) -> str:
    """The golden set with a quote table, keyed to one of its facts."""
    data: dict[str, object] = dict(golden())
    data["quotes"] = {"company.cik": quote}
    return json.dumps(data)


def case(name: str) -> str:
    if name == "FigureValue.older":
        return with_older_figure()
    if name in ("FactSet.quotes", "TextQuote"):
        return with_quote(QUOTE)
    if name == "PassageQuote":
        return with_quote(PASSAGE)
    if name == "CountValue.flag":
        count = CountValue(
            name="flags.window.kind.late_filing_notice", count=1, flag="late_filing_notice"
        )
        return with_fact(f"count.{count.name}", count)
    return with_fact(*V2_FACTS[name])


def test_the_golden_set_itself_is_a_v1_set() -> None:
    assert FactSet.model_validate_json(golden_json()).format == "memo-facts-v1"


def test_every_v2_fact_here_has_the_id_its_value_calls_for() -> None:
    for fact_id, value in V2_FACTS.values():
        assert expected_id(value) in (fact_id, None)


@pytest.mark.parametrize("name", V2_ONLY)
def test_a_v1_set_holding_a_v2_only_name_is_refused(name: str) -> None:
    with pytest.raises(FactInvalid, match=REFUSED):
        FactSet.model_validate_json(case(name))


def test_the_cases_are_exactly_the_names_the_v1_pin_leaves_out() -> None:
    quotes = {"FactSet.quotes", "TextQuote", "PassageQuote"}
    assert {*V2_FACTS, "FigureValue.older", "CountValue.flag", *quotes} == set(V2_ONLY)


@pytest.mark.parametrize(
    "name", ["flags.window.all", "flags.before.all", "context.window.officer_change"]
)
def test_a_v1_set_holding_a_count_of_flags_is_refused(name: str) -> None:
    count = CountValue(name=name, count=0)
    with pytest.raises(FactInvalid, match=REFUSED):
        FactSet.model_validate_json(with_fact(f"count.{name}", count))
