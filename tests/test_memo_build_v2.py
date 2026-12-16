"""build_fact_set_v2 over the nine companies at 2026-10-31 (D88, commit 3c), held to the hand
oracles: every company fact, the route and its question and the filings the route cites, every
flag by id with its window mark and severity in reading order, the counts, the deadlines and the
filing they stop at, the three searches, the auditor note, the quote table's keys and the primary
facts of each new section. The reading order puts the company, the route and the red flags first,
each in its ruled order."""

from __future__ import annotations

from functools import cache

import pytest

from listinglens.memo.build import build_fact_set_v2
from listinglens.memo.citations import SecRecordCite
from listinglens.memo.facts import Fact, FactSet
from listinglens.memo.values import CountValue
from listinglens.memo.values_v2 import FlagValue
from tests.memo_results_v2 import COMPANIES, results_v2
from tests.memo_v2_oracles_one import AACG, AGMH, AIXI, Oracle
from tests.memo_v2_oracles_three import COINBASE, GE, LOTUS
from tests.memo_v2_oracles_two import CREDIT_SUISSE, LUCKIN, TRANS_AMERICAN

ORACLES: dict[str, Oracle] = {
    "agmh": AGMH,
    "aacg": AACG,
    "aixi": AIXI,
    "trans_american": TRANS_AMERICAN,
    "credit_suisse": CREDIT_SUISSE,
    "luckin": LUCKIN,
    "ge": GE,
    "lotus": LOTUS,
    "coinbase": COINBASE,
}
COMPANY_KINDS = ("incorporation", "business_address", "filer_forms", "filer_category")
ROUTE_KINDS = ("route", "route_question")
FLAG_KINDS = ("flag_window", "flag", "deadlines", "search", "auditor_note")
CONTEXT = (
    "officer_change",
    "amended_periodic_report",
    "comment_letter",
    "comment_response",
    "listing_notice_matched",
    "exchange_notice_matched",
    "regained_compliance",
    "going_concern_alleviated",
)


@cache
def built(label: str) -> FactSet:
    return build_fact_set_v2(results_v2(label)).facts


def ordered(label: str) -> list[Fact]:
    return sorted(built(label).facts, key=lambda fact: fact.order)


def shown(fact: Fact) -> tuple[object, ...]:
    """A value as the oracles write it: its fields in order, as JSON, less its type."""
    data = fact.value.model_dump(mode="json")
    data.pop("type")
    return tuple(tuple(item) if isinstance(item, list) else item for item in data.values())


def rows(label: str, fact: Fact) -> list[str]:
    table = built(label).citations
    return sorted(
        cite.accession_no
        for cite in (table[key] for key in fact.citations)
        if isinstance(cite, SecRecordCite) and cite.accession_no is not None
    )


def section(fact: Fact) -> str | None:
    """The new section a fact belongs to, or None for today's facts."""
    if fact.kind in COMPANY_KINDS:
        return "company"
    if fact.kind in ROUTE_KINDS or fact.id.startswith("lookup.classify_pathway."):
        return "route"
    counted = isinstance(fact.value, CountValue) and fact.id.startswith(
        ("count.flags.", "count.context.")
    )
    if fact.kind in FLAG_KINDS or counted or fact.id.startswith("lookup.list_red_flags."):
        return "red_flags"
    return None


def by_id(label: str) -> dict[str, Fact]:
    return {fact.id: fact for fact in built(label).facts}


@pytest.fixture(params=list(COMPANIES))
def label(request: pytest.FixtureRequest) -> str:
    chosen: str = request.param
    return chosen


def test_the_company_facts_are_the_oracles_and_each_is_primary(label: str) -> None:
    facts = [fact for fact in ordered(label) if fact.kind in COMPANY_KINDS]
    assert {fact.id: shown(fact) for fact in facts} == ORACLES[label].company
    assert [fact.id for fact in facts] == list(ORACLES[label].company)
    assert {fact.lead for fact in facts} == {"primary"}


def test_the_route_its_question_and_the_filings_the_route_cites(label: str) -> None:
    oracle, facts = ORACLES[label], by_id(label)
    route, question = facts["route"], facts["route.question"]
    assert shown(route) == oracle.route
    assert shown(question) == oracle.question
    assert sorted(set(rows(label, route))) == list(oracle.route_cites)
    assert question.citations == route.citations and question.rests_on == ("route",)


def test_every_flag_by_id_window_and_severity_in_reading_order(label: str) -> None:
    flags = [fact for fact in ordered(label) if isinstance(fact.value, FlagValue)]
    found = tuple(
        (fact.id, fact.value.window, fact.value.severity)
        for fact in flags
        if isinstance(fact.value, FlagValue)
    )
    assert found == ORACLES[label].flags


