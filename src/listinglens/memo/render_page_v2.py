from __future__ import annotations

from typing import Final

from listinglens.core.errors import RenderRefused
from listinglens.memo.layouts import V2
from listinglens.memo.render_fold import page_escape
from listinglens.memo.render_model import Provenance, Term
from listinglens.memo.render_model_v2 import (
    DisclosedFlag,
    Disclosure,
    RenderedMemoV2,
    RenderedSectionV2,
)
from listinglens.memo.render_page import (
    REL,
    _claim,
    _e,
    page_document,
    sources_section,
    terms_section,
)
from listinglens.memo.render_page_css import PAGE_CSS_V2
from listinglens.memo.render_page_head import PageHeader, RecordStamp, footer_lines_for
from listinglens.memo.render_page_words import DEFINITIONS
from listinglens.memo.render_quote_link import quote_link
from listinglens.memo.render_sources import check_link
from listinglens.memo.render_terms_v2 import DEFINITIONS_V2
from listinglens.memo.render_text_v2 import flag_words
from listinglens.memo.render_words_v2 import MORE_MANY, MORE_ONE

# The v2 memo page (D88): D73's page, made by its own shared parts (the head, header and footer, a
# claim, the sources and the Terms section), with v2's style and its rule count, each section's
# notes before its claims, and after a claim that names or counts a flag, one closed disclosure of
# those flags: each flag's line, its filing linked through check_link (or, when it has a quote, to
# the quote's own document with a fragment that highlights it, commit 5c), its quote when it has one
# (escaped, every character above ASCII a numeric reference), and how many older flags the count
# holds beyond those listed. The Terms section takes a disclosure's flag kinds too, and shows a
# definition once for a word even when two of its fields share it.
TERMS: Final = {**DEFINITIONS, **DEFINITIONS_V2}


def _more(count: int) -> str:
    return MORE_ONE if count == 1 else MORE_MANY.format(n=count)


def _href(shown: DisclosedFlag) -> str:
    """A quoted flag links to its quote's document, highlighted, and any other to its filing."""
    if shown.quote is None:
        return check_link("sec_record", shown.flag.link)
    # Type narrowing only: DisclosedFlag's validator requires a document exactly with a quote.
    if shown.document is None:
        raise RenderRefused("quote", "a quote without its document")
    return quote_link(shown.document, shown.quote)


def _disclosure(disclosure: Disclosure) -> list[str]:
    lines = ["<details>", f"<summary>{_e(disclosure.label)}</summary>"]
    for shown in disclosure.flags:
        line = shown.flag
        kind = f'<span class="term">{_e(line.kind.text)}</span>'
        href = _e(_href(shown))
        link = f'<a href="{href}" rel="{REL}">{_e(line.filing)}</a>'
        lines.append(f"<p>{flag_words(line, kind, link)}</p>")
        if shown.quote is not None:
            lines.append(f'<p class="quote">{page_escape(shown.quote)}</p>')
    if disclosure.more:
        lines.append(f"<p>{_e(_more(disclosure.more))}</p>")
    return [*lines, "</details>"]


def _section(section: RenderedSectionV2) -> list[str]:
    lines = ["<section>", f"<h2>{_e(section.heading)}</h2>"]
    lines += [f'<p class="note">{_e(note.text)}</p>' for note in section.notes]
    for claim in section.claims:
        lines.append(_claim(claim))
        if claim.disclosure is not None:
            lines += _disclosure(claim.disclosure)
    return [*lines, "</section>"]


def _terms(memo: RenderedMemoV2) -> list[str]:
    """Each word in order of first appearance (a claim's text, then its disclosure), with one
    definition for each field it is a value of, a text already shown for the word not repeated."""
    words: dict[str, tuple[str, list[str]]] = {}
    shown: dict[str, set[str]] = {}

    def add(term: Term) -> None:
        _, keys = words.setdefault(term.member, (term.text, []))
        definition = TERMS.get((term.key, term.member))
        if definition is None:
            raise RenderRefused(term.key, "a term with no definition")
        if definition not in shown.setdefault(term.member, set()):
            keys.append(term.key)
            shown[term.member].add(definition)

    for section in memo.sections:
        for claim in section.claims:
            for segment in claim.segments:
                if segment.kind == "term":
                    add(segment)
            if claim.disclosure is not None:
                for flag in claim.disclosure.flags:
                    add(flag.flag.kind)
    return terms_section(words, TERMS)


def page_html_v2(
    memo: RenderedMemoV2, provenance: Provenance, header: PageHeader, stamp: RecordStamp
) -> str:
    """The v2 page, as one string of ASCII text with LF line endings and a final newline."""
    body: list[str] = []
    for section in memo.sections:
        if section.claims:
            body += _section(section)
    body += _terms(memo)
    body += sources_section(memo.sources)
    about = (memo.scope_note.text, memo.ai_disclosure.text)
    footer = footer_lines_for(provenance, stamp, V2.rules)
    return page_document(header, about, PAGE_CSS_V2, body, footer)
