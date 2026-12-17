from __future__ import annotations

from pydantic import BaseModel, model_validator

from listinglens.core.errors import RenderRefused
from listinglens.memo.render_model import RenderedClaim, SourceEntry, Statement, Term
from listinglens.tools.echo import TOOL_CONFIG

# The rendered v2 memo (D88), beside v1's RenderedMemo, which stays as it is. It is made of v1's
# own parts (a claim, a source, a statement, a term) and adds what v2 has and v1 has no place for:
# the notes of a section, shown before its claims, and the quotes of the record's flags, each with
# its flag's line. A quote is kept as the tool gave it: the text folds it and the page escapes it.
# On the page, a claim that names or counts a flag carries a disclosure of those flags (ruling 18).
# A quote comes with the address of its own document (commit 5c), which the page links with a text
# fragment that highlights the quote and the text shows as it is.


class FlagLine(BaseModel):
    """What a flag's line says: its kind, its own date in words and its filing, with the filing's
    checked link. due is set for a missed annual report, whose date is a deadline and whose filing
    is the report before the missed year."""

    model_config = TOOL_CONFIG

    fact_id: str  # the flag's fact
    kind: Term
    date: str
    due: bool
    filing: str  # D71's label of the flag's own filing row
    link: str  # that row's index page, as describe() checked it


class QuoteEntry(BaseModel):
    model_config = TOOL_CONFIG

    flag: FlagLine
    quote: str  # the anchor text as the tool gave it
    document: str  # the quote's own document on the SEC archive, checked


class DisclosedFlag(BaseModel):
    model_config = TOOL_CONFIG

    flag: FlagLine
    quote: str | None  # the anchor text as the tool gave it, when the flag has a quote
    document: str | None  # the quote's own document, exactly when there is a quote

    @model_validator(mode="after")
    def _a_document_exactly_with_a_quote(self) -> DisclosedFlag:
        if (self.quote is None) != (self.document is None):
            raise RenderRefused("quote", "a document without its quote or a quote without it")
        return self


class Disclosure(BaseModel):
    """The flags a claim names or counts, in the fact set's order, under their label, and how many
    older flags its count holds beyond those it lists (ruling 3e)."""

    model_config = TOOL_CONFIG

    label: str
    flags: tuple[DisclosedFlag, ...]
    more: int


class RenderedClaimV2(RenderedClaim):
    disclosure: Disclosure | None  # shown on the page only


class RenderedSectionV2(BaseModel):
    model_config = TOOL_CONFIG

    name: str
    heading: str
    notes: tuple[Statement, ...]  # shown first, before the claims
    claims: tuple[RenderedClaimV2, ...]


class RenderedMemoV2(BaseModel):
    model_config = TOOL_CONFIG

    scope_note: Statement
    ai_disclosure: Statement
    sections: tuple[RenderedSectionV2, ...]  # all ten, in reading order, some without claims
    sources: tuple[SourceEntry, ...]  # in the order of their numbers
    quotes: tuple[QuoteEntry, ...]  # every quote of the record, in the fact set's flag order