def test_the_counts_the_deadlines_the_searches_and_the_note(label: str) -> None:
    oracle, facts = ORACLES[label], by_id(label)
    counts = {
        fact.value.name: fact.value.count
        for fact in facts.values()
        if isinstance(fact.value, CountValue) and fact.value.name.startswith("flags.")
    }
    assert counts == oracle.counts
    context = [f"count.context.{when}.{kind}" for when in ("window", "before") for kind in CONTEXT]
    assert tuple(shown(facts[name])[1] for name in context) == oracle.context
    deadlines = facts["flags.deadlines"]
    assert shown(deadlines) == oracle.deadlines
    assert rows(label, deadlines) == ([] if oracle.stop is None else [oracle.stop])
    searches = {name: shown(facts[f"search.{name}"])[1:] for name in oracle.searches}
    assert searches == oracle.searches
    assert ("flags.auditor_note" in facts) == oracle.note


def test_the_quote_table_keys_and_their_filings(label: str) -> None:
    fact_set = built(label)
    assert tuple(fact_set.quotes) == ORACLES[label].quotes
    cik = f"{COMPANIES[label]:010d}"
    for key, quote in fact_set.quotes.items():
        assert (quote.cik, quote.accession_no) == (cik, key.rsplit(".", 1)[1]), key


def test_the_primary_facts_of_each_new_section(label: str) -> None:
    primary = [section(fact) for fact in ordered(label) if fact.lead == "primary"]
    found = tuple(primary.count(name) for name in ("company", "route", "red_flags"))
    assert found == ORACLES[label].primary


def test_the_reading_order_is_company_route_red_flags_then_todays_facts(label: str) -> None:
    oracle = ORACLES[label]
    sections = [section(fact) for fact in ordered(label)]
    named = [name for name in sections if name is not None]
    assert sections[: len(named)] == named and set(sections[len(named) :]) == {None}
    assert named == sorted(named, key=["company", "route", "red_flags"].index)
    flags = [fact.id for fact in ordered(label) if section(fact) == "red_flags"]
    counts = [f"count.{name}" for name in oracle.counts]
    context = [f"count.context.{when}.{kind}" for when in ("window", "before") for kind in CONTEXT]
    searches = [f"search.{name}" for name in ("notice", "auditor", "going_concern")]
    note = ["flags.auditor_note"] if oracle.note else []
    expected = ["flags.window", *(flag[0] for flag in oracle.flags), *counts, *context]
    assert flags == [*expected, "flags.deadlines", *searches, *note]


@pytest.mark.parametrize(
    ("label", "window", "before"),
    [
        ("agmh", (14, 9, 5), (13, 10, 3)),
        ("trans_american", (16, 5, 11), (0, 0, 0)),
        ("aixi", (12, 8, 4), (0, 0, 0)),
        ("credit_suisse", (1, 1, 0), (6, 6, 0)),
        ("aacg", (4, 4, 0), (3, 3, 0)),
    ],
)
def test_the_count_identities(
    label: str, window: tuple[int, int, int], before: tuple[int, int, int]
) -> None:
    facts = by_id(label)

    def count(name: str) -> int:
        value = facts[f"count.flags.{name}"].value
        assert isinstance(value, CountValue)
        return value.count

    listed = sum(
        1
        for fact in facts.values()
        if isinstance(fact.value, FlagValue) and fact.value.window == "before"
    )
    assert (count("window.all"), count("window.high"), count("window.medium")) == window
    assert (count("before.all"), listed, count("before.omitted")) == before


def test_credit_suisses_older_flags_share_one_filing_and_its_deadlines_cite_the_stop() -> None:
    facts = by_id("credit_suisse")
    older = [
        f for f in facts.values() if isinstance(f.value, FlagValue) and f.value.window == "before"
    ]
    assert len({fact.id for fact in older}) == 6
    assert {tuple(rows("credit_suisse", fact)) for fact in older} == {("0001370368-16-000114",)}
    window = [
        f for f in facts.values() if isinstance(f.value, FlagValue) and f.value.window == "in"
    ]
    assert [rows("credit_suisse", fact) for fact in window] == [["0001370368-24-000013"]]
    assert rows("credit_suisse", facts["flags.deadlines"]) == ["0001610520-24-000119"]


def test_ge_lotus_and_luckin() -> None:
    ge = by_id("ge")
    assert rows("ge", ge["route"]) == [] and ge["flags.deadlines"].lead == "primary"
    assert shown(ge["flags.deadlines"])[0] == "no_annual_report"
    assert "0001104659-23-008580" in rows("lotus", by_id("lotus")["route"])
    assert shown(by_id("lotus")["route"])[5] == "forms"
    luckin = shown(by_id("luckin")["route"])
    assert (luckin[7], luckin[8]) == ("delisted", "2020-07-01")
    flags = [fact for fact in by_id("luckin").values() if fact.kind == "flag"]
    assert all("0001354457-20-000301" not in rows("luckin", fact) for fact in flags)
