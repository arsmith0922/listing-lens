from __future__ import annotations

from typing import Final, Literal, get_args

from pydantic import BaseModel, Field, model_validator

from listinglens.core.errors import InputValidationError
from listinglens.domain.warning import PassageUnread
from listinglens.tools import notices_text as n
from listinglens.tools import removal_text as r
from listinglens.tools import warnings_text as t
from listinglens.tools.echo import TOOL_CONFIG
from listinglens.tools.models_notices import LISTED, NoticeLookupStatus
from listinglens.tools.models_route import LookupFailure, LookupStatus
from listinglens.tools.models_structure import SecRecordCitationView
from listinglens.tools.route_text import LOOKUP_ERROR

# list_red_flags' auditor-change and going-concern searches (D87): what each search did, its
# mentions (the newest three, with their reasons), the documents it did not read to a reading,
# each passage quote, and the auditor note. A passage quote has PassageLocator's exact keys, so
# step 5 can copy it; it is filing text, marked as data. Counts are in documents: each fetched,
# read or not, counts against its limit (ruling 1), and a filing gives one reading.
Cite = SecRecordCitationView
AuditorReason = Literal[
    "ratification", "retelling", "conditional", "not_announcing", "letter", "no_change"
]  # fmt: skip
ConcernReason = Literal["hypothetical", "negated", "described", "earlier_report", "no_doubt"]
MentionReason = Literal[
    "ratification", "retelling", "conditional", "not_announcing", "letter", "no_change",
    "hypothetical", "negated", "described", "earlier_report", "no_doubt",
]  # fmt: skip
NoteFactKind = Literal["business_address", "filer_category", "filer_forms"]
AUDITOR_REASONS: Final[frozenset[str]] = frozenset(get_args(AuditorReason))
CONCERN_REASONS: Final[frozenset[str]] = frozenset(get_args(ConcernReason))
MENTIONED: Final = 3  # mentions listed per search; mentions_omitted counts the rest (ruling 8)
AUDITOR_FETCHED: Final = 10  # documents fetched at most per call, read or not
CONCERN_FETCHED: Final = 9  # 6 6-K documents and 3 annual reports


def _refuse(field: str, value: str) -> InputValidationError:
    return InputValidationError(field=field, value=value)


class PassageQuoteView(BaseModel):
    model_config = TOOL_CONFIG

    kind: Literal["passage"] = Field(description=t.PASSAGE_KIND)
    cik: str = Field(description=r.QUOTE_CIK)
    accession_no: str = Field(description=r.QUOTE_ACCESSION)
    document_name: str = Field(description=r.QUOTE_DOCUMENT)
    section_label: str = Field(description=t.PASSAGE_SECTION)
    anchor_text: str = Field(description=r.QUOTE_ANCHOR)
    byte_start: int = Field(description=t.BYTE_START)
    byte_end: int = Field(description=t.BYTE_END)
    char_start: int = Field(description=t.PASSAGE_START)
    char_end: int = Field(description=r.QUOTE_END)


def held(quote: PassageQuoteView, filing: Cite) -> bool:
    """Whether the quote is from this filing of this company."""
    return quote.cik == filing.cik and quote.accession_no == filing.accession_no


class WarningMentionView(BaseModel):
    model_config = TOOL_CONFIG

    filing: Cite = Field(description=t.MENTION_FILING)
    reason: MentionReason = Field(description=t.MENTION_REASON)
    quote: PassageQuoteView = Field(description=t.MENTION_QUOTE)
    auditor_letter: str | None = Field(description=t.MENTION_LETTER)

    @model_validator(mode="after")
    def _quote_fits(self) -> WarningMentionView:
        if not held(self.quote, self.filing):
            raise _refuse("mentions", self.quote.accession_no)
        return self


class WarningLookupView(BaseModel):
    model_config = TOOL_CONFIG

    status: NoticeLookupStatus = Field(description=t.LOOKUP_STATUS)
    filing: Cite | None = Field(description=t.LOOKUP_FILING)
    accession_no: str | None = Field(description=n.LOOKUP_ACCESSION)
    document: str | None = Field(description=t.LOOKUP_DOCUMENT)
    error: LookupFailure | None = Field(description=LOOKUP_ERROR)
    not_read: PassageUnread | None = Field(description=t.LOOKUP_NOT_READ)

    @model_validator(mode="after")
    def _status_fits(self) -> WarningLookupView:
        """A filing cited unless the record holds none, the accession alone when it does not, the
        document for every other status, the error exactly when unavailable, and the reason
        exactly when not_read."""
        outside = self.status == "not_in_record"
        fits = (self.filing is None) == outside and (self.accession_no is not None) == outside
        fits = fits and (self.document is None) == outside
        fits = fits and (self.error is not None) == (self.status == "unavailable")
        fits = fits and (self.not_read is not None) == (self.status == "not_read")
        if not fits:
            raise _refuse("warning_lookups", self.status)
        return self


def _listed(lookups: tuple[WarningLookupView, ...], status: NoticeLookupStatus) -> int:
    return sum(lookup.status == status for lookup in lookups)


