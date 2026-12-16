"""The v2 rendering rules (D88, commit 5a): one rule for each field a v2 placeholder may name, held
equal to FIELDS_V2, v1's fields keeping v1's rules, and every rule run over every value of every
fact of the nine v2 sets. The four new rules by hand: a route in the approved pathway words, a list
of routes, a list of flag kinds each a term, and the calibrated phrase in straight double quotes.
An empty list is the one word "none"."""

from __future__ import annotations

from datetime import date
from typing import get_args

import pytest

from listinglens.core.errors import RenderRefused
from listinglens.memo import vocab_v2
from listinglens.memo.placeholders import FIELDS_V2
from listinglens.memo.render_model import Term, Text, Value
from listinglens.memo.render_page_head import joined
from listinglens.memo.render_page_words import PATHWAY_WORDS
from listinglens.memo.render_rules import RULES
from listinglens.memo.render_rules_v2 import NEW_RULES, RULES_V2, render_value_v2
from listinglens.memo.values_v2 import RouteValue, SearchValue
from tests import memo_render_v2_copy as copy
from tests.render_v2_support import LABELS, facts_v2

# The 47 rules of the v2 fields, typed again from the plan (section 3, as ruled).
EXPECTED = {
    "incorporation": {"place": "identity", "code": "identity"},
    "business_address": {"city": "identity", "place": "identity", "code": "identity"},
    "filer_forms": {"files_as": "term", "form_type": "identity", "filed": "date"},
    "filer_category": {"category": "identity"},
    "route": {
        "outcome": "term",
        "route": "words",
        "candidates": "word_list",
        "reason": "term",
        "settled_by": "term",
        "phrase": "quoted",
        "stage": "term",
        "stage_on": "date",
        "counterparty_cik": "identity",
    },
    "route_question": {"asked": "words", "relation": "term"},
    "lookup": {"lookup": "term", "error": "term"},
    "flag_window": {"first_day": "date", "last_day": "date"},
    "flag": {
        "flag": "term",
        "severity": "term",
        "on": "date",
        "form_type": "identity",
        "filed": "date",
        "period": "date",
        "report_filed": "date",
        "detail": "term",
        "item": "identity",
    },
    "deadlines": {"status": "term", "years_checked": "count", "stopped_by": "term"},
    "search": {
        "search": "term",
        "status": "term",
        "matched": "count",
        "read": "count",
        "limit_reached": "count",
        "not_in_record": "count",
        "unavailable": "count",
        "mentions": "count",
        "kinds_not_looked_for": "term_list",
    },
    "auditor_note": {"covers": "count"},
    "count": {"flag": "term"},
}
NOTICE_KINDS = ("exchange_deficiency_notice", "exchange_delisting_step")


def route_of(label: str) -> RouteValue:
    value = next(fact.value for fact in facts_v2(label).facts if fact.id == "route")
    assert isinstance(value, RouteValue)
    return value


def test_the_rules_are_total_over_the_v2_fields_and_v1s_fields_keep_v1s_rules() -> None:
    allowed = {f"{kind}.{field}" for kind, fields in FIELDS_V2.items() for field in fields}
    assert set(RULES_V2) == allowed
    assert {key: RULES_V2[key] for key in RULES} == RULES
    typed = {
        f"{kind}.{field}": rule for kind, rules in EXPECTED.items() for field, rule in rules.items()
    }
    assert typed == NEW_RULES and len(NEW_RULES) == 47


def test_the_pathway_words_cover_every_route() -> None:
    assert set(PATHWAY_WORDS) == set(get_args(vocab_v2.Route))


@pytest.mark.parametrize("label", LABELS)
def test_every_rule_writes_every_value_of_the_set_and_refuses_a_null(label: str) -> None:
    for fact in facts_v2(label).facts:
        for field in FIELDS_V2.get(fact.kind, ()):
            raw = getattr(fact.value, field, None)
            if raw is None:
                with pytest.raises(RenderRefused):
                    render_value_v2(fact.kind, field, raw)
                continue
            segments = render_value_v2(fact.kind, field, raw)
            assert segments and all(s.text and s.text.isascii() for s in segments), fact.id


