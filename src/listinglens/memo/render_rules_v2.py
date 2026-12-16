from __future__ import annotations

from typing import Final, Literal

from listinglens.core.errors import RenderRefused
from listinglens.memo.render_fmt import term_text
from listinglens.memo.render_model import Segment, Term, Text, Value
from listinglens.memo.render_page_head import joined
from listinglens.memo.render_page_words import PATHWAY_WORDS
from listinglens.memo.render_rules import RULES, Rule, render_rule
from listinglens.memo.render_words_v2 import EMPTY_LIST

# One rule for each field a placeholder of a v2 draft may name (D88, the commit 5 rulings 2 and
# 3d). A test holds the keys equal to placeholders.FIELDS_V2. v1's fields keep v1's rules, and a
# v2 field with one of v1's rules is written by v1's own code. Four rules are new: a route through
# the approved pathway words, a list of routes so worded, a list of members each marked as a term,
# and the calibrated phrase between straight double quotes. A list is joined as the tickers of the
# dek are, and an empty list is the one word "none".
NewRule = Literal["words", "word_list", "term_list", "quoted"]
RuleV2 = Rule | NewRule
NEW_RULES: Final[dict[str, RuleV2]] = {
    "incorporation.place": "identity",
    "incorporation.code": "identity",
    "business_address.city": "identity",
    "business_address.place": "identity",
    "business_address.code": "identity",
    "filer_forms.files_as": "term",
    "filer_forms.form_type": "identity",
    "filer_forms.filed": "date",
    "filer_category.category": "identity",
    "route.outcome": "term",
    "route.route": "words",
    "route.candidates": "word_list",
    "route.reason": "term",
    "route.settled_by": "term",
    "route.phrase": "quoted",
    "route.stage": "term",
    "route.stage_on": "date",
    "route.counterparty_cik": "identity",
    "route_question.asked": "words",
    "route_question.relation": "term",
    "lookup.lookup": "term",
    "lookup.error": "term",
    "flag_window.first_day": "date",
    "flag_window.last_day": "date",
    "flag.flag": "term",
    "flag.severity": "term",
    "flag.on": "date",
    "flag.form_type": "identity",
    "flag.filed": "date",
    "flag.period": "date",
    "flag.report_filed": "date",
    "flag.detail": "term",
    "flag.item": "identity",
    "deadlines.status": "term",
    "deadlines.years_checked": "count",
    "deadlines.stopped_by": "term",
    "search.search": "term",
    "search.status": "term",
    "search.matched": "count",
    "search.read": "count",
    "search.limit_reached": "count",
    "search.not_in_record": "count",
    "search.unavailable": "count",
    "search.mentions": "count",
    "search.kinds_not_looked_for": "term_list",
    "auditor_note.covers": "count",
    "count.flag": "term",
}
RULES_V2: Final[dict[str, RuleV2]] = {**RULES, **NEW_RULES}


def _word(key: str, member: object) -> str:
    word = PATHWAY_WORDS.get(member) if isinstance(member, str) else None
    if word is None:
        raise RenderRefused(key, "a member of the vocabulary with no word")
    return word


def _members(key: str, raw: object) -> list[str]:
    if not isinstance(raw, tuple):
        raise RenderRefused(key, "a value of the wrong kind")
    members = [member for member in raw if isinstance(member, str)]
    if len(members) != len(raw):
        raise RenderRefused(key, "a value of the wrong kind")
    return members


def _terms(key: str, members: list[str]) -> tuple[Segment, ...]:
    """Each member a term, joined as joined() joins words: a comma and a space, and " and "
    before the last."""
    segments: list[Segment] = []
    for place, member in enumerate(members):
        if place:
            segments.append(Text(text=" and " if place == len(members) - 1 else ", "))
        segments.append(Term(text=term_text(member), member=member, key=key))
    return tuple(segments)


def render_value_v2(kind: str, field: str, raw: object) -> tuple[Segment, ...]:
    """The segments for one value of one field of one kind of fact of a v2 set, or
    RenderRefused."""
    key = f"{kind}.{field}"
    rule = RULES_V2.get(key)
    if rule is None:
        raise RenderRefused(key, "a field with no rendering rule")
    if raw is None:
        raise RenderRefused(key, "a field with no value")
    if rule == "words":
        return (Value(text=_word(key, raw), key=key),)
    if rule == "quoted":
        if not isinstance(raw, str):
            raise RenderRefused(key, "a value of the wrong kind")
        return (Value(text=f'"{raw}"', key=key),)
    if rule == "word_list" or rule == "term_list":
        members = _members(key, raw)
        if not members:
            return (Value(text=EMPTY_LIST, key=key),)
        if rule == "term_list":
            return _terms(key, members)
        return (Value(text=joined([_word(key, member) for member in members]), key=key),)
    return (render_rule(rule, key, raw),)
