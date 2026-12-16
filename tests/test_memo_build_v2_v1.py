"""memo-facts-v1 stays as it was beside build_fact_set_v2 (D88, commit 3c): the v1 set built from
the four of the seven results is the one built from today's recorded four, the golden Xiao-I digest
included, and today's facts in a v2 set are v1's own facts in v1's order, less the older mark. The
older mark is set exactly when D49's test says a figure is from an earlier fiscal year: on Lotus's
and ATA's 2021 income from continuing operations, never on a cover-page figure, and on no other
figure of the nine."""

from __future__ import annotations

from functools import cache
from typing import get_args

import pytest

from listinglens.memo.build import build_fact_set, build_fact_set_v2
from listinglens.memo.canonical import canonical_json, fact_set_digest
from listinglens.memo.facts import Fact, FactSet
from listinglens.memo.values import FigureValue
from listinglens.memo.vocab import V1_KINDS, FactKind
from tests.memo_golden_table import DIGEST
from tests.memo_results import results_for
from tests.memo_results_v2 import COMPANIES, results_v2
from tests.tools_stack import CIKS

V1 = get_args(FactKind)[:V1_KINDS]
OLDER = {
    ("aacg", "fig.income_from_continuing_operations.2021-12-31"): "-5280357",
    ("lotus", "fig.income_from_continuing_operations.2021-12-31"): "-110531000",
}


@cache
def v2_set(label: str) -> FactSet:
    return build_fact_set_v2(results_v2(label)).facts


def v1_part(fact_set: FactSet) -> list[dict[str, object]]:
    """Each fact of a v1 kind but the counts of flags, in reading order, less its place and any
    older mark."""
    facts: list[Fact] = sorted(fact_set.facts, key=lambda fact: fact.order)
    shown = []
    for fact in facts:
        if fact.kind not in V1 or fact.id.startswith(("count.flags.", "count.context.")):
            continue
        data = fact.model_dump(mode="json", exclude={"order"})
        if isinstance(data["value"], dict):
            data["value"].pop("older", None)
        shown.append(data)
    return shown


@pytest.mark.parametrize("label", list(CIKS))
def test_the_v1_set_of_the_four_is_todays_v1_set(label: str) -> None:
    from_four = build_fact_set(results_v2(label).four()).facts
    today = build_fact_set(results_for(label)).facts
    assert canonical_json(from_four) == canonical_json(today)
    assert from_four.format == "memo-facts-v1" and not from_four.quotes


def test_the_golden_xiao_i_digest_holds_from_the_four() -> None:
    assert fact_set_digest(build_fact_set(results_v2("aixi").four()).facts) == DIGEST


@pytest.mark.parametrize("label", list(COMPANIES))
def test_todays_facts_in_a_v2_set_are_v1s_facts_in_v1s_order(label: str) -> None:
    v1 = build_fact_set(results_v2(label).four()).facts
    assert v1_part(v2_set(label)) == v1_part(v1)
    assert set(v1.citations) <= set(v2_set(label).citations)
    assert v2_set(label).format == "memo-facts-v2"


def test_the_older_mark_falls_on_the_two_2021_figures_and_no_other() -> None:
    marked = {
        (label, fact.id): fact.value.amount
        for label in COMPANIES
        for fact in v2_set(label).facts
        if isinstance(fact.value, FigureValue) and fact.value.older
    }
    assert marked == OLDER


@pytest.mark.parametrize(
    ("label", "fact_id"),
    [
        ("trans_american", "fig.public_float.2024-06-30"),
        ("coinbase", "fig.public_float.2025-06-30"),
    ],
)
def test_a_public_float_184_days_behind_its_year_is_not_marked(label: str, fact_id: str) -> None:
    (fact,) = [fact for fact in v2_set(label).facts if fact.id == fact_id]
    assert isinstance(fact.value, FigureValue) and fact.value.older is None
    assert "older" not in fact.value.model_dump()


def test_a_cover_page_concept_is_never_marked() -> None:
    covers = [
        fact.value
        for label in COMPANIES
        for fact in v2_set(label).facts
        if isinstance(fact.value, FigureValue)
        and fact.value.concept in ("public_float", "shares_outstanding")
    ]
    assert len(covers) == 10
    assert all(value.older is None for value in covers)


def test_a_v1_set_holds_no_older_mark() -> None:
    for label in COMPANIES:
        v1 = build_fact_set(results_v2(label).four()).facts
        figures = [f.value for f in v1.facts if isinstance(f.value, FigureValue)]
        assert all(value.older is None for value in figures), label