def test_a_route_is_written_in_the_approved_pathway_words() -> None:
    assert render_value_v2("route", "route", "traditional_ipo") == (
        Value(text="traditional IPO", key="route.route"),
    )
    assert render_value_v2("route_question", "asked", "de_spac") == (
        Value(text="de-SPAC merger", key="route_question.asked"),
    )
    candidates = ("traditional_ipo", "direct_listing")
    assert render_value_v2("route", "candidates", candidates) == (
        Value(text="traditional IPO and direct listing", key="route.candidates"),
    )
    three = ("traditional_ipo", "spac_ipo", "direct_listing")
    assert render_value_v2("route", "candidates", three)[0].text == (
        "traditional IPO, SPAC IPO and direct listing"
    )


def test_an_empty_list_is_the_word_none() -> None:
    assert render_value_v2("route", "candidates", route_of("ge").candidates) == (
        Value(text=copy.NONE, key="route.candidates"),
    )
    search = next(f.value for f in facts_v2("agmh").facts if f.id == "search.notice")
    assert isinstance(search, SearchValue)
    raw = search.kinds_not_looked_for
    assert raw == ()
    assert render_value_v2("search", "kinds_not_looked_for", raw) == (
        Value(text="none", key="search.kinds_not_looked_for"),
    )


def test_a_list_of_kinds_is_each_kind_a_term_joined_as_the_dek_joins() -> None:
    key = "search.kinds_not_looked_for"
    two = render_value_v2("search", "kinds_not_looked_for", NOTICE_KINDS)
    assert two == (
        Term(text="exchange deficiency notice", member=NOTICE_KINDS[0], key=key),
        Text(text=" and "),
        Term(text="exchange delisting step", member=NOTICE_KINDS[1], key=key),
    )
    kinds = ("going_concern_doubt", *NOTICE_KINDS)
    three = render_value_v2("search", "kinds_not_looked_for", kinds)
    words = [kind.replace("_", " ") for kind in kinds]
    assert "".join(segment.text for segment in three) == joined(words)
    assert [s.kind for s in three] == ["term", "text", "term", "text", "term"]


def test_the_phrase_is_quoted_and_the_counterparty_is_its_cik_as_written() -> None:
    phrase = "this is an initial public offering"
    assert render_value_v2("route", "phrase", phrase) == (
        Value(text='"this is an initial public offering"', key="route.phrase"),
    )
    cik = route_of("lotus").counterparty_cik
    assert render_value_v2("route", "counterparty_cik", cik) == (
        Value(text="0001841024", key="route.counterparty_cik"),
    )


def test_the_v2_fields_with_v1s_rules_are_written_by_v1s_code() -> None:
    assert render_value_v2("filer_forms", "files_as", "foreign_issuer_forms") == (
        Term(
            text="foreign issuer forms", member="foreign_issuer_forms", key="filer_forms.files_as"
        ),
    )
    assert render_value_v2("flag", "on", date(2026, 5, 29)) == (
        Value(text="May 29, 2026", key="flag.on"),
    )
    assert render_value_v2("flag", "period", date(2025, 12, 31))[0].text == "December 31, 2025"
    assert render_value_v2("deadlines", "years_checked", 12345)[0].text == "12,345"
    assert render_value_v2("auditor_note", "covers", 6) == (
        Value(text="6", key="auditor_note.covers"),
    )
    assert render_value_v2("count", "flag", "late_filing_notice") == (
        Term(text="late filing notice", member="late_filing_notice", key="count.flag"),
    )
    assert render_value_v2("lookup", "error", "rate_limited") == (
        Term(text="rate limited", member="rate_limited", key="lookup.error"),
    )
    assert render_value_v2("flag", "item", "4.01") == (Value(text="4.01", key="flag.item"),)


def test_a_value_with_no_rule_no_word_or_the_wrong_shape_is_refused() -> None:
    for kind, field, raw in (
        ("flag", "window", "in"),
        ("flag", "letter", True),
        ("route", "settlement", "read"),
        ("route", "route", "uplisting"),
        ("route", "candidates", ("traditional_ipo", "uplisting")),
        ("route", "candidates", "traditional_ipo"),
        ("search", "kinds_not_looked_for", (1,)),
        ("route", "phrase", 1),
        ("route", "outcome", None),
    ):
        with pytest.raises(RenderRefused):
            render_value_v2(kind, field, raw)
