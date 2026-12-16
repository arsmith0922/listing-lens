"""The built cases of build_fact_set_v2 (D88, commit 3c), since none of the nine has them at
2026-10-31. From the recorded stack with one route overridden: a failed lookup of each family (an
IPO header and a Form 25 fail in both tools that read them, so each makes two lookup facts), a
notice search that failed, one with a document it could not fetch and one that filled its window.
From a recorded result edited and parsed by its own tool model: a structure with no incorporation,
no business address and no filer category, one with no deciding filing, a route whose current
stage is not its last stage view, and one whose stage name repeats."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping

import pytest

from listinglens.core.errors import FactInvalid
from listinglens.memo.build import build_fact_set_v2
from listinglens.memo.build_route import REPEATED_STAGE
from listinglens.memo.citations import SecRecordCite
from listinglens.memo.facts import Fact, FactSet
from tests.conftest import Route
from tests.memo_results_v2 import COMPANIES, assemble_v2, texts_v2, texts_with
from tests.notice_stack import search_url
from tests.settle_stack import settle_url
from tests.test_tools_notices_failures import RELEASE_URL, _filled
from tests.test_tools_route_lookups import A425_INDEX, S1_INDEX
from tests.tools_stack import ROUTE_CIKS, form25_url

AGM_REGISTRATION = "0001213900-17-012457"
MISSING, BUSY = (404, b"not found"), (503, b"busy")


def built(cik: int, overrides: Mapping[str, Route]) -> FactSet:
    return build_fact_set_v2(assemble_v2(texts_with(cik, overrides))).facts


def edited(label: str, tool: str, change: Callable[[dict[str, object]], None]) -> FactSet:
    recorded = dict(texts_v2()[label])
    document = json.loads(recorded[tool])
    change(document)
    recorded[tool] = json.dumps(document)
    return build_fact_set_v2(assemble_v2(recorded)).facts


def rows(fact_set: FactSet, fact: Fact) -> list[str]:
    cites = [fact_set.citations[key] for key in fact.citations]
    return [
        c.accession_no
        for c in cites
        if isinstance(c, SecRecordCite) and c.field == "filing" and c.accession_no is not None
    ]


def by_id(fact_set: FactSet) -> dict[str, Fact]:
    return {fact.id: fact for fact in fact_set.facts}


@pytest.mark.parametrize(
    ("cik", "overrides", "wanted", "accession"),
    [
        (
            ROUTE_CIKS["lucid"],
            {S1_INDEX: MISSING},
            {
                "lookup.classify_pathway.ipo_header": "filing_not_found",
                "lookup.list_red_flags.ipo_header": "filing_not_found",
            },
            "0001104659-20-083464",
        ),
        (
            COMPANIES["lotus"],
            {A425_INDEX: MISSING},
            {"lookup.classify_pathway.counterparty": "filing_not_found"},
            "0001104659-23-008580",
        ),
        (
            COMPANIES["luckin"],
            {form25_url("luckin", "0001354457-20-000301"): BUSY},
            {
                "lookup.classify_pathway.form25.1": "upstream_error",
                "lookup.list_red_flags.form25.1": "upstream_error",
            },
            "0001354457-20-000301",
        ),
        (
            COMPANIES["agmh"],
            {settle_url("agmh", AGM_REGISTRATION): MISSING},
            {"lookup.classify_pathway.settlement_document.1": "filing_not_found"},
            AGM_REGISTRATION,
        ),
    ],
    ids=["ipo_header", "counterparty", "form25", "settlement_document"],
)
def test_a_failed_lookup_is_a_primary_fact_citing_its_filing(
    cik: int, overrides: Mapping[str, Route], wanted: dict[str, str], accession: str
) -> None:
    fact_set = built(cik, overrides)
    lookups = {fact.id: fact for fact in fact_set.facts if fact.kind == "lookup"}
    found = {
        key: (fact.value.model_dump()["tool"], fact.value.model_dump()["error"])
        for key, fact in lookups.items()
    }
    assert found == {key: (key.split(".")[1], error) for key, error in wanted.items()}
    for fact in lookups.values():
        assert (fact.lead, rows(fact_set, fact)) == ("primary", [accession])
    place = {fact.id: fact.order for fact in fact_set.facts}
    for key in lookups:
        if key.startswith("lookup.classify_pathway."):
            assert place["route.question"] < place[key] < place["flags.window"]
        else:
            assert place["search.going_concern"] < place[key]
            assert place[key] < place.get("flags.auditor_note", place["company.cik"])


def test_lotus_without_its_counterparty_is_not_among_its_candidates() -> None:
    question = by_id(built(COMPANIES["lotus"], {A425_INDEX: MISSING}))["route.question"]
    assert (question.value.model_dump()["relation"], question.lead) == (
        "not_among_candidates",
        "primary",
    )


@pytest.mark.parametrize(
    ("overrides", "wanted"),
    [
        (
            {search_url("agmh"): BUSY},
            ("unavailable", False, 0, ("exchange_deficiency_notice", "exchange_delisting_step")),
        ),
        ({RELEASE_URL: MISSING}, ("read", False, 1, ())),
        (_filled(reverse=False), ("read", True, 0, ())),
    ],
    ids=["failed", "unavailable_document", "truncated"],
)
def test_a_search_that_failed_was_cut_short_or_missed_a_document_is_primary(
    overrides: Mapping[str, Route], wanted: tuple[object, ...]
) -> None:
    facts = by_id(built(COMPANIES["agmh"], overrides))
    notice = facts["search.notice"].value.model_dump()
    parts = ("status", "truncated", "unavailable", "kinds_not_looked_for")
    assert tuple(notice[part] for part in parts) == wanted
    assert facts["search.notice"].lead == "primary"
    assert {facts[f"search.{name}"].lead for name in ("auditor", "going_concern")} == {"context"}


def test_a_view_the_structure_gives_as_null_builds_no_fact() -> None:
    def change(document: dict[str, object]) -> None:
        document.update(incorporation=None, business_address=None, filer_category=None)

    facts = by_id(edited("agmh", "structure", change))
    company = [key for key in facts if key.startswith("issuer.")]
    assert company == ["issuer.filer_forms"]


def test_no_deciding_filing_cites_the_list_alone() -> None:
    def change(document: dict[str, object]) -> None:
        forms = document["filer_forms"]
        assert isinstance(forms, dict)
        forms.update(files_as="no_deciding_filing", deciding_filing=None, other_side_filing=None)

    fact_set = edited("agmh", "structure", change)
    forms = by_id(fact_set)["issuer.filer_forms"]
    value = forms.value.model_dump(mode="json")
    assert value == {
        "type": "filer_forms",
        "files_as": "no_deciding_filing",
        "form_type": None,
        "filed": None,
        "as_of": "cutoff",
    }
    cites = [fact_set.citations[key] for key in forms.citations]
    assert [(c.kind, c.model_dump()["field"]) for c in cites] == [("sec_record", "filings")]
    assert forms.lead == "primary"


def _stages(document: dict[str, object]) -> list[dict[str, object]]:
    stages = document["stages"]
    assert isinstance(stages, list)
    return stages


def test_the_current_stage_is_found_by_its_name_wherever_it_stands() -> None:
    def change(document: dict[str, object]) -> None:
        first, effective, final, listed = _stages(document)
        document["stages"] = [first, listed, effective, final]

    fact_set = edited("agmh", "route", change)
    route = by_id(fact_set)["route"]
    assert route.value.model_dump(mode="json")["stage_on"] == "2018-04-17"
    assert sorted(set(rows(fact_set, route))) == [
        "0001213900-17-012457",
        "0001213900-17-012720",
        "0001213900-18-002113",
        "0001354457-18-000094",
        "9999999995-17-003048",
    ]


def test_a_repeated_stage_name_is_refused() -> None:
    def change(document: dict[str, object]) -> None:
        document["stages"] = [*_stages(document), _stages(document)[-1]]

    with pytest.raises(FactInvalid) as caught:
        edited("agmh", "route", change)
    assert caught.value.rule == REPEATED_STAGE


def _flags_on(views: object, day: str, kinds: tuple[str, str]) -> list[dict[str, object]]:
    """The list with the second kind's newest flag moved onto the first kind's newest date and
    placed before it, so two kinds share a day in the reverse of the kind order."""
    assert isinstance(views, list)
    first = next(
        at for at, view in enumerate(views) if view["kind"] == kinds[0] and view["on"] == day
    )
    second = next(at for at, view in enumerate(views) if view["kind"] == kinds[1])
    moved = {**views[second], "on": day}
    rest = [view for at, view in enumerate(views) if at != second]
    rest.insert(first, moved)
    return rest


def test_flags_of_two_kinds_on_one_day_come_in_the_kind_order() -> None:
    kinds = ("late_filing_notice", "reported_auditor_change")

    def change(document: dict[str, object]) -> None:
        document["flags"] = _flags_on(document["flags"], "2026-04-30", kinds)
        document["history"] = _flags_on(document["history"], "2023-05-01", kinds)

    fact_set = edited("agmh", "flags", change)
    flags = [f.id for f in sorted(fact_set.facts, key=lambda f: f.order) if f.kind == "flag"]
    for day in ("2026-04-30", "2023-05-01"):
        assert [key.split(".")[1] for key in flags if f".{day}." in key] == list(kinds)


def test_an_address_filling_both_pairs_takes_the_state_or_country_pair() -> None:
    def change(document: dict[str, object]) -> None:
        address = document["business_address"]
        assert isinstance(address, dict)
        address.update(state_or_country="F4", state_or_country_description="China")

    value = by_id(edited("agmh", "structure", change))["issuer.business_address"].value
    assert value.model_dump(mode="json") == {
        "type": "business_address",
        "city": "WANCHAI",
        "code": "F4",
        "place": "China",
        "as_of": "record_as_served",
    }


def test_the_route_takes_the_first_documents_calibrated_phrase() -> None:
    def change(document: dict[str, object]) -> None:
        settlement = document["settlement"]
        assert isinstance(settlement, dict)
        (found,) = settlement["documents"][1]["found"]
        found["phrase"] = "less the underwriting discount"

    route = by_id(edited("agmh", "route", change))["route"]
    value = route.value.model_dump()
    assert (value["settled_by"], value["phrase"]) == (
        "phrase",
        "this is an initial public offering",
    )
