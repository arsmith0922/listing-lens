from __future__ import annotations

from collections.abc import Callable, Mapping
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import NamedTuple, Protocol

from pydantic import BaseModel, ConfigDict

from listinglens.core.errors import MemoError
from listinglens.llm.budget import Meter
from listinglens.llm.client import ModelClient
from listinglens.llm.models import ModelRequest
from listinglens.memo.build import Built
from listinglens.memo.narrative_v2 import NarrativeV2
from listinglens.memo.results import ToolName, parse_tool_result
from listinglens.memo.results_v2 import ToolResultsV2
from listinglens.memo.view import build_writer_view
from listinglens.workflow.record_v2 import MemoRecordV2, build_record_v2
from listinglens.workflow.writer import (
    DEFAULT_CONFIG,
    V2_FORMAT,
    Written,
    first_request,
    write_narrative,
)

# The steps of one memo (D74, D88), in the order code decides: resolve the company, then the
# filings, the financials and the check, then the issuer structure, the route and the red flags,
# each of the last six by the CIK resolve_company returned, so all seven results describe one
# company. Then come the v2 facts, the writer in the v2 format through the run's Meter, and the v2
# record. Nothing here talks to a model or a server directly, reads a clock or prints.


class ToolCaller(Protocol):
    async def call(self, tool: ToolName, arguments: Mapping[str, str | int]) -> str: ...


OpenTools = Callable[[], AbstractAsyncContextManager[ToolCaller]]


class ToolCalls(BaseModel):
    """The tool arguments the command validated with the tools' own models: the company as the
    caller gave it, the filing limit, the listing question, and whether to ask for every tier in
    full where the brief form would apply (D85)."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    company: dict[str, str]
    limit: int
    question: dict[str, str]
    full_detail: bool = False


async def collect(open_tools: OpenTools, calls: ToolCalls) -> ToolResultsV2:
    """The seven results, read inside one session. A tool's refusal is held until the session
    has closed, so it leaves the session as itself and the server is stopped first. The seven are
    checked together once it has closed, and a run whose calls crossed midnight UTC is refused by
    DaysDiffer there."""
    texts: dict[str, str] = {}
    failure: MemoError | None = None
    async with open_tools() as tools:
        try:
            texts["resolve"] = await tools.call("resolve_company", calls.company)
            cik = parse_tool_result("resolve_company", texts["resolve"]).company.cik
            company = {"cik": cik}
            texts["filings"] = await tools.call("list_filings", {**company, "limit": calls.limit})
            texts["financials"] = await tools.call("extract_financials", company)
            detail = {"full_detail": True} if calls.full_detail else {}
            texts["check"] = await tools.call(
                "check_standards", {**company, **calls.question, **detail}
            )
            texts["structure"] = await tools.call("get_issuer_structure", company)
            texts["route"] = await tools.call("classify_pathway", company)
            texts["flags"] = await tools.call("list_red_flags", company)
        except MemoError as exc:
            failure = exc
    if failure is not None:
        raise failure
    return ToolResultsV2(
        resolve=parse_tool_result("resolve_company", texts["resolve"]),
        filings=parse_tool_result("list_filings", texts["filings"]),
        financials=parse_tool_result("extract_financials", texts["financials"]),
        check=parse_tool_result("check_standards", texts["check"]),
        structure=parse_tool_result("get_issuer_structure", texts["structure"]),
        route=parse_tool_result("classify_pathway", texts["route"]),
        flags=parse_tool_result("list_red_flags", texts["flags"]),
    )


class Drafted(NamedTuple):
    built: Built
    request: ModelRequest
    written: Written[NarrativeV2]


def draft(built: Built, client: ModelClient) -> Drafted:
    """The narrative for the facts, from the writer in the v2 format through the given client (the
    run's Meter). The first request is rebuilt by the writer's own function, so the record names
    the system text that was sent."""
    view = build_writer_view(built.facts)
    written = write_narrative(client, view, DEFAULT_CONFIG, form=V2_FORMAT)
    return Drafted(built, first_request(view, DEFAULT_CONFIG, form=V2_FORMAT), written)


def record_of(drafted: Drafted, meter: Meter, created_at: datetime) -> MemoRecordV2:
    return build_record_v2(
        created_at=created_at,
        context=drafted.built.context,
        fact_set=drafted.built.facts,
        written=drafted.written,
        first_request=drafted.request,
        calls=meter.records,
        totals=meter.totals(),
    )
