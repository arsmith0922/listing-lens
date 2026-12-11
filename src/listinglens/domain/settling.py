from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

from listinglens.core.errors import InputValidationError
from listinglens.domain.citation import TextLocator
from listinglens.domain.identifiers import AccessionNumber, Cik

# What the reader found at the start of one filing's main document (D86): each use of a settling
# phrase that counts, with its exact place and the quote around it, or why the document could not
# be read. It lives in domain so that the route layer, which reads no text, can receive each match
# as data, as the Form 25 and 6-K readings are received.
STRICT = ConfigDict(frozen=True, strict=True, extra="forbid")
SettlingUnread = Literal["not_text", "not_utf8", "no_text"]


def _refuse(field: str, value: str) -> InputValidationError:
    return InputValidationError(field=field, value=value)


def _document(locator: TextLocator) -> tuple[Cik, str, AccessionNumber]:
    return locator.cik, locator.document_name, locator.accession_no


class PhraseMatch(BaseModel):
    """One use of a phrase that counts. The match's anchor is the phrase as the document writes
    it, case ignored, which is what settles a candidate set (D78). The quote is the sentence
    around it, or whole words of that sentence, in the same document, and holds the match."""

    model_config = STRICT

    phrase: str
    match: TextLocator
    quote: TextLocator

    @model_validator(mode="after")
    def _match_is_the_phrase(self) -> PhraseMatch:
        if self.match.anchor_text.casefold() != self.phrase.casefold():
            raise _refuse("match", self.match.anchor_text)
        return self

    @model_validator(mode="after")
    def _quote_holds_the_match(self) -> PhraseMatch:
        at = self.match.char_start - self.quote.char_start
        to = self.match.char_end - self.quote.char_start
        held = self.quote.anchor_text[at:to] if at >= 0 else ""
        if _document(self.quote) != _document(self.match) or held != self.match.anchor_text:
            raise _refuse("quote", self.quote.anchor_text)
        return self


class SettlingReading(BaseModel):
    """One main document's start as read: every match in this document, in the text's order, and
    none when no phrase counts; or its reason when it could not be read, and then no match."""

    model_config = STRICT

    cik: Cik
    accession_no: AccessionNumber
    document_name: str
    text_rules: str  # the version of the rules that made the text each match is counted in
    reading_rules: str  # the version of the rules that counted the matches and chose the quotes
    matches: tuple[PhraseMatch, ...]
    not_read: SettlingUnread | None

    @model_validator(mode="after")
    def _read_or_not(self) -> SettlingReading:
        if self.not_read is not None and self.matches:
            raise _refuse("not_read", self.not_read)
        return self

    @model_validator(mode="after")
    def _matches_fit(self) -> SettlingReading:
        here = (self.cik, self.document_name, self.accession_no)
        for found in self.matches:
            if _document(found.match) != here:
                raise _refuse("matches", found.match.document_name)
        starts = [found.match.char_start for found in self.matches]
        if starts != sorted(starts):
            raise _refuse("matches", "not in the text's order")
        return self
