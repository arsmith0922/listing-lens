"""The lead marks of the v2 kinds and the flag counts (D88, ruling 6), each decided from the fact's
own value and written here by hand. Every company fact, the route and every lookup are primary.
The route question is primary when the route asked about is not the route found, and a flag when
it is high and in the window. flags.window.all is primary at any count, a kind count for a medium
kind, and flags.before.all when nonzero. The deadlines are primary unless computed, and a search
when it failed, was cut short or could not read a document. The window and the auditor note are
secondary, and everything else is context."""

from __future__ import annotations

import pytest

from listinglens.core.errors import FactInvalid
from listinglens.memo.fact_value import FactValue
from listinglens.memo.rules import expected_lead
from listinglens.memo.values_v2 import DeadlinesValue, LookupValue, RouteQuestionValue
from tests.memo_v2_sets import HIGH, MEDIUM, OLDER, changed, count, flag, load, sample, search

LEAD_REFUSED = "the lead mark does not fit the kind"


def deadlines(status: str) -> DeadlinesValue:
    side = "domestic_forms" if status == "computed" else None
    return DeadlinesValue.model_validate(
        {"status": status, "side": side, "years_checked": 0, "stopped_by": None}
    )


CASES: list[tuple[str, FactValue, str]] = [
    ("question_same", RouteQuestionValue(asked="spac_ipo", relation="same"), "secondary"),
    ("question_differ", RouteQuestionValue(asked="spac_ipo", relation="differ"), "primary"),
    (
        "question_among",
        RouteQuestionValue(asked="spac_ipo", relation="among_candidates"),
        "primary",
    ),
    (
        "question_not_among",
        RouteQuestionValue(asked="spac_ipo", relation="not_among_candidates"),
        "primary",
    ),
    (
        "question_not_established",
        RouteQuestionValue(asked="spac_ipo", relation="not_established"),
        "secondary",
    ),
    ("flag_high_in", flag(), "primary"),
    ("flag_high_before", flag(window="before"), "secondary"),
    (
        "flag_medium_in",
        flag(flag="auditor_change", severity="medium", item="4.01"),
        "secondary",
    ),
    ("window_all_zero", count("flags.window.all", 0), "primary"),
    ("window_all_nine", count("flags.window.all", 9), "primary"),
    ("window_high", count("flags.window.high", 9), "context"),
    ("window_medium", count("flags.window.medium", 5), "context"),
    (
        "kind_medium",
        count("flags.window.kind.obligation_triggered", 2, "obligation_triggered"),
        "primary",
    ),
    ("kind_high", count("flags.window.kind.bankruptcy", 1, "bankruptcy"), "context"),
    ("before_all_nonzero", count("flags.before.all", 13), "primary"),
    ("before_all_zero", count("flags.before.all", 0), "context"),
    ("before_high", count("flags.before.high", 4), "context"),
    ("before_omitted", count("flags.before.omitted", 3), "context"),
    ("context_count", count("context.before.comment_letter", 2), "context"),
    ("deadlines_computed", deadlines("computed"), "context"),
    ("deadlines_no_annual_report", deadlines("no_annual_report"), "primary"),
    ("deadlines_forty_f", deadlines("forty_f_filer"), "primary"),
    ("deadlines_no_deciding_filing", deadlines("no_deciding_filing"), "primary"),
    ("search_clean", search("auditor"), "context"),
    (
        "search_failed",
        search("auditor", status="unavailable", kinds_not_looked_for=["reported_auditor_change"]),
        "primary",
    ),
    ("search_truncated", search("notice", truncated=True), "primary"),
    ("search_document_unavailable", search("going_concern", unavailable=1), "primary"),
    (
        "lookup",
        LookupValue(tool="classify_pathway", lookup="ipo_header", error="rate_limited"),
        "primary",
    ),
]


@pytest.mark.parametrize(("value", "lead"), [c[1:] for c in CASES], ids=[c[0] for c in CASES])
def test_each_v2_lead_mark_is_decided_by_the_value(value: FactValue, lead: str) -> None:
    assert expected_lead(value.type, value) == lead


def test_the_sample_set_holds_every_lead_mark_written_by_hand() -> None:
    leads = {fact.id: fact.lead for fact in load(sample()).facts}
    assert leads["issuer.incorporation"] == "primary"
    assert leads["route"] == "primary"
    assert leads["lookup.list_red_flags.form25.1"] == "primary"
    assert (leads[HIGH], leads[MEDIUM], leads[OLDER]) == ("primary", "secondary", "secondary")
    assert (leads["flags.window"], leads["flags.auditor_note"]) == ("secondary", "secondary")
    assert leads["flags.deadlines"] == "context"
    assert leads["search.notice"] == "context"


@pytest.mark.parametrize(
    ("fact_id", "wrong"),
    [
        ("issuer.incorporation", "secondary"),
        ("issuer.business_address", "context"),
        ("issuer.filer_forms", "secondary"),
        ("issuer.filer_category.non-accelerated-filer", "secondary"),
        ("route", "secondary"),
        ("lookup.list_red_flags.form25.1", "secondary"),
        (HIGH, "secondary"),
        (OLDER, "primary"),
        ("count.flags.window.all", "context"),
        ("count.flags.window.kind.late_filing_notice", "context"),
        ("count.flags.window.kind.exchange_deficiency_notice", "primary"),
        ("count.flags.before.all", "context"),
        ("count.flags.before.medium", "primary"),
        ("flags.deadlines", "primary"),
        ("search.auditor", "primary"),
        ("flags.window", "primary"),
        ("flags.auditor_note", "primary"),
    ],
)
def test_a_v2_fact_with_another_lead_mark_is_refused(fact_id: str, wrong: str) -> None:
    with pytest.raises(FactInvalid, match=LEAD_REFUSED):
        load(changed(fact_id, lead=wrong))
