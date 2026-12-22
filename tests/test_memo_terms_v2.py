"""The v2 term definitions (D88, ruling 20, the 67 approved in commit 5b's build instruction, and
D96's three): each equal to its independent copy, total over every member a v2 term can show with
no other, each the tool's own words where it is tagged so, and the AGM Group page's Terms in
reading order."""

from __future__ import annotations

import html
import re
from typing import Final, get_args

import pytest

from listinglens.memo import vocab_v2 as v
from listinglens.memo.render_page_words import DEFINITIONS
from listinglens.memo.render_rules_v2 import NEW_RULES, RULES_V2
from listinglens.memo.render_terms_flags import FLAG_FIELDS
from listinglens.memo.render_terms_v2 import DEFINITIONS_V2
from listinglens.tools import flags_text, models_structure, notices_text, route_text
from tests import memo_terms_flags_copy as flags_copy
from tests import memo_terms_v2_copy as own_copy
from tests.test_memo_page_v2 import agmh_page

TEXTS: Final = {**own_copy.TEXTS, **flags_copy.TEXTS}
KEYS: Final = {**own_copy.KEYS, **flags_copy.KEYS}
LENGTHS: Final = {**own_copy.LENGTHS, **flags_copy.LENGTHS}
REUSED: Final = {**own_copy.REUSED, **flags_copy.REUSED}
ADAPTED: Final = own_copy.ADAPTED | flags_copy.ADAPTED
TOOL: Final = {
    "models_structure.FILES_AS": models_structure.FILES_AS,
    "route_text.OUTCOME": route_text.OUTCOME,
    "route_text.WHY": route_text.WHY,
    "route_text.STAGE_NAME": route_text.STAGE_NAME,
    "route_text.STAGE": route_text.STAGE,
    "flags_text.FLAG_KIND": flags_text.FLAG_KIND,
    "flags_text.DETAIL": flags_text.DETAIL,
    "flags_text.STATUS": flags_text.STATUS,
    "flags_text.STOPPED_BY": flags_text.STOPPED_BY,
    "flags_text.NOTICE_SEARCH": flags_text.NOTICE_SEARCH,
    "flags_text.AUDITOR_SEARCH": flags_text.AUDITOR_SEARCH,
    "flags_text.GOING_CONCERN_SEARCH": flags_text.GOING_CONCERN_SEARCH,
    "notices_text.SEARCH_STATUS": notices_text.SEARCH_STATUS,
}
# Where a piece of the tool's text ends inside a sentence: record_silent leaves out the tool's
# parenthesis after these words.
CUTS: Final = {61: "after that deadline"}
TERM_FIELDS_V2: Final = {
    "filer_forms.files_as": v.FilesAs,
    "route.outcome": v.Outcome,
    "route.reason": v.Reason,
    "route.settled_by": v.SettledBy,
    "route.stage": v.Stage,
    "route_question.relation": v.Relation,
    "lookup.lookup": v.LookupName,
    "lookup.error": v.LookupReason,
    "flag.flag": v.FlagKind,
    "flag.severity": v.Severity,
    "flag.detail": v.Detail,
    "deadlines.status": v.DeadlineStatus,
    "deadlines.stopped_by": v.StopKind,
    "search.search": v.SearchName,
    "search.status": v.SearchStatus,
    "search.kinds_not_looked_for": v.FlagKind,
    "count.flag": v.FlagKind,
}
AGMH_TERMS: Final = (
    "foreign issuer forms",
    "phrase",
    "listed",
    "same",
    "exchange deficiency notice",
    "missed annual report",
    "exchange delisting step",
    "late filing notice",
    "reported auditor change",
    "going concern doubt",
    "computed",
    "clear",
    "deficient",
    "cannot determine",
)


def _keys(number: int) -> list[tuple[str, str]]:
    key, member = KEYS[number]
    fields = FLAG_FIELDS if key == "flag.flag" else (key,)
    return [(field, member) for field in fields]


def test_the_definitions_are_total_over_every_member_a_v2_term_can_show_and_hold_no_other() -> None:
    terms = {key for key, rule in NEW_RULES.items() if rule in ("term", "term_list")}
    assert terms == set(TERM_FIELDS_V2)
    pairs = {(key, member) for key, lit in TERM_FIELDS_V2.items() for member in get_args(lit)}
    assert set(DEFINITIONS_V2) == pairs and len(pairs) == 94
    assert not set(DEFINITIONS_V2) & set(DEFINITIONS)
    v1_terms = {key for key, rule in RULES_V2.items() if rule == "term"} - terms
    assert v1_terms == {key for key, _ in DEFINITIONS}
    assert sorted(TEXTS) == list(range(1, 71))


def test_each_definition_is_its_approved_text_typed_fresh() -> None:
    expected = {key: TEXTS[number] for number in TEXTS for key in _keys(number)}
    assert expected == DEFINITIONS_V2


def test_each_text_is_ascii_with_a_final_period_no_semicolon_no_em_dash_and_its_length() -> None:
    for number, text in TEXTS.items():
        assert text.isascii() and text.endswith("."), number
        assert chr(0x3B) not in text and chr(0x2014) not in text, number
        assert len(text) == LENGTHS[number], number
    assert len({text for text in DEFINITIONS_V2.values()}) == 70


def _sentences(number: int) -> list[str]:
    """The shipped text after its context, cut into its sentences, and at a cut the tool's text
    has."""
    body = DEFINITIONS_V2[_keys(number)[0]].split(": ", 1)[1]
    sentences = re.split(r"(?<=\.) (?=[A-Z])", body)
    cut = CUTS.get(number)
    if cut is None:
        return sentences
    first, rest = sentences[0].split(cut, 1)
    return [first + cut, rest, *sentences[1:]]


@pytest.mark.parametrize("number", sorted(REUSED))
def test_each_reused_text_is_the_tools_own_words_after_its_context(number: int) -> None:
    names = REUSED[number]
    pieces = _sentences(number)
    constants = names if len(names) == len(pieces) else names * len(pieces)
    for name, piece in zip(constants, pieces, strict=True):
        core = piece.lstrip(", ").removesuffix(".")
        if number in ADAPTED:
            assert "the day of this memo" in DEFINITIONS_V2[_keys(number)[0]]
            core = core.replace("the day of this memo", "the cutoff")
        tool = TOOL[name]
        assert core in tool or core[0].upper() + core[1:] in tool, (number, core)


def test_no_definition_says_the_cutoff_which_the_page_never_defines() -> None:
    assert not [text for text in DEFINITIONS_V2.values() if "cutoff" in text]
    assert {1, 57, 61} == ADAPTED
    assert len(REUSED) == 38 and len(TEXTS) - len(REUSED) == 32


def test_a_flag_kinds_one_text_serves_its_three_fields() -> None:
    for kind in get_args(v.FlagKind):
        texts = {DEFINITIONS_V2[(field, kind)] for field in FLAG_FIELDS}
        assert len(texts) == 1, kind


def test_the_agmh_pages_terms_are_its_words_in_order_of_first_appearance_each_shown_once() -> None:
    page = agmh_page()
    words = re.findall(r'<dt><span class="term">([^<]*)</span></dt>', page)
    assert tuple(words) == AGMH_TERMS
    definitions = [html.unescape(text) for text in re.findall(r"<dd>([^<]*)</dd>", page)]
    assert len(definitions) == len(set(definitions)) == 15
    for number in (37 + 5, 40, 43, 44, 45, 47, 56):
        assert definitions.count(TEXTS[number]) == 1, number
