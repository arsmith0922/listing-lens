from __future__ import annotations

from collections.abc import Callable, Mapping

from listinglens.core.errors import RenderRefused
from listinglens.memo.checker import check_narrative
from listinglens.memo.facts import Fact, FactSet
from listinglens.memo.narrative import SECTIONS, Claim, Narrative
from listinglens.memo.narrative_v2 import NarrativeV2
from listinglens.memo.placeholders import PLACEHOLDER
from listinglens.memo.render_model import (
    HEADINGS,
    RenderedClaim,
    RenderedMemo,
    RenderedSection,
    Segment,
    SourceEntry,
    Statement,
    Text,
)
from listinglens.memo.render_rules import render_value
from listinglens.memo.render_sources import describe, marks, number_citations, release_of
from listinglens.memo.statements import (
    AI_DISCLOSURE,
    AI_DISCLOSURE_ID,
    EXCHANGE_NOTE,
    EXCHANGE_NOTE_ID,
    SCOPE_NOTE_ID,
)
from listinglens.memo.view import build_writer_view
from listinglens.tools.echo import SCOPE_NOTE

# The text layer's entry point (D71). It refuses a narrative that has any finding of the checker
# before it fills anything, so no path renders an unchecked narrative, with a record or without
# one. The writer's prose is copied byte for byte between the values; a value is whatever the rule
# of its field makes of the fact it names.


# The value function of a format: the segments of one value of one field of one kind of fact.
ValuesOf = Callable[[str, str, object], tuple[Segment, ...]]


def _v1_value(kind: str, field: str, raw: object) -> tuple[Segment, ...]:
    return (render_value(kind, field, raw),)


def fill(
    text: str, facts: Mapping[str, Fact], value_of: ValuesOf = _v1_value
) -> tuple[Segment, ...]:
    """The segments of a claim's text: the prose as written and each placeholder's value."""
    segments: list[Segment] = []
    cursor = 0
    for match in PLACEHOLDER.finditer(text):
        if match.start() > cursor:
            segments.append(Text(text=text[cursor : match.start()]))
        fact = facts[match.group(1)]
        field = match.group(2)
        segments += value_of(fact.kind, field, getattr(fact.value, field, None))
        cursor = match.end()
    if cursor < len(text):
        segments.append(Text(text=text[cursor:]))
    return tuple(segments)


def rendered_claim(
    claim: Claim, numbers: tuple[int, ...], facts: Mapping[str, Fact], value_of: ValuesOf
) -> RenderedClaim:
    return RenderedClaim(
        kind=claim.kind,
        segments=fill(claim.text, facts, value_of),
        sources=numbers,
        marks=marks(numbers),
    )


def checked_facts(narrative: Narrative | NarrativeV2, fact_set: FactSet) -> dict[str, Fact]:
    """The facts by id, once the checker finds nothing in the narrative under its own layout."""
    findings = check_narrative(narrative, build_writer_view(fact_set))
    if findings:
        rules = ", ".join(sorted({finding.rule for finding in findings}))
        raise RenderRefused("narrative", f"it fails the checker: {rules}")
    return {fact.id: fact for fact in fact_set.facts}


def source_entries(numbers: Mapping[str, int], fact_set: FactSet) -> tuple[SourceEntry, ...]:
    """One entry for each numbered citation, in the order of the numbers."""
    sources = []
    for citation_id, number in sorted(numbers.items(), key=lambda item: item[1]):
        cite = fact_set.citations[citation_id]
        label, links = describe(cite)
        sources.append(
            SourceEntry(
                number=number, kind=cite.kind, label=label, links=links, release=release_of(cite)
            )
        )
    return tuple(sources)


def render_memo(narrative: Narrative, fact_set: FactSet) -> RenderedMemo:
    facts = checked_facts(narrative, fact_set)
    numbers, per_claim = number_citations(narrative, facts)
    sections = tuple(
        RenderedSection(
            name=name,
            heading=HEADINGS[name],
            claims=tuple(
                rendered_claim(claim, per_claim[(name, index)], facts, _v1_value)
                for section, index, claim in narrative.claims()
                if section == name
            ),
        )
        for name in SECTIONS
    )
    return RenderedMemo(
        scope_note=Statement(id=SCOPE_NOTE_ID, text=SCOPE_NOTE),
        ai_disclosure=Statement(id=AI_DISCLOSURE_ID, text=AI_DISCLOSURE),
        exchange_note=Statement(id=EXCHANGE_NOTE_ID, text=EXCHANGE_NOTE),
        sections=sections,
        sources=source_entries(numbers, fact_set),
    )
