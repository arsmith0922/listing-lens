from __future__ import annotations

from collections.abc import Mapping
from typing import Final

from listinglens.core.errors import RenderRefused
from listinglens.memo.citations import SecRecordCite
from listinglens.memo.facts import Fact, FactSet
from listinglens.memo.ids import flag_id
from listinglens.memo.narrative import Claim
from listinglens.memo.narrative_v2 import SECTIONS_V2, NarrativeV2
from listinglens.memo.render_disclose_v2 import claim_flags
from listinglens.memo.render_fill import checked_facts, rendered_claim, source_entries
from listinglens.memo.render_fmt import format_date, term_text
from listinglens.memo.render_model import Statement, Term
from listinglens.memo.render_model_v2 import (
    DisclosedFlag,
    Disclosure,
    FlagLine,
    QuoteEntry,
    RenderedClaimV2,
    RenderedMemoV2,
    RenderedSectionV2,
)
from listinglens.memo.render_quote_link import document_link
from listinglens.memo.render_rules_v2 import render_value_v2
from listinglens.memo.render_sources import describe, number_citations
from listinglens.memo.render_typeset_v2 import typeset
from listinglens.memo.render_words_v2 import HEADINGS_V2, LABEL_FILINGS, LABEL_QUOTES
from listinglens.memo.statements import EXCHANGE_NOTE, EXCHANGE_NOTE_ID, SCOPE_NOTE_ID
from listinglens.memo.statements_v2 import (
    AI_DISCLOSURE_V2,
    AI_DISCLOSURE_V2_ID,
    AUDITOR_NOTE,
    AUDITOR_NOTE_ID,
    COMPANY_NOTE,
    COMPANY_NOTE_ID,
    FLAGS_NOTE,
    FLAGS_NOTE_ID,
)
from listinglens.memo.values_v2 import FlagValue, FlagWindowValue
from listinglens.tools.echo import SCOPE_NOTE

# The v2 text layer's entry point (D88): v1's own steps, composed and never copied. The checker
# runs first under the v2 layout, the claims are filled by v1's fill with the v2 rules and then
# set by D92's two typographic rules (render_typeset_v2, the article before a value and the
# writer's marks around a value the renderer quotes), never in the narrative the record keeps, and
# the sources are numbered and described by v1's code. What v2 adds: each section's notes, shown
# before its claims (the company note, the flags note with the window's dates in words, the
# auditor note exactly when its fact exists, and the exchange note), and every quote of the record,
# in the fact set's flag order, each with its flag's line. On the page, a claim that names or
# counts a flag carries the disclosure of those flags, labelled by whether any of them has a quote.
MISSED: Final = "missed_annual_report"


def _notes(facts: Mapping[str, Fact]) -> dict[str, tuple[Statement, ...]]:
    window = facts.get("flags.window")
    if window is None or not isinstance(window.value, FlagWindowValue):
        raise RenderRefused("flag_window", "a v2 fact set with no flag window")
    days = {
        "first_day": format_date(window.value.first_day),
        "last_day": format_date(window.value.last_day),
    }
    flags = Statement(id=FLAGS_NOTE_ID, text=FLAGS_NOTE.format(**days))
    noted = any(fact.kind == "auditor_note" for fact in facts.values())
    auditor = (Statement(id=AUDITOR_NOTE_ID, text=AUDITOR_NOTE),) if noted else ()
    return {
        "company": (Statement(id=COMPANY_NOTE_ID, text=COMPANY_NOTE),),
        "red_flags": (flags, *auditor),
        "exchange_status": (Statement(id=EXCHANGE_NOTE_ID, text=EXCHANGE_NOTE),),
    }


def flag_line(fact: Fact, fact_set: FactSet) -> FlagLine:
    """A flag's kind, its own date and its own filing row (the one its id is built from), the row
    labelled and linked by describe()."""
    value = fact.value
    if not isinstance(value, FlagValue):
        raise RenderRefused("flag", "a flag line for a fact that is not a flag")
    rows = [
        cite
        for cite in (fact_set.citations[key] for key in fact.citations)
        if isinstance(cite, SecRecordCite)
        and cite.field == "filing"
        and cite.accession_no is not None
        and flag_id(value, cite.accession_no) == fact.id
    ]
    if len(rows) != 1:
        raise RenderRefused("flag", "a flag without its own filing row")
    label, links = describe(rows[0])
    return FlagLine(
        fact_id=fact.id,
        kind=Term(text=term_text(value.flag), member=value.flag, key="flag.flag"),
        date=format_date(value.on),
        due=value.flag == MISSED,
        filing=label,
        link=links[0],
    )


def _quotes(fact_set: FactSet) -> tuple[QuoteEntry, ...]:
    quoted = sorted((f for f in fact_set.facts if f.id in fact_set.quotes), key=lambda f: f.order)
    entries = []
    for fact in quoted:
        quote = fact_set.quotes[fact.id]
        line = flag_line(fact, fact_set)
        entries.append(
            QuoteEntry(flag=line, quote=quote.anchor_text, document=document_link(quote))
        )
    return tuple(entries)


def _disclosed(fact: Fact, fact_set: FactSet) -> DisclosedFlag:
    """A flag's line, with its quote and the quote's own document when it has one."""
    quote = fact_set.quotes.get(fact.id)
    return DisclosedFlag(
        flag=flag_line(fact, fact_set),
        quote=None if quote is None else quote.anchor_text,
        document=None if quote is None else document_link(quote),
    )


def _disclosure(claim: Claim, facts: Mapping[str, Fact], fact_set: FactSet) -> Disclosure | None:
    flag_ids, more = claim_flags(claim, facts)
    if not flag_ids:
        return None
    flags = tuple(_disclosed(facts[flag_id], fact_set) for flag_id in flag_ids)
    label = LABEL_QUOTES if any(flag.quote is not None for flag in flags) else LABEL_FILINGS
    return Disclosure(label=label, flags=flags, more=more)


def _claim(
    claim: Claim, numbers: tuple[int, ...], facts: Mapping[str, Fact], fact_set: FactSet
) -> RenderedClaimV2:
    rendered = rendered_claim(claim, numbers, facts, render_value_v2)
    return RenderedClaimV2(
        kind=rendered.kind,
        segments=typeset(rendered.segments),
        sources=rendered.sources,
        marks=rendered.marks,
        disclosure=_disclosure(claim, facts, fact_set),
    )


def render_memo_v2(narrative: NarrativeV2, fact_set: FactSet) -> RenderedMemoV2:
    facts = checked_facts(narrative, fact_set)
    numbers, per_claim = number_citations(narrative, facts)
    notes = _notes(facts)
    sections = tuple(
        RenderedSectionV2(
            name=name,
            heading=HEADINGS_V2[name],
            notes=notes.get(name, ()),
            claims=tuple(
                _claim(claim, per_claim[(name, index)], facts, fact_set)
                for section, index, claim in narrative.claims()
                if section == name
            ),
        )
        for name in SECTIONS_V2
    )
    return RenderedMemoV2(
        scope_note=Statement(id=SCOPE_NOTE_ID, text=SCOPE_NOTE),
        ai_disclosure=Statement(id=AI_DISCLOSURE_V2_ID, text=AI_DISCLOSURE_V2),
        sections=sections,
        sources=source_entries(numbers, fact_set),
        quotes=_quotes(fact_set),
    )
