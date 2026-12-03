from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

from listinglens.core.errors import InputValidationError
from listinglens.domain.citation import TextLocator
from listinglens.domain.identifiers import AccessionNumber, Cik

# What the reader found in one 6-K document the notice search matched (D84): whether it announces
# an exchange's deficiency notice, a step toward delisting, or regained compliance, or none of
# them, each with the quote that decides it; or why it could not be read. It lives in domain so
# that the flags layer, which reads no text, can receive it as data, as the Form 25 readings are.
STRICT = ConfigDict(frozen=True, strict=True, extra="forbid")
NoticeOutcome = Literal["deficiency", "delisting_step", "regained", "not_a_notice"]
NoticeUnread = Literal["not_text", "not_utf8", "no_phrase"]


def _refuse(field: str, value: str) -> InputValidationError:
    return InputValidationError(field=field, value=value)


class NoticeReading(BaseModel):
    """One 6-K document as read. A document read has an outcome and the quote that decides it,
    or for not_a_notice the sentence where a search phrase is found; one that could not be read
    has its reason and no quote. The quote is in this company's filing and this document."""

    model_config = STRICT

    cik: Cik
    accession_no: AccessionNumber
    document_name: str
    text_rules: str  # the version of the rules that made the text the quote is counted in
    reading_rules: str  # the version of the rules that read the outcome and chose the quote
    outcome: NoticeOutcome | None
    not_read: NoticeUnread | None
    quote: TextLocator | None

    @model_validator(mode="after")
    def _read_or_not(self) -> NoticeReading:
        if (self.outcome is None) == (self.not_read is None):
            raise _refuse("outcome", "exactly one of an outcome and a reason")
        if (self.quote is None) != (self.outcome is None):
            raise _refuse("quote", "a quote exactly for a document read")
        return self

    @model_validator(mode="after")
    def _quote_fits(self) -> NoticeReading:
        quote = self.quote
        if quote is not None and (
            quote.cik != self.cik
            or quote.accession_no != self.accession_no
            or quote.document_name != self.document_name
        ):
            raise _refuse("quote", quote.document_name)
        return self
