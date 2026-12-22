"""The memo's facts from the abandonment searches (D96): the stage abandoned, dated and cited by
the SEC order. A search that failed, or one past the three a call makes, is a lookup fact with its
place, citing the first staff action that made it needed, so a missing stage is always explained.
Only an abandonment search may be past the limit."""

from __future__ import annotations

import json
from datetime import date

import pytest

from listinglens.core.errors import FactInvalid
from listinglens.memo.build import build_fact_set_v2
from listinglens.memo.citations import SecRecordCite
from listinglens.memo.facts import FactSet
from listinglens.memo.values_v2 import LookupValue, RouteValue
from listinglens.memo.vocab_v2 import LookupName, LookupReason
from tests.abandonment_stack import BUSY, LAFAYETTE, lafayette_routes, recorded_search
from tests.memo_results_v2 import assemble_v2, texts_v2, texts_with

ORDER = "9999999997-26-001309"
PLACE = "lookup.classify_pathway.abandonment"


def built(texts: dict[str, str]) -> FactSet:
    return build_fact_set_v2(assemble_v2(texts)).facts


def failed_texts() -> dict[str, str]:
    routes = {**lafayette_routes(), recorded_search("lafayette_energy"): BUSY}
    return texts_with(LAFAYETTE, routes)


def route_of(facts: FactSet) -> RouteValue:
    (value,) = [f.value for f in facts.facts if isinstance(f.value, RouteValue)]
    return value


def lookups(facts: FactSet) -> dict[str, tuple[str, LookupReason, list[str]]]:
    """Each lookup fact by its id: its lookup, its reason and the filings it cites."""
    told: dict[str, tuple[str, LookupReason, list[str]]] = {}
    for fact in facts.facts:
        if isinstance(fact.value, LookupValue):
            cites = [facts.citations[key] for key in fact.citations]
            filings = [str(c.accession_no) for c in cites if isinstance(c, SecRecordCite)]
            told[fact.id] = (fact.value.lookup, fact.value.error, filings)
    return told


def test_an_abandoned_entry_is_the_routes_stage_cited_by_the_order() -> None:
    facts = built(texts_with(LAFAYETTE, lafayette_routes()))
    route = route_of(facts)
    assert (route.outcome, route.stage, route.stage_on) == (
        "candidates",
        "abandoned",
        date(2026, 8, 7),
    )
    (fact,) = [f for f in facts.facts if f.id == "route"]
    cites = [facts.citations[key] for key in fact.citations]
    assert ORDER in [c.accession_no for c in cites if isinstance(c, SecRecordCite)]
    assert lookups(facts) == {}


def test_a_failed_search_withholds_the_stage_and_is_a_lookup_fact() -> None:
    facts = built(failed_texts())
    assert (route_of(facts).stage, route_of(facts).stage_on) == (None, None)
    assert lookups(facts) == {f"{PLACE}.1": ("abandonment", "upstream_error", [ORDER])}


def test_a_lookup_fact_cites_only_the_first_of_two_staff_actions() -> None:
    """The failed search's answer with a second, later staff action after the first."""
    texts = failed_texts()
    route = json.loads(texts["route"])
    (failed,) = route["abandonment_lookups"]
    (first,) = failed["staff_actions"]
    later = {**first, "accession_no": "9999999997-26-001400", "filed_date": "2026-09-01"}
    later["index_url"] = first["index_url"].replace("26001309", "26001400")
    failed["staff_actions"] = [first, later]
    facts = built({**texts, "route": json.dumps(route)})
    assert lookups(facts) == {f"{PLACE}.1": ("abandonment", "upstream_error", [ORDER])}


def test_each_unread_search_is_a_fact_with_its_own_place_and_the_limit_is_one() -> None:
    """The recorded answer with its searches written out: one read, one failed, one past the limit
    as the entry's own, which the result then says too."""
    texts = failed_texts()
    route = json.loads(texts["route"])
    (failed,) = route["abandonment_lookups"]
    read = {**failed, "file_number": "333-9", "status": "read", "error": None}
    past = {**failed, "file_number": "333-7", "status": "limit_reached", "error": None}
    route["abandonment_lookups"] = [read, {**failed, "file_number": "333-8"}, past]
    route["registration"]["abandonment"] = "limit_reached"
    facts = built({**texts, "route": json.dumps(route)})
    assert route_of(facts).stage is None
    assert lookups(facts) == {
        f"{PLACE}.2": ("abandonment", "upstream_error", [ORDER]),
        f"{PLACE}.3": ("abandonment", "limit_reached", [ORDER]),
    }


@pytest.mark.parametrize("name", ["ipo_header", "counterparty", "form25", "settlement_document"])
def test_no_other_lookup_may_be_past_the_limit(name: LookupName) -> None:
    whole = {"tool": "classify_pathway", "lookup": name}
    assert LookupValue.model_validate({**whole, "error": "upstream_error"}).lookup == name
    with pytest.raises(FactInvalid):
        LookupValue.model_validate({**whole, "error": "limit_reached"})
    order = LookupValue(tool="classify_pathway", lookup="abandonment", error="limit_reached")
    assert order.error == "limit_reached"


def test_no_memo_company_has_an_abandonment_fact() -> None:
    for label, texts in texts_v2().items():
        assert not [key for key in lookups(built(texts)) if key.startswith(PLACE)], label
