"""What the v2 render tests share (D88, commit 5a): the nine companies' v2 fact sets at
2026-10-31, a v2 draft for any of them that references each primary fact once in its own section
and also writes one claim in each section that holds facts of its own and has none (D90), so it
passes the v2 checker with no placeholder, and the rendered memos of those drafts and of the
hand-built AGM Group draft. The fill is the drafting script's tests' own, so the two cannot drift.
Nothing here calls a model."""

from __future__ import annotations

from functools import cache

from listinglens.memo.build import build_fact_set_v2
from listinglens.memo.facts import FactSet
from listinglens.memo.layouts import V2
from listinglens.memo.narrative import Claim
from listinglens.memo.narrative_v2 import NarrativeV2
from listinglens.memo.render_fill_v2 import render_memo_v2
from listinglens.memo.render_model_v2 import RenderedMemoV2
from listinglens.memo.render_text_v2 import to_text_v2
from listinglens.memo.view import build_writer_view
from tests.draft_memos_support import fill_empty_sections
from tests.memo_results_v2 import COMPANIES, results_v2
from tests.memo_v2_draft import agmh_draft, narrative_v2_of
from tests.record_support_v2 import agmh_built

LABELS = tuple(COMPANIES)
SAID = "The record shows this."


@cache
def facts_v2(label: str) -> FactSet:
    return build_fact_set_v2(results_v2(label)).facts


def primary_draft(fact_set: FactSet) -> NarrativeV2:
    """One fact claim for each primary fact, in the section the v2 layout requires for it, and one
    in each section that holds facts of its own and has none."""
    view = build_writer_view(fact_set)
    sections: dict[str, list[Claim]] = {}
    for fact_id in view.primary:
        section = V2.primary_section(view.kinds[fact_id], fact_id)
        assert section is not None, fact_id
        claim = Claim(kind="fact", text=SAID, refs=(fact_id,), basis=())
        sections.setdefault(section, []).append(claim)
    fill_empty_sections(view, sections, SAID)
    return narrative_v2_of(sections)


@cache
def memo_of(label: str) -> RenderedMemoV2:
    facts = facts_v2(label)
    return render_memo_v2(primary_draft(facts), facts)


@cache
def text_of(label: str) -> str:
    return to_text_v2(memo_of(label))


@cache
def agmh_memo() -> RenderedMemoV2:
    return render_memo_v2(agmh_draft(), agmh_built().facts)


@cache
def agmh_text() -> str:
    return to_text_v2(agmh_memo())