class _Counts(BaseModel):
    """The counts both searches share, in documents but for readings, which counts filings."""

    model_config = TOOL_CONFIG

    error: LookupFailure | None = Field(description=LOOKUP_ERROR)
    truncated: bool = Field(description=n.TRUNCATED)
    matched: int = Field(description=t.MATCHED)
    read: int = Field(description=t.READ)
    after_decision: int = Field(description=t.AFTER_DECISION)
    limit_reached: int = Field(description=t.LIMIT_REACHED)
    not_in_record: int = Field(description=n.NOT_IN_RECORD)
    readings: int = Field(description=t.READINGS)
    text_rules: str | None = Field(description=n.TEXT_RULES)
    reading_rules: str | None = Field(description=n.READING_RULES)
    mentions: tuple[WarningMentionView, ...] = Field(description=t.MENTIONS)
    mentions_omitted: int = Field(description=t.MENTIONS_OMITTED)
    lookups: tuple[WarningLookupView, ...] = Field(description=t.LOOKUPS)

    def listed(self, status: NoticeLookupStatus) -> int:
        return _listed(self.lookups, status)

    def _fits(self, status: LookupStatus, reasons: frozenset[str], most: int) -> bool:
        """Nothing but the failure unless the search ran. When it ran: every document matched is
        read, unavailable, after a decision or past the limit; at most the limit fetched; the
        rules shown exactly when one was read; the mentions the newest three, newest first,
        with their search's reasons; and the lookups listed as notice_search lists them."""
        counts = [self.matched, self.read, self.after_decision, self.limit_reached]
        counts += [self.not_in_record, self.readings, self.mentions_omitted]
        rules = (self.text_rules, self.reading_rules)
        if status != "read":
            fits = not any(counts) and rules == (None, None) and not self.lookups
            fits = fits and not self.mentions and not self.truncated
            return fits and (self.error is not None) == (status == "unavailable")
        unavailable = self.listed("unavailable")
        fits = self.error is None and min(counts) >= 0
        fits = fits and self.read + unavailable + self.after_decision + self.limit_reached == (
            self.matched
        )
        fits = fits and self.read + unavailable <= most
        fits = fits and all((rule is None) == (self.read == 0) for rule in rules)
        fits = fits and self.listed("not_read") <= self.readings <= self.read
        fits = fits and self.listed("limit_reached") == min(self.limit_reached, LISTED)
        fits = fits and self.listed("not_in_record") == min(self.not_in_record, LISTED)
        days = [mention.filing.filed_date for mention in self.mentions]
        dated = [day for day in days if day is not None]
        fits = fits and len(dated) == len(days) and dated == sorted(dated, reverse=True)
        fits = fits and len(days) == min(MENTIONED, len(days) + self.mentions_omitted)
        return fits and all(mention.reason in reasons for mention in self.mentions)


class AuditorSearchView(_Counts):
    status: LookupStatus = Field(description=t.AUDITOR_STATUS)

    @model_validator(mode="after")
    def _counts_are_whole(self) -> AuditorSearchView:
        if not self._fits(self.status, AUDITOR_REASONS, AUDITOR_FETCHED):
            raise _refuse("auditor_search", self.status)
        return self


class GoingConcernSearchView(_Counts):
    status: LookupStatus = Field(description=t.CONCERN_STATUS)
    alleviations_beside: int = Field(description=t.ALLEVIATIONS_BESIDE)

    @model_validator(mode="after")
    def _counts_are_whole(self) -> GoingConcernSearchView:
        """As the auditor search's, no mention names a letter, and an alleviation beside a flag
        is one of the filings read."""
        fits = self._fits(self.status, CONCERN_REASONS, CONCERN_FETCHED)
        fits = fits and all(mention.auditor_letter is None for mention in self.mentions)
        fits = fits and 0 <= self.alleviations_beside <= self.readings
        if not fits:
            raise _refuse("going_concern_search", self.status)
        return self


class NoteFactView(BaseModel):
    model_config = TOOL_CONFIG

    fact: NoteFactKind = Field(description=t.NOTE_FACT)
    value: str = Field(description=t.NOTE_VALUE)
    cite: Cite = Field(description=t.NOTE_CITE)

    @model_validator(mode="after")
    def _cite_fits(self) -> NoteFactView:
        """The address and the category cite their own field, the forms their deciding filing."""
        wanted = "filing" if self.fact == "filer_forms" else self.fact
        if self.cite.field != wanted:
            raise _refuse("auditor_note", self.fact)
        return self


class AuditorNoteView(BaseModel):
    model_config = TOOL_CONFIG

    text: str = Field(default=t.NOTE_TEXT, description=t.NOTE_TEXT_FIELD)
    covers: int = Field(description=t.NOTE_COVERS)
    facts: tuple[NoteFactView, ...] = Field(description=t.NOTE_FACTS)

    @model_validator(mode="after")
    def _facts_fit(self) -> AuditorNoteView:
        """The fixed text, a positive count, and each fact once, in order, the category with the
        forms."""
        kinds = [fact.fact for fact in self.facts]
        order = list(get_args(NoteFactKind))
        fits = self.text == t.NOTE_TEXT and self.covers > 0 and bool(kinds)
        fits = fits and kinds == sorted(set(kinds), key=order.index)
        fits = fits and ("filer_category" in kinds) == ("filer_forms" in kinds)
        if not fits:
            raise _refuse("auditor_note", str(self.covers))
        return self


def auditor_fits(search: AuditorSearchView, flagged: int) -> bool:
    """Every filing the auditor search read is a reported_auditor_change flag, a mention listed
    or omitted, or a lookup not_read (D87)."""
    shown = len(search.mentions) + search.mentions_omitted + search.listed("not_read")
    return flagged + shown == search.readings


def concern_fits(search: GoingConcernSearchView, flagged: int, alleviated: int) -> bool:
    """The same for the going-concern search, an alleviation beside a flag counted once."""
    shown = len(search.mentions) + search.mentions_omitted + search.listed("not_read")
    entries = alleviated - search.alleviations_beside
    return entries >= 0 and flagged + entries + shown == search.readings
