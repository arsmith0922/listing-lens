"""The v2 narrative (D88, commit 4): ten fixed sections, the company, its route and its red flags
before v1's seven, v1's claim and section models with every limit of v1, the table of the kinds
each section takes, where a count goes and where a primary fact must be referenced."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from listinglens.llm.projector import project_model
from listinglens.memo import narrative as n
from listinglens.memo import narrative_v2 as v2
from listinglens.memo.narrative import Claim, Narrative, Section
from listinglens.memo.narrative_v2 import NarrativeV2
from tests.test_memo_policy import banned_in

EMPTY = Section(claims=())
CLAIM = Claim(kind="fact", text="The window holds flags.", refs=("flags.window",), basis=())


def draft(**sections: Section) -> NarrativeV2:
    return NarrativeV2.model_validate({**{name: EMPTY for name in v2.SECTIONS_V2}, **sections})


def test_the_sections_and_their_order_are_the_pinned_literal() -> None:
    assert v2.SECTIONS_V2 == (
        "company",
        "route",
        "red_flags",
        "reported_financials",
        "findings",
        "standards",
        "not_measured",
        "exchange_status",
        "filings",
        "verdict",
    )
    assert tuple(NarrativeV2.model_fields) == v2.SECTIONS_V2
    assert v2.SECTIONS_V2[3:] == n.SECTIONS
    assert all(field.annotation is Section for field in NarrativeV2.model_fields.values())
    assert banned_in(v2.SECTIONS_V2) == []


def test_the_kinds_each_section_may_be_about_are_the_pinned_table() -> None:
    own = {
        "company": {"incorporation", "business_address", "filer_forms", "filer_category"},
        "route": {"route", "route_question", "lookup"},
        "red_flags": {"flag_window", "flag", "deadlines", "search", "auditor_note", "lookup"},
    }
    new = {name: frozenset(kinds | {"company"}) for name, kinds in own.items()}
    assert {**new, **n.SECTION_KINDS} == v2.SECTION_KINDS_V2
    assert list(v2.SECTION_KINDS_V2) == list(v2.SECTIONS_V2)
    assert all(v2.SECTION_KINDS_V2[name] is n.SECTION_KINDS[name] for name in n.SECTIONS)


@pytest.mark.parametrize(
    ("name", "sections"),
    [
        ("flags.window.all", ("red_flags",)),
        ("flags.window.kind.late_filing_notice", ("red_flags",)),
        ("flags.before.omitted", ("red_flags",)),
        ("context.window.comment_letter", ("red_flags",)),
        ("context.before.officer_change", ("red_flags",)),
        ("filings.returned", ("filings",)),
        ("gaps", ("reported_financials", "not_measured")),
        ("tier.capital.findings_breached", ("findings",)),
        ("tier.capital.rules_not_measured", ("not_measured",)),
        ("flagship", ()),
        ("mystery", ()),
    ],
)
def test_a_count_goes_to_the_sections_its_name_says(name: str, sections: tuple[str, ...]) -> None:
    assert v2.sections_of_count_v2(name) == sections


@pytest.mark.parametrize(
    ("kind", "fact_id", "section"),
    [
        ("incorporation", "issuer.incorporation", "company"),
        ("business_address", "issuer.business_address", "company"),
        ("filer_forms", "issuer.filer_forms", "company"),
        ("filer_category", "issuer.filer_category.large-accelerated-filer", "company"),
        ("route", "route", "route"),
        ("route_question", "route.question", "route"),
        ("lookup", "lookup.classify_pathway.ipo_header", "route"),
        ("lookup", "lookup.classify_pathway.settlement_document.1", "route"),
        ("lookup", "lookup.list_red_flags.form25", "red_flags"),
        ("flag", "flag.bankruptcy.2026-01-02.0000000000-26-000001", "red_flags"),
        ("deadlines", "flags.deadlines", "red_flags"),
        ("search", "search.notice", "red_flags"),
        ("count", "count.flags.window.all", "red_flags"),
        ("count", "count.flags.window.kind.late_filing_notice", "red_flags"),
        ("count", "count.flags.before.all", "red_flags"),
        ("count", "count.tier.capital.findings_breached", "findings"),
        ("count", "count.tier.capital.findings_clear", None),
        ("reported_financials", "tier.capital.reported_financials", "reported_financials"),
        ("financial_caveat", "tier.capital.financial_caveat", "reported_financials"),
        ("finding", "find.nasdaq-5550b1-c-equity", "findings"),
        ("flag_window", "flags.window", None),
        ("auditor_note", "flags.auditor_note", None),
        ("verdict", "tier.capital.verdict", None),
    ],
)
def test_a_primary_fact_is_referenced_in_the_section_of_its_kind_or_id(
    kind: str, fact_id: str, section: str | None
) -> None:
    assert v2.primary_section_v2(kind, fact_id) == section


def test_v1s_limits_hold_in_every_section_and_over_the_draft() -> None:
    with pytest.raises(ValidationError, match="too_long"):
        Section(claims=(CLAIM,) * (n.MAX_CLAIMS_PER_SECTION + 1))
    full = {name: Section(claims=(CLAIM,) * 10) for name in v2.SECTIONS_V2}
    assert len(draft(**full).claims()) == n.MAX_CLAIMS
    with pytest.raises(ValidationError, match="the draft has too many claims"):
        draft(**{**full, "company": Section(claims=(CLAIM,) * 11)})
    long = Claim(kind="fact", text="w" * 400, refs=("flags.window",), basis=())
    sixty = {name: Section(claims=(long,) * 6) for name in v2.SECTIONS_V2}
    assert len(draft(**sixty).claims()) == 60
    with pytest.raises(ValidationError, match="the draft is too long"):
        draft(**{**sixty, "verdict": Section(claims=(long,) * 7)})


def test_every_limit_the_projector_drops_is_held_by_the_model_as_in_v1() -> None:
    dropped = {(d.path, d.keyword) for d in project_model(NarrativeV2).dropped}
    assert dropped == {(d.path, d.keyword) for d in project_model(Narrative).dropped}


def test_a_v2_draft_needs_all_ten_sections_and_is_never_a_v1_narrative() -> None:
    with pytest.raises(ValidationError):
        NarrativeV2.model_validate({name: EMPTY for name in n.SECTIONS})
    with pytest.raises(ValidationError):
        Narrative.model_validate({name: EMPTY for name in v2.SECTIONS_V2})


def test_claims_come_back_in_reading_order_with_their_place() -> None:
    other = Claim(kind="fact", text="The route is known.", refs=("route",), basis=())
    found = draft(
        verdict=Section(claims=(CLAIM,)),
        company=Section(claims=(CLAIM, other)),
        red_flags=Section(claims=(other,)),
    ).claims()
    assert [(section, index) for section, index, _ in found] == [
        ("company", 0),
        ("company", 1),
        ("red_flags", 0),
        ("verdict", 0),
    ]
