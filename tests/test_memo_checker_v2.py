"""The one checker with a layout per format (D88, ruling 3, commit 4): v1's layout is v1's own
objects and its 24 rules, v2's has 27 with the older-figure rule, the accusation rule and the
empty-section rule of D90 in their ruled places, a draft is read under its own model's layout, and
a draft that fails validation is reported under the layout its caller names (ruling 8)."""

from __future__ import annotations

import json
from typing import get_args

import pytest
from pydantic import ValidationError

from listinglens.memo import narrative as n
from listinglens.memo import narrative_v2 as v2
from listinglens.memo import placeholders as ph
from listinglens.memo.checker import CheckFinding, check_narrative, findings_from_validation
from listinglens.memo.checker_rules import (
    MESSAGES,
    MESSAGES_V2,
    RULE_ORDER,
    RULE_ORDER_V2,
    CheckRule,
    CheckRuleV2,
    message_of,
)
from listinglens.memo.layouts import V1, V2, layout_of
from listinglens.memo.narrative_v2 import NarrativeV2
from listinglens.memo.rules_accusation import ACCUSATION_PHRASES
from tests.memo_drafts import passing_draft
from tests.memo_v2_draft import CATEGORY, LATE, agmh_draft, agmh_sections, agmh_view, fact
from tests.memo_v2_draft import narrative_v2_of as v2_of

OLDER_MESSAGE = "A claim places an older figure's amount without its period. Place its period too."
ACCUSATION_MESSAGE = "The text accuses someone of wrongdoing. Describe what the filings report."
SECTION_MESSAGE = "A section has facts of its own but no claim. Write at least one claim in it."


def rules_in(section: str, claim_text: str, *refs: str) -> list[str]:
    """The rules a claim added to the AGM Group draft fires, in the order they are reported."""
    sections = agmh_sections()
    sections[section] = [*sections[section], fact(claim_text, *refs)]
    return [f.rule for f in check_narrative(v2_of(sections), agmh_view())]


def test_v1s_layout_is_made_of_v1s_own_objects() -> None:
    assert V1.format == "memo-facts-v1"
    assert V1.sections is n.SECTIONS and V1.section_kinds is n.SECTION_KINDS
    assert V1.sections_of_count is n.sections_of_count
    assert V1.rules is RULE_ORDER and V1.fields is ph.FIELDS and V1.accusations == ()
    for kind, fact_id, section in (
        ("finding", "find.x", "findings"),
        ("count", "count.tier.global.findings_breached", "findings"),
        ("count", "count.tier.global.findings_clear", None),
        ("financial_caveat", "tier.global.financial_caveat", "reported_financials"),
        ("company", "company.name", None),
    ):
        assert V1.primary_section(kind, fact_id) == section


def test_v2s_layout_is_the_v2_tables() -> None:
    assert V2.format == "memo-facts-v2"
    assert V2.sections is v2.SECTIONS_V2 and V2.section_kinds is v2.SECTION_KINDS_V2
    assert V2.sections_of_count is v2.sections_of_count_v2
    assert V2.primary_section is v2.primary_section_v2
    assert V2.rules is RULE_ORDER_V2 and V2.fields is ph.FIELDS_V2
    assert V2.accusations is ACCUSATION_PHRASES


def test_a_draft_is_read_under_its_own_models_layout() -> None:
    assert layout_of(passing_draft()) is V1 and layout_of(agmh_draft()) is V2


def test_v1s_rules_are_its_24_and_v2s_are_27_with_the_three_in_their_ruled_places() -> None:
    assert len(RULE_ORDER) == len(MESSAGES) == len(get_args(CheckRule)) == 24
    assert set(get_args(CheckRuleV2)) == {
        "older_figure_without_period",
        "accusation_phrase",
        "section_without_claim",
    }
    expected = (
        *RULE_ORDER[:5],
        "older_figure_without_period",
        *RULE_ORDER[5:13],
        "accusation_phrase",
        *RULE_ORDER[13:16],
        "section_without_claim",
        *RULE_ORDER[16:],
    )
    assert expected == RULE_ORDER_V2
    assert RULE_ORDER_V2.index("older_figure_without_period") == 5
    assert RULE_ORDER_V2[4] == "field_not_carried"
    assert RULE_ORDER_V2[13:15] == ("prediction_phrase", "accusation_phrase")
    assert RULE_ORDER_V2[17:19] == ("primary_fact_unreferenced", "section_without_claim")
    assert len(RULE_ORDER_V2) == len(set(RULE_ORDER_V2)) == 27


