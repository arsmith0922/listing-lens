"""The memo reads every tier in full (D85). With no tier named for an initial listing the tool gives
the three tiers in brief, so the memo asks for full_detail there and nowhere else: every other call
sends today's arguments, so the pinned traces stand. A brief result is refused before any fact is
built from it, and the two recorded three-tier fact sets (the drafts aixi.three and
trans_american.three, D69) are today's to the byte."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from pathlib import Path

import pytest

from listinglens.core.errors import ToolResultRejected
from listinglens.memo import fact_set_digest
from listinglens.memo.build import build_fact_set
from listinglens.memo.results import ToolName, parse_tool_result
from listinglens.tools.args import CheckStandardsArgs
from listinglens.tools.models_tier import TierView
from listinglens.workflow import command, run
from listinglens.workflow.run import ToolCaller
from tests.command_support import Model, fixed_clock, in_process, memo_folder
from tests.memo_results import results_for, texts
from tests.tools_stack import recorded_service

__all__ = ["memo_folder"]

# fact_set_digest of each three-tier fact set at 2026-10-31, measured at 8772973 before D85.
DIGESTS = {
    "aixi": "5666a2763b6468b950d9f64bcbae7473a1c1f85194d149cb56e4e647543b1438",
    "trans_american": "e2862636ce2f350daa27044e73e508c1a62faee30ba80acfa364126375675a11",
}
XIAO_I = "1935172"


@pytest.mark.parametrize("label", sorted(DIGESTS))
def test_the_three_tier_memo_facts_are_today_s_to_the_byte(label: str) -> None:
    built = build_fact_set(results_for(label, "check_three"))
    assert fact_set_digest(built.facts) == DIGESTS[label]


def test_a_brief_result_is_refused_before_any_fact(tmp_path: Path) -> None:
    question = {"cik": XIAO_I, "listing_type": "initial", "pathway": "traditional_ipo"}
    with recorded_service(tmp_path) as (service, _, _):
        brief = service.check_standards(CheckStandardsArgs.model_validate(question))
    assert not any(isinstance(tier, TierView) for tier in brief.tiers)
    with pytest.raises(ToolResultRejected) as caught:
        parse_tool_result("check_standards", brief.model_dump_json(by_alias=True))
    assert (caught.value.tool, caught.value.field) == ("check_standards", "tiers")


class Recorder:
    def __init__(self, inner: ToolCaller) -> None:
        self.inner = inner
        self.sent: list[tuple[str, dict[str, str | int]]] = []

    async def call(self, tool: ToolName, arguments: Mapping[str, str | int]) -> str:
        self.sent.append((tool, dict(arguments)))
        return await self.inner.call(tool, arguments)


QUESTIONS = [
    (("--listing-type", "initial"), {"listing_type": "initial"}, True),
    (("--listing-type", "continued"), {"listing_type": "continued"}, False),
    (
        ("--listing-type", "initial", "--tier", "capital"),
        {"listing_type": "initial", "tier": "capital"},
        False,
    ),
]


@pytest.mark.parametrize(("options", "question", "full"), QUESTIONS)
def test_the_command_asks_for_full_detail_only_where_the_brief_form_would_apply(
    memo_folder: Path,
    tmp_path: Path,
    options: tuple[str, ...],
    question: dict[str, str],
    full: bool,
) -> None:
    opener = in_process(tmp_path)
    recorders: list[Recorder] = []

    @asynccontextmanager
    async def recording() -> AsyncIterator[ToolCaller]:
        async with opener() as tools:
            recorders.append(Recorder(tools))
            yield recorders[-1]

    argv = ["--cik", XIAO_I, *options, "--pathway", "traditional_ipo", "--out", "o"]
    command.main(argv, open_tools=recording, model_source=Model(), now=fixed_clock)
    sent = dict(recorders[0].sent)["check_standards"]
    expected = {"cik": "0001935172", **question, "pathway": "traditional_ipo"}
    assert sent == ({**expected, "full_detail": True} if full else expected)


def test_the_memo_reads_the_three_tiers_in_full(tmp_path: Path) -> None:
    calls = run.ToolCalls(
        company={"cik": XIAO_I},
        limit=20,
        question={"listing_type": "initial", "pathway": "traditional_ipo"},
        full_detail=True,
    )
    results = asyncio.run(run.collect(in_process(tmp_path), calls))
    assert [tier.tier.value for tier in results.check.tiers] == [
        "global_select",
        "global",
        "capital",
    ]
    tiers = json.loads(results.check.model_dump_json())["tiers"]
    assert tiers == json.loads(texts()["aixi"]["check_three"])["tiers"]
