from __future__ import annotations

from datetime import date

from listinglens.core.errors import FactInvalid
from listinglens.memo import vocab_v2 as v
from listinglens.memo.build_issuer import ROUTE_V2, filing_list, sec_cite
from listinglens.memo.citations import SecRecordCite
from listinglens.memo.collect import Collector, Rank
from listinglens.memo.ids import lookup_id
from listinglens.memo.results_v2 import ToolResultsV2
from listinglens.memo.values_v2 import LookupValue, RouteQuestionValue, RouteValue
from listinglens.tools.models_flags import ListRedFlagsResult
from listinglens.tools.models_route import ClassifyPathwayResult
from listinglens.tools.models_structure import SecRecordCitationView

# The route to market (D88, decision 5), from classify_pathway: the route the filings show, its
# stage and how it was settled, how the pathway check_standards was asked about compares with it,
# and each lookup that failed, or that was past the limit of one call (D96). The route cites the
# list of filings, the current stage's filings, each settlement document's filing and the
# counterparty's link (ruling 1 of 3b), and the question cites what the route cites, since it
# rests on it alone.
REPEATED_STAGE = "two stages of the route share the current stage's name"


def add_lookup(
    c: Collector,
    rank: Rank,
    where: tuple[v.LookupTool, v.LookupName, int | None],
    filing: SecRecordCitationView | None,
    error: v.LookupReason | None,
) -> None:
    """A lookup fact exactly when the lookup failed or was past its limit (D96), citing the filing
    it could not read, or for an abandonment search the first staff action that made it needed.
    Every such lookup names its filing (the tool models' own rule), so none is left uncited."""
    if error is None:
        return
    tool, name, place = where
    value = LookupValue(tool=tool, lookup=name, error=error)
    if filing is None:
        raise FactInvalid(f"lookup.{tool}.{name}", "a failed lookup names no filing")
    c.add(value, rank, cites=[sec_cite(filing)], fact_id=lookup_id(value, place))


def _stage_on(route: ClassifyPathwayResult) -> tuple[date | None, list[SecRecordCitationView]]:
    """The current stage's date and filings: the stage view of that name, never one by place."""
    views = [view for view in route.stages if view.stage == route.stage]
    if len(views) > 1:
        raise FactInvalid("route", REPEATED_STAGE)
    if not views:
        return None, []
    return views[0].on, list(views[0].filings)


def add_abandonment_lookups(
    c: Collector, rank: Rank, tool: v.LookupTool, result: ClassifyPathwayResult | ListRedFlagsResult
) -> None:
    """One fact, with its place, for each abandonment search of the tool that failed or was past
    the limit (D96), citing the first staff action that made it needed."""
    for place, search in enumerate(result.abandonment_lookups, start=1):
        reason: v.LookupReason | None = (
            "limit_reached" if search.status == "limit_reached" else search.error
        )
        add_lookup(c, rank, (tool, "abandonment", place), search.staff_actions[0], reason)


def _phrase(route: ClassifyPathwayResult) -> str | None:
    """The first calibrated phrase found for the settled route, in the order of the documents."""
    settled = route.settlement.settled
    for document in route.settlement.documents:
        for found in document.found:
            if settled is not None and found.route == settled and found.status == "calibrated":
                return found.phrase
    return None


def _relation(route: ClassifyPathwayResult, asked: str) -> v.Relation:
    if route.outcome == "route":
        return "same" if route.route is not None and route.route.value == asked else "differ"
    if route.outcome == "candidates":
        routes = [] if route.candidates is None else [r.value for r in route.candidates.routes]
        return "among_candidates" if asked in routes else "not_among_candidates"
    return "not_established"


def _cites(results: ToolResultsV2, stage: list[SecRecordCitationView]) -> list[SecRecordCite]:
    route = results.route
    rows = [*stage, *(document.filing for document in route.settlement.documents)]
    if route.counterparty is not None:
        rows.append(route.counterparty.link)
    return [filing_list(results), *(sec_cite(row) for row in rows)]


def add_route_facts(c: Collector, results: ToolResultsV2) -> None:
    route = results.route
    stage_on, stage_filings = _stage_on(route)
    candidates = route.candidates
    phrase = _phrase(route)
    value = RouteValue.model_validate(
        {
            "outcome": route.outcome,
            "route": None if route.route is None else route.route.value,
            "candidates": () if candidates is None else tuple(r.value for r in candidates.routes),
            "reason": None if candidates is None else candidates.why,
            "settlement": route.settlement.status,
            "settled_by": None
            if route.outcome != "route"
            else ("phrase" if route.settlement.settled is not None else "forms"),
            "phrase": phrase,
            "stage": route.stage,
            "stage_on": stage_on,
            "counterparty_cik": None if route.counterparty is None else route.counterparty.cik,
        }
    )
    c.add(value, ROUTE_V2, cites=_cites(results, stage_filings))
    asked = results.check.pathway.value
    question = RouteQuestionValue.model_validate(
        {"asked": asked, "relation": _relation(route, asked)}
    )
    c.add(question, ROUTE_V2, rests_on=["route"])
    tool: v.LookupTool = "classify_pathway"
    ipo, party = route.ipo_header_lookup, route.counterparty_lookup
    add_lookup(c, ROUTE_V2, (tool, "ipo_header", None), ipo.filing, ipo.error)
    add_lookup(c, ROUTE_V2, (tool, "counterparty", None), party.filing, party.error)
    for place, form25 in enumerate(route.form25_lookups, start=1):
        add_lookup(c, ROUTE_V2, (tool, "form25", place), form25.filing, form25.error)
    for place, document in enumerate(route.settlement.documents, start=1):
        where: tuple[v.LookupTool, v.LookupName, int | None] = (
            tool,
            "settlement_document",
            place,
        )
        add_lookup(c, ROUTE_V2, where, document.filing, document.error)
    add_abandonment_lookups(c, ROUTE_V2, tool, route)
