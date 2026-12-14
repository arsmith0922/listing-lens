from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

from listinglens.core.errors import InputValidationError
from listinglens.domain.citation import PassageLocator
from listinglens.domain.identifiers import AccessionNumber, Cik

# What the readers found in one document an auditor-change or going-concern search matched (D87):
# its outcome with the quote that decides it, or why it could not be read. Each quote is a
# passage's span, held to this company, this filing and this document. It lives in domain so that
# the flags layer, which reads no text, can receive it as data, as the 6-K notice readings are.
STRICT = ConfigDict(frozen=True, strict=True, extra="forbid")
PassageUnread = Literal["not_text", "not_utf8", "no_phrase", "too_many_passages"]
AuditorOutcome = Literal[
    "change", "ratification", "retelling", "conditional", "not_announcing", "letter", "no_change"
]
EndedBy = Literal["dismissed", "resigned", "not_stated"]
GoingConcernOutcome = Literal[
    "existing", "alleviated", "earlier_report", "hypothetical", "negated", "described", "no_doubt"
]
SaidBy = Literal["auditor_report", "company"]


def _refuse(field: str, value: str) -> InputValidationError:
    return InputValidationError(field=field, value=value)


def _fits(quote: PassageLocator | None, cik: Cik, accession: AccessionNumber, name: str) -> bool:
    return quote is None or (
        quote.cik == cik and quote.accession_no == accession and quote.document_name == name
    )


class AuditorReading(BaseModel):
    """One document the auditor search matched, as read. A document read has an outcome and the
    quote that decides it, and a change says who ended the engagement; one that could not be read
    has its reason and no quote."""

    model_config = STRICT

    cik: Cik
    accession_no: AccessionNumber
    document_name: str
    text_rules: str  # the version of the rules that made the text the quote is counted in
    reading_rules: str  # the version of the rules that read the outcome and chose the quote
    outcome: AuditorOutcome | None
    ended_by: EndedBy | None
    not_read: PassageUnread | None
    quote: PassageLocator | None

    @model_validator(mode="after")
    def _read_or_not(self) -> AuditorReading:
        if (self.outcome is None) == (self.not_read is None):
            raise _refuse("outcome", "exactly one of an outcome and a reason")
        if (self.quote is None) != (self.outcome is None):
            raise _refuse("quote", "a quote exactly for a document read")
        if (self.ended_by is None) != (self.outcome != "change"):
            raise _refuse("ended_by", "who ended it exactly for a change")
        if not _fits(self.quote, self.cik, self.accession_no, self.document_name):
            raise _refuse("quote", "a quote from another document")
        return self


class GoingConcernReading(BaseModel):
    """One document the going-concern search matched, as read. Existing doubt says whose words it
    is in, and may keep an alleviation the same document states as context (R6); one that could
    not be read has its reason and no quote."""

    model_config = STRICT

    cik: Cik
    accession_no: AccessionNumber
    document_name: str
    text_rules: str
    reading_rules: str
    outcome: GoingConcernOutcome | None
    said_by: SaidBy | None
    not_read: PassageUnread | None
    quote: PassageLocator | None
    alleviation: PassageLocator | None

    @model_validator(mode="after")
    def _read_or_not(self) -> GoingConcernReading:
        if (self.outcome is None) == (self.not_read is None):
            raise _refuse("outcome", "exactly one of an outcome and a reason")
        if (self.quote is None) != (self.outcome is None):
            raise _refuse("quote", "a quote exactly for a document read")
        if (self.said_by is None) != (self.outcome != "existing"):
            raise _refuse("said_by", "whose words exactly for existing doubt")
        if self.alleviation is not None and (
            self.outcome != "existing" or self.alleviation == self.quote
        ):
            raise _refuse("alleviation", "kept only beside existing doubt, apart from its quote")
        for found in (self.quote, self.alleviation):
            if not _fits(found, self.cik, self.accession_no, self.document_name):
                raise _refuse("quote", "a quote from another document")
        return self


def _one_filing(readings: Sequence[AuditorReading | GoingConcernReading]) -> None:
    if not readings or len({reading.accession_no for reading in readings}) != 1:
        raise _refuse("readings", "one filing's documents, at least one")


def filing_auditor(readings: Sequence[AuditorReading]) -> AuditorReading:
    """A filing's one auditor reading, from its documents read in rank order (ruling 1): the first
    that reads change decides, else the first-ranked document's reading stands."""
    _one_filing(readings)
    return next((r for r in readings if r.outcome == "change"), readings[0])


def filing_going_concern(readings: Sequence[GoingConcernReading]) -> GoingConcernReading:
    """A filing's one going-concern reading, from its documents read in rank order (ruling 1): the
    first that reads existing doubt decides, else the first-ranked document's reading stands."""
    _one_filing(readings)
    return next((r for r in readings if r.outcome == "existing"), readings[0])
