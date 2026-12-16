"""The hand-built v2 AGM Group draft (D88, commit 4): it passes the v2 checker over the real view,
references every primary fact the view marks, and its references are pinned section by section,
so commit 6's command tests replay a draft whose every fact is known. Nothing here calls a model."""

from __future__ import annotations

from listinglens.memo import rules_text as rt
from listinglens.memo.checker import check_narrative
from listinglens.memo.narrative_v2 import SECTIONS_V2, NarrativeV2
from listinglens.memo.placeholders import parse_text
from listinglens.memo.rules_accusation import ACCUSATION_PHRASES
from tests.memo_v2_draft import (
    MISSED,
    NOTICES,
    STEPS,
    agmh_draft,
    agmh_sections,
    agmh_view,
    narrative_v2_of,
)

PRIMARY = (
    "issuer.incorporation",
    "issuer.business_address",
    "issuer.filer_forms",
    "issuer.filer_category.non-accelerated-filer",
    "route",
    "flag.exchange_deficiency_notice.2026-10-13.0001185185-26-004716",
    "flag.missed_annual_report.2026-05-29.0001213900-25-042324",
    "flag.exchange_deficiency_notice.2026-05-26.0001185185-26-002113",
    "flag.exchange_delisting_step.2025-06-09.0001213900-25-052376",
    "flag.exchange_delisting_step.2025-04-04.0001213900-25-029052",
    "flag.exchange_deficiency_notice.2025-03-19.0001213900-25-025133",
    "flag.exchange_deficiency_notice.2024-07-19.0001213900-24-063028",
    "flag.missed_annual_report.2024-05-29.0001213900-23-085777",
    "flag.exchange_deficiency_notice.2024-05-24.0001213900-24-046674",
    "count.flags.window.all",
    "count.flags.window.kind.late_filing_notice",
    "count.flags.window.kind.reported_auditor_change",
    "count.flags.before.all",
    "tier.capital.reported_financials",
    "tier.capital.financial_caveat",
    "find.nasdaq-5550b1-c-equity",
    "find.nasdaq-5550b3-c-net-income-latest",
    "count.tier.capital.findings_breached",
)
REFERENCED = {
    "company": {
        "issuer.incorporation",
        "issuer.business_address",
        "issuer.filer_forms",
        "issuer.filer_category.non-accelerated-filer",
    },
    "route": {"route", "route.question"},
    "red_flags": {
        "flags.window",
        "count.flags.window.all",
        *NOTICES,
        *MISSED,
        *STEPS,
        "count.flags.window.kind.late_filing_notice",
        "count.flags.window.kind.reported_auditor_change",
        "count.flags.before.all",
        "flags.deadlines",
        "search.notice",
        "flags.auditor_note",
    },
    "reported_financials": {"tier.capital.reported_financials", "tier.capital.financial_caveat"},
    "findings": {
        "find.nasdaq-5550b1-c-equity",
        "find.nasdaq-5550b3-c-net-income-latest",
        "count.tier.capital.findings_breached",
    },
    "standards": {"count.tier.capital.standards_true", "count.tier.capital.standards_unknown"},
    "not_measured": {"count.tier.capital.rules_not_measured"},
    "exchange_status": {"nasdaq.agmh"},
    "filings": {"count.filings.returned", "filing.0001185185-26-005172"},
    "verdict": {"tier.capital.verdict", "tier.capital.verdict_caveat"},
}
CLAIMS = (4, 2, 10, 2, 3, 1, 1, 1, 1, 1)


def test_the_draft_passes_the_v2_checker_over_the_real_view() -> None:
    assert check_narrative(agmh_draft(), agmh_view()) == ()


def test_the_view_marks_the_23_primary_facts_and_the_draft_references_each() -> None:
    view = agmh_view()
    assert view.primary == PRIMARY
    referenced = {ref for _, _, claim in agmh_draft().claims() for ref in claim.refs}
    assert set(PRIMARY) <= referenced


def test_the_draft_references_36_facts_pinned_section_by_section() -> None:
    found: dict[str, set[str]] = {name: set() for name in SECTIONS_V2}
    for section, _, claim in agmh_draft().claims():
        found[section].update(claim.refs)
    assert found == REFERENCED
    assert len(set().union(*REFERENCED.values())) == 36
    sections = agmh_sections()
    assert tuple(len(sections[name]) for name in SECTIONS_V2) == CLAIMS
    assert sum(CLAIMS) == len(agmh_draft().claims()) == 26


def test_leaving_out_a_primary_fact_is_found_in_its_own_section() -> None:
    sections = agmh_sections()
    sections["company"] = sections["company"][1:]
    findings = check_narrative(narrative_v2_of(sections), agmh_view())
    assert [(f.rule, f.section, f.fact_id) for f in findings] == [
        ("primary_fact_unreferenced", "company", "issuer.incorporation")
    ]


def test_the_draft_is_plain_holds_no_listed_word_and_has_one_inference() -> None:
    claims = [claim for _, _, claim in agmh_draft().claims()]
    assert all(claim.text.isascii() for claim in claims)
    prose = [parse_text(claim.text).prose for claim in claims]
    assert [text for text in prose if rt.phrases_in(text, ACCUSATION_PHRASES)] == []
    assert [claim.kind for claim in claims].count("inference") == 1
    assert sum(len(text) for text in prose) == 1_603


def test_the_draft_round_trips_through_json_for_the_command_tests() -> None:
    draft = agmh_draft()
    assert NarrativeV2.model_validate_json(draft.model_dump_json()) == draft
