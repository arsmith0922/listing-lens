"""The drafting script's scenarios (D68, D88), kept here so the script stays under 300 lines, each
built offline from the recorded fixtures with a fixed clock by production's own builders, copying
no rule. drafts_v1 is runs 1 and 2's nine v1 fact sets (build_fact_set): one tier for each of the
seven recorded companies, continued, and three tiers for two of them, an initial listing with all
three in full. drafts_v2 is run 3's eleven v2 fact sets (build_fact_set_v2): the same nine, each
with its seven results, then Coinbase with no tier and Lotus with Global Select named, both
continued (ruling 7). Every draft is by the traditional route. The script hands in its constants
and its Draft under their own names. fact_sets_v2 gives the same eleven fact sets themselves, so a
test can render a recorded answer with its own facts (D92), and drafts_v2 makes its views from
them. Nothing here calls a model."""

from __future__ import annotations

import tempfile
from collections.abc import Callable, Sequence
from functools import cache
from pathlib import Path

from listinglens.memo.build import build_fact_set, build_fact_set_v2
from listinglens.memo.facts import FactSet
from listinglens.memo.results_v2 import ToolResultsV2
from listinglens.memo.view import WriterView, build_writer_view
from listinglens.tools.args import CheckStandardsArgs
from tests.memo_results import results_for, texts
from tests.memo_results_v2 import COMPANIES, DAY, assemble_v2, texts_v2
from tests.tools_stack import CIKS, recorded_service


def _checks(
    directory_tier: Sequence[str], three_tiers: Sequence[str]
) -> list[tuple[str, str, str]]:
    """The nine drafts of runs 1 and 2: each name, company and check_standards call."""
    one = [
        (f"{label}.one", label, "check_dir" if label in directory_tier else "check_one")
        for label in sorted(CIKS)
    ]
    three = [(f"{label}.three", label, "check_three") for label in sorted(three_tiers)]
    return [*one, *three]


def drafts_v1[T](
    DIRECTORY_TIER: Sequence[str], THREE_TIERS: Sequence[str], Draft: Callable[[str, WriterView], T]
) -> tuple[T, ...]:
    return tuple(
        Draft(name, build_writer_view(build_fact_set(results_for(label, check)).facts))
        for name, label, check in _checks(DIRECTORY_TIER, THREE_TIERS)
    )


@cache
def lotus_global_select() -> str:
    """Lotus's check, continued by the traditional route with Global Select named: with no tier,
    its LOT and LOTWW rows give a mixed directory answer and a warrant's tier."""
    question = {"pathway": "traditional_ipo", "listing_type": "continued", "tier": "global_select"}
    args = CheckStandardsArgs.model_validate({"cik": str(COMPANIES["lotus"]), **question})
    with (
        tempfile.TemporaryDirectory() as folder,
        recorded_service(Path(folder), start=DAY) as (service, _, _),
    ):
        return service.check_standards(args).model_dump_json(by_alias=True)


def results_v2_for(label: str, check: str) -> ToolResultsV2:
    """One of the nine with its seven results: the four of runs 1 and 2's call for its check,
    beside the three new ones, all made on the same day."""
    four = texts()[label]
    return assemble_v2(
        {
            **texts_v2()[label],
            "resolve": four["resolve"],
            "filings": four["filings20"],
            "financials": four["financials"],
            "check": four[check],
        }
    )


def fact_sets_v2(
    DIRECTORY_TIER: Sequence[str], THREE_TIERS: Sequence[str]
) -> tuple[tuple[str, FactSet], ...]:
    """The eleven v2 drafts' names and fact sets, in the script's order."""
    checks = _checks(DIRECTORY_TIER, THREE_TIERS)
    nine = [(name, results_v2_for(label, check)) for name, label, check in checks]
    coinbase = assemble_v2(texts_v2()["coinbase"])
    lotus = assemble_v2({**texts_v2()["lotus"], "check": lotus_global_select()})
    drafts = [*nine, ("coinbase.one", coinbase), ("lotus.one", lotus)]
    return tuple((name, build_fact_set_v2(results).facts) for name, results in drafts)


def drafts_v2[T](
    DIRECTORY_TIER: Sequence[str], THREE_TIERS: Sequence[str], Draft: Callable[[str, WriterView], T]
) -> tuple[T, ...]:
    return tuple(
        Draft(name, build_writer_view(facts))
        for name, facts in fact_sets_v2(DIRECTORY_TIER, THREE_TIERS)
    )
