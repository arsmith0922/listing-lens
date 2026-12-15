from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

from listinglens.core.errors import FactInvalid
from listinglens.memo import vocab_v2 as v
from listinglens.memo.citations import Accession, Cik10, FactCitation, SecRecordCite
from listinglens.memo.ids import flag_id
from listinglens.memo.values import Identity
from listinglens.memo.values_v2 import FlagValue
from listinglens.tools.echo import TOOL_CONFIG

if TYPE_CHECKING:
    from listinglens.memo.facts import Fact

# The quote table of a memo-facts-v2 set (D88, ruling 1): the quote of each flag that has one,
# keyed by the flag's fact id, as the tool gave it. A quote reaches the reader beside its flag's
# filing and never the writer, who sees facts only (D53, D66). Each entry is the memo's own model,
# so a quote holds the parts of its kind and nothing else, and it must be from its flag's own
# filing. Only the anchor text holds filing words, and nothing in a fact ever does.
DocumentName = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,199}$")]
AnchorText = Annotated[str, StringConstraints(min_length=1, max_length=2000)]
Offset = Annotated[int, Field(ge=0)]


def _ordered(start: int, end: int) -> None:
    if start >= end:
        raise FactInvalid("quote", "a quote ends before it begins")


class TextQuote(BaseModel):
    """A quote of an exchange notice's text, by character offsets."""

    model_config = TOOL_CONFIG

    kind: Literal["text"] = "text"
    cik: Cik10
    accession_no: Accession
    document_name: DocumentName
    section_label: Identity
    anchor_text: AnchorText
    char_start: Offset
    char_end: Offset

    @model_validator(mode="after")
    def _its_offsets_are_ordered(self) -> TextQuote:
        _ordered(self.char_start, self.char_end)
        return self


class PassageQuote(BaseModel):
    """A quote of a passage read from a filing, by byte and character offsets."""

    model_config = TOOL_CONFIG

    kind: Literal["passage"] = "passage"
    cik: Cik10
    accession_no: Accession
    document_name: DocumentName
    section_label: Identity
    anchor_text: AnchorText
    byte_start: Offset
    byte_end: Offset
    char_start: Offset
    char_end: Offset

    @model_validator(mode="after")
    def _its_offsets_are_ordered(self) -> PassageQuote:
        _ordered(self.byte_start, self.byte_end)
        _ordered(self.char_start, self.char_end)
        return self


FlagQuote = Annotated[TextQuote | PassageQuote, Field(discriminator="kind")]


def _own_filing(fact: Fact, value: FlagValue, table: Mapping[str, FactCitation]) -> list[str]:
    """The CIK and accession of the flag's own filing row: the row its id is built from."""
    return [
        f"{cite.cik}/{cite.accession_no}"
        for cite in (table[key] for key in fact.citations)
        if isinstance(cite, SecRecordCite)
        and cite.field == "filing"
        and cite.accession_no is not None
        and flag_id(value, cite.accession_no) == fact.id
    ]


def check_quotes(
    quotes: Mapping[str, TextQuote | PassageQuote],
    by_id: Mapping[str, Fact],
    table: Mapping[str, FactCitation],
) -> None:
    """Each quote is keyed by a flag fact, is the kind of quote its flag's kind carries, and is
    from that flag's own filing. And every flag of a quoted kind has its quote."""
    if list(quotes) != sorted(quotes):
        raise FactInvalid("quotes", "the quote table is not sorted")
    for key, quote in quotes.items():
        fact = by_id.get(key)
        if fact is None or not isinstance(fact.value, FlagValue):
            raise FactInvalid(key, "a quote is keyed to a fact that is not a flag")
        if quote.kind != v.FLAG_QUOTES.get(fact.value.flag):
            raise FactInvalid(key, "a quote is not the kind its flag's kind carries")
        if _own_filing(fact, fact.value, table) != [f"{quote.cik}/{quote.accession_no}"]:
            raise FactInvalid(key, "a quote is not from its flag's own filing")
    for fact in by_id.values():
        quoted = isinstance(fact.value, FlagValue) and fact.value.flag in v.FLAG_QUOTES
        if quoted and fact.id not in quotes:
            raise FactInvalid(fact.id, "a flag of a quoted kind has no quote")
