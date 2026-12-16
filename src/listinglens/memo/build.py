from __future__ import annotations

from typing import NamedTuple

from listinglens.memo.build_company import (
    add_company_facts,
    add_filing_facts,
    add_financial_facts,
)
from listinglens.memo.build_counts import add_counts
from listinglens.memo.build_flags import add_flag_facts
from listinglens.memo.build_issuer import add_issuer_facts
from listinglens.memo.build_route import add_route_facts
from listinglens.memo.build_searches import add_search_facts
from listinglens.memo.build_tier import add_nasdaq_facts, add_tier_facts
from listinglens.memo.collect import Collector
from listinglens.memo.context import RunContext, build_run_context
from listinglens.memo.facts import FactSet
from listinglens.memo.results import ToolResults
from listinglens.memo.results_v2 import ToolResultsV2


class Built(NamedTuple):
    facts: FactSet
    context: RunContext


def build_fact_set(results: ToolResults) -> Built:
    """The fact set of one run and its run context. The facts are a pure function of the four
    results: no clock, no I/O and no model. Nothing in the run context enters a fact."""
    collector = Collector()
    add_company_facts(collector, results)
    filing_ids = add_filing_facts(collector, results)
    figure_ids = add_financial_facts(collector, results)
    add_tier_facts(collector, results, figure_ids)
    add_nasdaq_facts(collector, results)
    add_counts(collector, results, filing_ids)
    return Built(collector.finish(), build_run_context(results))


def build_fact_set_v2(results: ToolResultsV2) -> Built:
    """The memo-facts-v2 set of one run (D88): the company, its route and its red flags from the
    three new results, in that order, then today's facts from the four, built by v1's own
    builders in v1's order, with the older mark on a figure from an earlier fiscal year. Values
    come from the results, lead marks from the rules, and the fact set checks the rest."""
    four = results.four()
    collector = Collector()
    add_issuer_facts(collector, results)
    add_route_facts(collector, results)
    quotes = add_flag_facts(collector, results)
    add_search_facts(collector, results)
    add_company_facts(collector, four)
    filing_ids = add_filing_facts(collector, four)
    figure_ids = add_financial_facts(collector, four, mark_older=True)
    add_tier_facts(collector, four, figure_ids)
    add_nasdaq_facts(collector, four)
    add_counts(collector, four, filing_ids)
    facts = collector.finish("memo-facts-v2", quotes)
    return Built(facts, build_run_context(four))
