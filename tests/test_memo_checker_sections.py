"""The empty-section rule of a v2 draft (D90): a section that holds facts of its own, by the kinds
and counts of the v2 section table, needs at least one claim, since the page leaves out a section
with none. A fact of kind company may go in any section, so it never counts. The rule fires once
per section, after the primary facts no claim references, with one fixed message typed fresh here,
and a v1 draft is checked by v1's 24 rules as before."""

from __future__ import annotations

import pytest

from listinglens.memo.checker import CheckFinding, check_narrative
from listinglens.memo.checker_rules import RULE_ORDER, RULE_ORDER_V2, message_of
from listinglens.memo.layouts import V1, V2
from listinglens.memo.narrative import Section
from listinglens.memo.narrative_v2 import SECTIONS_V2
from listinglens.memo.prompt import retry_turn
from listinglens.memo.view import WriterView
from tests.memo_drafts import aixi_view, passing_draft
from tests.memo_v2_draft import agmh_draft, agmh_sections, agmh_view, fact
from tests.memo_v2_draft import narrative_v2_of as v2_of
from tests.test_scripts_draft_memos import VIEWS

RULE = "section_without_claim"
MESSAGE = "A section has facts of its own but no claim. Write at least one claim in it."
LINE = (
    "Section verdict: A section has facts of its own but no claim. Write at least one claim in it."
)
NO_EXCHANGE_FACT = ("ge.one", "luckin.one", "trans_american.one", "trans_american.three")


def view_of(kinds: dict[str, str]) -> WriterView:
    """A view of the given facts, none of them primary."""
    return WriterView(text="", kinds=kinds, primary=(), carried={})


def empty_sections(narrative_view: WriterView) -> list[str | None]:
    """The sections the rule finds on a v2 draft with no claim at all."""
    found = check_narrative(v2_of({}), narrative_view)
    return [f.section for f in found if f.rule == RULE]


def test_the_rule_is_v2s_right_after_the_primary_fact_rule_with_its_ruled_message() -> None:
    assert RULE in V2.rules and RULE not in V1.rules and RULE not in RULE_ORDER
    assert RULE_ORDER_V2.index(RULE) == RULE_ORDER_V2.index("primary_fact_unreferenced") + 1
    assert len(RULE_ORDER_V2) == 27 and len(RULE_ORDER) == 24
    assert message_of(RULE) == MESSAGE and len(MESSAGE) == 76
    finding = CheckFinding(rule=RULE, section="verdict", claim_index=None)
    assert finding.line() == LINE and LINE in retry_turn((finding,)).split("\n")


def test_the_hand_built_draft_has_a_claim_in_every_section_and_passes() -> None:
    assert check_narrative(agmh_draft(), agmh_view()) == ()
    assert all(agmh_sections()[name] for name in SECTIONS_V2)


def test_a_draft_with_no_verdict_claim_is_found_once_in_verdict() -> None:
    sections = agmh_sections()
    sections["verdict"] = []
    found = check_narrative(v2_of(sections), agmh_view())
    assert [(f.rule, f.section, f.claim_index, f.fact_id) for f in found] == [
        (RULE, "verdict", None, None)
    ]
    assert [f.line() for f in found] == [LINE]


@pytest.mark.parametrize("section", SECTIONS_V2)
def test_each_section_left_empty_is_found_after_its_primary_facts(section: str) -> None:
    sections = agmh_sections()
    sections[section] = []
    found = check_narrative(v2_of(sections), agmh_view())
    rules = [f.rule for f in found]
    assert [f.section for f in found if f.rule == RULE] == [section]
    assert rules[-1] == RULE and set(rules[:-1]) <= {"primary_fact_unreferenced"}


def test_every_section_of_the_eleven_views_holds_facts_but_exchange_status_in_four() -> None:
    assert len(VIEWS) == 11
    for name, view in VIEWS.items():
        expected = [
            s for s in SECTIONS_V2 if not (name in NO_EXCHANGE_FACT and s == "exchange_status")
        ]
        assert empty_sections(view) == expected, name


def test_a_fact_of_kind_company_never_makes_a_section_hold_facts_of_its_own() -> None:
    assert empty_sections(view_of({"company.name": "company"})) == []
    assert empty_sections(view_of({"company.name": "company", "verdict": "verdict"})) == ["verdict"]


def test_a_count_of_gaps_belongs_to_both_of_its_sections_and_each_needs_a_claim() -> None:
    view = view_of({"count.gaps": "count"})
    assert empty_sections(view) == ["reported_financials", "not_measured"]
    written = v2_of({"reported_financials": [fact("Some figures are missing.", "count.gaps")]})
    found = [(f.rule, f.section) for f in check_narrative(written, view)]
    assert found == [(RULE, "not_measured")]


def test_a_count_of_flags_belongs_only_to_red_flags() -> None:
    assert empty_sections(view_of({"count.flags.window.all": "count"})) == ["red_flags"]
    assert empty_sections(view_of({"count.filings.all": "count"})) == ["filings"]


def test_a_v1_draft_with_no_verdict_claim_is_not_found_by_any_rule() -> None:
    draft = passing_draft().model_copy(update={"verdict": Section(claims=())})
    assert check_narrative(passing_draft(), aixi_view()) == ()
    assert check_narrative(draft, aixi_view()) == ()