def test_the_three_messages_are_the_ruled_words() -> None:
    assert MESSAGES_V2 == {
        "older_figure_without_period": OLDER_MESSAGE,
        "accusation_phrase": ACCUSATION_MESSAGE,
        "section_without_claim": SECTION_MESSAGE,
    }
    assert (len(OLDER_MESSAGE), len(ACCUSATION_MESSAGE), len(SECTION_MESSAGE)) == (81, 73, 76)
    assert all(message_of(rule) == MESSAGES[rule] for rule in RULE_ORDER)
    assert len({message_of(rule) for rule in RULE_ORDER_V2}) == 27


@pytest.mark.parametrize("rule", get_args(CheckRuleV2))
def test_a_retry_line_of_a_v2_rule_holds_nothing_but_fixed_words_and_a_place(
    rule: CheckRuleV2,
) -> None:
    line = CheckFinding(rule=rule, section="red_flags", claim_index=2).line()
    assert line == "Section red_flags, claim 3: " + MESSAGES_V2[rule]
    assert line.isascii()


def test_a_v2_fact_belongs_only_in_its_own_sections() -> None:
    assert rules_in("red_flags", "The record names the place.", "issuer.incorporation") == [
        "ref_not_for_section"
    ]
    assert rules_in("findings", "Flags were counted.", "count.flags.before.all") == [
        "ref_not_for_section"
    ]
    assert rules_in("route", "The company is {company.name:text}.", "company.name") == []
    assert rules_in("red_flags", "The company is {company.name:text}.", "company.name") == []


def test_v2_fields_are_its_own_and_v1s_never_name_a_flag() -> None:
    assert rules_in("red_flags", f"The kind is {{{LATE}:flag}}.", LATE) == []
    window = "flag.exchange_deficiency_notice.2026-10-13.0001185185-26-004716"
    assert rules_in("red_flags", f"It is {{{window}:window}}.", window) == ["field_not_allowed"]
    assert rules_in("company", f"It is {{{CATEGORY}:as_of}}.", CATEGORY) == ["field_not_allowed"]
    assert ph.FIELDS["count"] == ("count", "form_type")
    assert ph.FIELDS_V2["count"] == ("count", "form_type", "flag")


def test_a_v2_primary_fact_left_out_is_reported_in_its_own_section() -> None:
    sections = agmh_sections()
    sections["red_flags"] = sections["red_flags"][1:]  # the window and its count of all flags
    findings = check_narrative(v2_of(sections), agmh_view())
    assert [(f.rule, f.section, f.fact_id) for f in findings] == [
        ("primary_fact_unreferenced", "red_flags", "count.flags.window.all")
    ]


def test_a_v2_draft_that_fails_validation_keeps_the_section_of_each_error() -> None:
    """Ruling 8: a claim with no refs in company is reported under V2 with its section, and the
    same error read with v1's sections would lose it."""
    data: dict[str, object] = {name: {"claims": []} for name in v2.SECTIONS_V2}
    data["company"] = {"claims": [{"kind": "fact", "text": "A place.", "refs": [], "basis": []}]}
    with pytest.raises(ValidationError) as caught:
        NarrativeV2.model_validate_json(json.dumps(data))
    found = findings_from_validation(caught.value, layout=V2)
    assert [(f.rule, f.section, f.claim_index) for f in found] == [
        ("claim_without_reference", "company", 0)
    ]
    lost = findings_from_validation(caught.value, layout=V1)
    assert [(f.rule, f.section, f.claim_index) for f in lost] == [
        ("claim_without_reference", None, 0)
    ]
