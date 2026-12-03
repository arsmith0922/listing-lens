from __future__ import annotations

from typing import Final, Literal

from pydantic import BaseModel, Field, model_validator

from listinglens.core.errors import InputValidationError
from listinglens.domain.notice import NoticeUnread
from listinglens.tools import notices_text as t
from listinglens.tools.echo import TOOL_CONFIG
from listinglens.tools.models_removal import QuoteView
from listinglens.tools.models_route import LookupFailure, LookupStatus
from listinglens.tools.models_structure import SecRecordCitationView
from listinglens.tools.route_text import LOOKUP_ERROR

# list_red_flags' 6-K notice search (D84): what the search did, each 6-K it matched but did not
# read to an outcome, and the mentions, each with its quote. A quote has TextLocator's exact keys,
# as a Form 25's does (D81), so step 5 can copy it; it is filing text, marked as data. The search
# window can match hundreds of filings, so the limit_reached and not_in_record lookups list at most
# ten each, and their counts stay whole.
NoticeLookupStatus = Literal["limit_reached", "unavailable", "not_read", "not_in_record"]
LISTED: Final = 10  # limit_reached and not_in_record lookups listed; the counts stay whole
Cite = SecRecordCitationView


def _refuse(field: str, value: str) -> InputValidationError:
    return InputValidationError(field=field, value=value)


def held_to(quote: QuoteView, filing: Cite) -> bool:
    """Whether the quote is from this filing of this company."""
    return quote.cik == filing.cik and quote.accession_no == filing.accession_no


class MentionView(BaseModel):
    model_config = TOOL_CONFIG

    filing: Cite = Field(description=t.MENTION_FILING)
    quote: QuoteView = Field(description=t.MENTION_QUOTE)

    @model_validator(mode="after")
    def _quote_fits(self) -> MentionView:
        if not held_to(self.quote, self.filing):
            raise _refuse("mentions", self.quote.accession_no)
        return self


class NoticeLookupView(BaseModel):
    model_config = TOOL_CONFIG

    status: NoticeLookupStatus = Field(description=t.LOOKUP_STATUS)
    filing: Cite | None = Field(description=t.LOOKUP_FILING)
    accession_no: str | None = Field(description=t.LOOKUP_ACCESSION)
    document: str | None = Field(description=t.LOOKUP_DOCUMENT)
    error: LookupFailure | None = Field(description=LOOKUP_ERROR)
    not_read: NoticeUnread | None = Field(description=t.LOOKUP_NOT_READ)

    @model_validator(mode="after")
    def _status_fits(self) -> NoticeLookupView:
        """A filing cited unless the record holds none, the accession alone when it does not, the
        document for one fetched or failed, the error exactly when unavailable, and the reason
        exactly when not_read."""
        outside = self.status == "not_in_record"
        fits = (self.filing is None) == outside and (self.accession_no is not None) == outside
        fits = fits and (self.document is not None) == (self.status in ("unavailable", "not_read"))
        fits = fits and (self.error is not None) == (self.status == "unavailable")
        fits = fits and (self.not_read is not None) == (self.status == "not_read")
        if not fits:
            raise _refuse("notice_lookups", self.status)
        return self


class NoticeSearchView(BaseModel):
    model_config = TOOL_CONFIG

    status: LookupStatus = Field(description=t.SEARCH_STATUS)
    error: LookupFailure | None = Field(description=LOOKUP_ERROR)
    truncated: bool = Field(description=t.TRUNCATED)
    matched: int = Field(description=t.MATCHED)
    read: int = Field(description=t.READ)
    limit_reached: int = Field(description=t.LIMIT_REACHED)
    not_in_record: int = Field(description=t.NOT_IN_RECORD)
    text_rules: str | None = Field(description=t.TEXT_RULES)
    reading_rules: str | None = Field(description=t.READING_RULES)
    notice_lookups: tuple[NoticeLookupView, ...] = Field(description=t.NOTICE_LOOKUPS)

    def listed(self, status: NoticeLookupStatus) -> int:
        return sum(lookup.status == status for lookup in self.notice_lookups)

    @model_validator(mode="after")
    def _counts_are_whole(self) -> NoticeSearchView:
        """Nothing but the failure when the search was not needed or failed. When it ran: every
        6-K matched is read, limit_reached or unavailable; the rules are shown exactly when one
        was read; and every unavailable and not_read one is listed, with up to ten of each of the
        other two."""
        counts = (self.matched, self.read, self.limit_reached, self.not_in_record)
        rules = (self.text_rules, self.reading_rules)
        if self.status != "read":
            fits = counts == (0, 0, 0, 0) and rules == (None, None) and not self.notice_lookups
            fits = fits and not self.truncated
            fits = fits and (self.error is not None) == (self.status == "unavailable")
        else:
            # A negative count is refused too: by its listed count, by "not_read at most read",
            # or, for matched, by the sum.
            fits = self.error is None
            fits = fits and self.read + self.limit_reached + self.listed("unavailable") == (
                self.matched
            )
            fits = fits and all((rule is None) == (self.read == 0) for rule in rules)
            fits = fits and self.listed("not_read") <= self.read
            fits = fits and self.listed("limit_reached") == min(self.limit_reached, LISTED)
            fits = fits and self.listed("not_in_record") == min(self.not_in_record, LISTED)
        if not fits:
            raise _refuse("notice_search", self.status)
        return self
