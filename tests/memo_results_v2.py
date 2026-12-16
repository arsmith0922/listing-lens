"""The recorded results of all seven tools (D88) for the nine companies a v2 memo is drafted for,
as the server's text content: the real service over the recorded stack (a routed mock transport and
a fixed clock), run once per day and kept for the whole test run. Nothing leaves the process. Lotus
and Coinbase are here beside the seven of memo-facts-v1 now that their companyfacts are served.
The four memo-facts-v1 calls are as memo_results.py makes them, with check_standards for a
continued listing by the traditional route and no tier named. A built case runs the seven calls
for one company with some routes overridden (D88, commit 3c)."""

from __future__ import annotations

import tempfile
from collections.abc import Mapping
from datetime import UTC, datetime
from functools import cache
from pathlib import Path

from listinglens.memo.results import parse_tool_result
from listinglens.memo.results_v2 import ToolResultsV2
from listinglens.tools.args import (
    CheckStandardsArgs,
    ClassifyPathwayArgs,
    ExtractFinancialsArgs,
    GetIssuerStructureArgs,
    ListFilingsArgs,
    ListRedFlagsArgs,
    ResolveCompanyArgs,
)
from listinglens.tools.service import ToolService
from tests.conftest import Route
from tests.tools_stack import CIKS, ROUTE_CIKS, recorded_service

DAY = datetime(2026, 10, 31, 12, 0, tzinfo=UTC)
NEXT_DAY = datetime(2026, 11, 1, 12, 0, tzinfo=UTC)
COMPANIES = {**CIKS, "lotus": ROUTE_CIKS["lotus"], "coinbase": ROUTE_CIKS["coinbase"]}
TOOLS = ("resolve", "filings", "financials", "check", "structure", "route", "flags")


def _calls(service: ToolService, cik: str) -> dict[str, str]:
    check = CheckStandardsArgs.model_validate(
        {"cik": cik, "pathway": "traditional_ipo", "listing_type": "continued"}
    )
    results = {
        "resolve": service.resolve_company(ResolveCompanyArgs(cik=cik)),
        "filings": service.list_filings(ListFilingsArgs(cik=cik)),
        "financials": service.extract_financials(ExtractFinancialsArgs(cik=cik)),
        "check": service.check_standards(check),
        "structure": service.get_issuer_structure(GetIssuerStructureArgs(cik=cik)),
        "route": service.classify_pathway(ClassifyPathwayArgs(cik=cik)),
        "flags": service.list_red_flags(ListRedFlagsArgs(cik=cik)),
    }
    return {name: result.model_dump_json(by_alias=True) for name, result in results.items()}


@cache
def texts_v2(
    day: datetime = DAY, labels: tuple[str, ...] = tuple(COMPANIES)
) -> dict[str, dict[str, str]]:
    """company label -> tool -> the result's text content, every call made on one day."""
    with (
        tempfile.TemporaryDirectory() as folder,
        recorded_service(Path(folder), start=day) as (service, _, _),
    ):
        return {label: _calls(service, str(COMPANIES[label])) for label in labels}


def assemble_v2(recorded: dict[str, str]) -> ToolResultsV2:
    return ToolResultsV2(
        resolve=parse_tool_result("resolve_company", recorded["resolve"]),
        filings=parse_tool_result("list_filings", recorded["filings"]),
        financials=parse_tool_result("extract_financials", recorded["financials"]),
        check=parse_tool_result("check_standards", recorded["check"]),
        structure=parse_tool_result("get_issuer_structure", recorded["structure"]),
        route=parse_tool_result("classify_pathway", recorded["route"]),
        flags=parse_tool_result("list_red_flags", recorded["flags"]),
    )


def results_v2(label: str) -> ToolResultsV2:
    return assemble_v2(texts_v2()[label])


def texts_with(cik: int, overrides: Mapping[str, Route]) -> dict[str, str]:
    """The seven results of one company on DAY with these routes overridden."""
    with (
        tempfile.TemporaryDirectory() as folder,
        recorded_service(Path(folder), overrides=dict(overrides), start=DAY) as (service, _, _),
    ):
        return _calls(service, str(cik))
