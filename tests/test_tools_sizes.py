from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from pydantic import BaseModel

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
from tests.notice_stack import NOTICE_CIKS
from tests.tools_stack import CIKS, ROUTE_CIKS, recorded_service

# The serialized size of every tool result for the four recorded companies (D46, R12), as the
# SDK will send it (model_dump_json, UTF-8 bytes). A result an agent has to read must stay small
# enough to read: the ceilings are pinned so growth is a decision. Measured maxima over the four
# companies are in D46.
KB = 1000
CEILINGS = {
    "resolve_company": 2 * KB,
    "list_filings (20)": 8 * KB,
    "list_filings (100)": 32 * KB,
    "extract_financials": 8 * KB,
    "check_standards (one tier)": 25 * KB,
    # D85: an initial listing with no tier named comes in brief, Luckin the largest at 27,670;
    # with full_detail, as the memo asks, the three tiers are in full, ATA the largest at 77,561.
    "check_standards (three tiers)": 29_500,
    "check_standards (three tiers, full detail)": 80 * KB,
    "get_issuer_structure": 6 * KB,  # D77: the seven measure 2,803 to 3,015 bytes
    # D86: settled from the prospectuses. D96: with the other registrations too. D97: with each
    # statement stepped over, the twelve recorded companies measure 1,592 (GE) to 13,189 (Luckin).
    # A call that steps back three times can be larger: tests/test_tools_step_back_recorded.py.
    "classify_pathway": 15_000,
    # D87: with the 6-K notices, auditor changes and going-concern doubt read, AGM Group is the
    # busiest case, about 36,850 bytes; the one exception to BUSIEST_CHARS, under the client's save.
    "list_red_flags": 40_000,
}


def _check(service: ToolService, cik: str, **fields: str | bool) -> BaseModel:
    return service.check_standards(
        CheckStandardsArgs.model_validate({"cik": cik, "pathway": "traditional_ipo", **fields})
    )


CALLS: dict[str, Callable[[ToolService, str], BaseModel]] = {
    "resolve_company": lambda s, c: s.resolve_company(ResolveCompanyArgs(cik=c)),
    "list_filings (20)": lambda s, c: s.list_filings(ListFilingsArgs(cik=c)),
    "list_filings (100)": lambda s, c: s.list_filings(ListFilingsArgs(cik=c, limit=100)),
    "extract_financials": lambda s, c: s.extract_financials(ExtractFinancialsArgs(cik=c)),
    "check_standards (one tier)": lambda s, c: _check(
        s, c, listing_type="continued", tier="global_select"
    ),
    "check_standards (three tiers)": lambda s, c: _check(s, c, listing_type="initial"),
    "check_standards (three tiers, full detail)": lambda s, c: _check(
        s, c, listing_type="initial", full_detail=True
    ),
    "get_issuer_structure": lambda s, c: s.get_issuer_structure(GetIssuerStructureArgs(cik=c)),
    "classify_pathway": lambda s, c: s.classify_pathway(ClassifyPathwayArgs(cik=c)),
    "list_red_flags": lambda s, c: s.list_red_flags(ListRedFlagsArgs(cik=c)),
}


@pytest.mark.parametrize("company", list(CIKS))
def test_no_result_is_larger_than_its_ceiling(tmp_path: Path, company: str) -> None:
    cik = str(CIKS[company])
    with recorded_service(tmp_path) as (service, _, _):
        sizes = {
            name: len(call(service, cik).model_dump_json().encode("utf-8"))
            for name, call in CALLS.items()
        }
    over = {name: size for name, size in sizes.items() if size > CEILINGS[name]}
    assert over == {}, (company, sizes)


@pytest.mark.parametrize("call", ["classify_pathway", "list_red_flags"])
@pytest.mark.parametrize("company", list(ROUTE_CIKS))
def test_the_route_tools_are_under_their_ceilings_for_the_route_examples(
    tmp_path: Path, company: str, call: str
) -> None:
    # The five route examples have no companyfacts, so only classify_pathway and list_red_flags
    # are measured here; with the seven above, that is all twelve recorded companies (D80, D82).
    with recorded_service(tmp_path) as (service, _, _):
        result = CALLS[call](service, str(ROUTE_CIKS[company]))
    size = len(result.model_dump_json().encode("utf-8"))
    assert size <= CEILINGS[call], (company, size)


@pytest.mark.parametrize("company", list(NOTICE_CIKS))
def test_list_red_flags_is_under_its_ceiling_for_cnfinance_and_ddc(
    tmp_path: Path, company: str
) -> None:
    """The two companies recorded with the 6-K notices (D84): submissions only, so list_red_flags
    alone is measured."""
    with recorded_service(tmp_path) as (service, _, _):
        result = CALLS["list_red_flags"](service, str(NOTICE_CIKS[company]))
    size = len(result.model_dump_json().encode("utf-8"))
    assert size <= CEILINGS["list_red_flags"], (company, size)


def test_the_ceilings_cover_every_call() -> None:
    assert set(CEILINGS) == set(CALLS)
