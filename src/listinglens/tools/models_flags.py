from __future__ import annotations

from datetime import date
from typing import Annotated, Final, Literal, get_args

from pydantic import BaseModel, Field, model_validator

from listinglens.core.errors import InputValidationError
from listinglens.tools import flags_text as t
from listinglens.tools.echo import TOOL_CONFIG, ResultBase
from listinglens.tools.models_abandonment import AbandonmentLookupView, orders_fit
from listinglens.tools.models_notices import MentionView, NoticeSearchView
from listinglens.tools.models_removal import Form25LookupView, QuoteView
from listinglens.tools.models_route import IpoHeaderLookupView
from listinglens.tools.models_structure import SecRecordCitationView
from listinglens.tools.models_warnings import (
    AuditorNoteView,
    AuditorSearchView,
    GoingConcernSearchView,
    PassageQuoteView,
    auditor_fits,
    concern_fits,
)

# The result of list_red_flags (D82): the flags layer's answer as of today, every filing cited in
# D77's sec_record shape, the window's flags never capped, the history and the context cited up
# to their caps with every count whole, and the IPO header and Form 25 lookups that decide which
# Form 25 is read. The literals are the flags layer's, declared again here because only the
# projection and the service may import flags/; a test pins each one to the layer's. Since D84 the
# 6-K kinds carry the quote of the reading they come from, and the notice search is shown whole;
# since D87 the auditor-change and going-concern kinds carry a passage quote and a detail, their
# searches are shown, and the auditor note sits beside them. Since D96 the abandonment searches
# are shown too, and each order they found is one flag.
FlagKind = Literal[
    "listing_notice",
    "non_reliance",
    "bankruptcy",
    "missed_annual_report",
    "exchange_struck_class",
    "exchange_deficiency_notice",
    "exchange_delisting_step",
    "going_concern_doubt",
    "registration_abandoned",
    "late_filing_notice",
    "auditor_change",
    "reported_auditor_change",
    "obligation_triggered",
]
Severity = Literal["high", "medium"]
ContextKind = Literal[
    "officer_change",
    "amended_periodic_report",
    "comment_letter",
    "comment_response",
    "listing_notice_matched",
    "exchange_notice_matched",
    "regained_compliance",
    "going_concern_alleviated",
]
MatchedBy = Literal["exchange_transfer", "class_removal", "own_delisting"]
DeadlineStatus = Literal["computed", "no_annual_report", "forty_f_filer", "no_deciding_filing"]
Side = Literal["domestic_forms", "foreign_issuer_forms"]
StopKind = Literal["form_15", "record_silent"]
Detail = Literal["dismissed", "resigned", "not_stated", "auditor_report", "company"]
QuoteKind = Literal["text", "passage"]
Cite = SecRecordCitationView
Quote = Annotated[QuoteView | PassageQuoteView, Field(discriminator="kind")]
# The kinds a 6-K notice reading gives (D84), each with a text quote; and since D87 every kind a
# reading gives, each with its reading's quote of its kind, a passage quote from an
# auditor-change or going-concern reading. No other kind has a quote.
QUOTED_FLAGS: Final[frozenset[FlagKind]] = frozenset(
    {"exchange_deficiency_notice", "exchange_delisting_step"}
)
QUOTED_CONTEXT: Final[frozenset[ContextKind]] = frozenset(
    {"exchange_notice_matched", "regained_compliance"}
)
FLAG_QUOTES: Final[dict[FlagKind, QuoteKind]] = {
    "exchange_deficiency_notice": "text",
    "exchange_delisting_step": "text",
    "going_concern_doubt": "passage",
    "reported_auditor_change": "passage",
}
CONTEXT_QUOTES: Final[dict[ContextKind, QuoteKind]] = {
    "exchange_notice_matched": "text",
    "regained_compliance": "text",
    "going_concern_alleviated": "passage",
}
# The kinds with a detail, and the values each may take (D87); every other kind's detail is null.
DETAILS: Final[dict[FlagKind, frozenset[Detail]]] = {
    "reported_auditor_change": frozenset({"dismissed", "resigned", "not_stated"}),
    "going_concern_doubt": frozenset({"auditor_report", "company"}),
}


def _refuse(field: str, value: str) -> InputValidationError:
    return InputValidationError(field=field, value=value)


def _quoted(quote: QuoteView | PassageQuoteView | None, filing: Cite, wanted: str | None) -> bool:
    """A quote exactly when wanted, of the kind wanted, from this filing of this company."""
    if quote is None:
        return wanted is None
    held = quote.cik == filing.cik and quote.accession_no == filing.accession_no
    return quote.kind == wanted and held


class FlagWindowView(BaseModel):
    model_config = TOOL_CONFIG

    first_day: date = Field(description=t.FIRST_DAY)
    last_day: date = Field(description=t.LAST_DAY)


class FlagView(BaseModel):
    model_config = TOOL_CONFIG

    kind: FlagKind = Field(description=t.FLAG_KIND)
    severity: Severity = Field(description=t.SEVERITY)
    on: date = Field(description=t.ON)
    filing: Cite = Field(description=t.FLAG_FILING)
    item: str | None = Field(description=t.ITEM)
    period: date | None = Field(description=t.PERIOD)
    report: Cite | None = Field(description=t.REPORT)
    detail: Detail | None = Field(description=t.DETAIL)
    auditor_letter: str | None = Field(description=t.AUDITOR_LETTER)
    quote: Quote | None = Field(description=t.FLAG_QUOTE)
    file_numbers: tuple[str, ...] = Field(description=t.FILE_NUMBERS)

    @model_validator(mode="after")
    def _quote_fits(self) -> FlagView:
        """The quote its kind takes, the detail its kind allows, a letter only beside a reported
        auditor change (D87), and file numbers exactly for an abandoned registration (D96)."""
        allowed = DETAILS.get(self.kind)
        fits = _quoted(self.quote, self.filing, FLAG_QUOTES.get(self.kind))
        fits = fits and (self.detail is None if allowed is None else self.detail in allowed)
        fits = fits and (self.auditor_letter is None or self.kind == "reported_auditor_change")
        fits = fits and bool(self.file_numbers) == (self.kind == "registration_abandoned")
        if not fits:
            raise _refuse("flags", self.kind)
        return self


class FlagCountView(BaseModel):
    model_config = TOOL_CONFIG

    kind: FlagKind = Field(description=t.COUNT_KIND)
    severity: Severity = Field(description=t.COUNT_SEVERITY)
    in_window: int = Field(description=t.IN_WINDOW)
    before_window: int = Field(description=t.BEFORE_WINDOW)
    looked_for: bool = Field(description=t.LOOKED_FOR)


class ContextEntryView(BaseModel):
    model_config = TOOL_CONFIG

    filing: Cite = Field(description=t.ENTRY_FILING)
    matched: Cite | None = Field(description=t.MATCHED)
    matched_by: MatchedBy | None = Field(description=t.MATCHED_BY)
    quote: Quote | None = Field(description=t.ENTRY_QUOTE)


class ContextKindView(BaseModel):
    model_config = TOOL_CONFIG

    kind: ContextKind = Field(description=t.CONTEXT_KIND)
    in_window: int = Field(description=t.IN_WINDOW)
    before_window: int = Field(description=t.BEFORE_WINDOW)
    cited: tuple[ContextEntryView, ...] = Field(description=t.CITED)
    omitted: int = Field(description=t.OMITTED)

    @model_validator(mode="after")
    def _count_is_whole(self) -> ContextKindView:
        """The count is whole, and each cited entry carries a quote of its own filing, of its
        kind's kind, exactly when its kind comes from a reading (D84, D87)."""
        quoted = CONTEXT_QUOTES.get(self.kind)
        fits = all(_quoted(entry.quote, entry.filing, quoted) for entry in self.cited)
        if not fits or self.omitted < 0 or len(self.cited) + self.omitted != self.in_window:
            raise _refuse("context", self.kind)
        return self


class StopView(BaseModel):
    model_config = TOOL_CONFIG

    kind: StopKind = Field(description=t.STOP_KIND)
    filing: Cite = Field(description=t.STOP_FILING)


class DeadlinesView(BaseModel):
    model_config = TOOL_CONFIG

    status: DeadlineStatus = Field(description=t.STATUS)
    side: Side | None = Field(description=t.SIDE)
    fiscal_year_end: str | None = Field(description=t.FISCAL_YEAR_END)
    first_annual_report: Cite | None = Field(description=t.FIRST_ANNUAL_REPORT)
    latest_annual_report: Cite | None = Field(description=t.LATEST_ANNUAL_REPORT)
    cycle_changes: tuple[Cite, ...] = Field(description=t.CYCLE_CHANGES)
    years_checked: int = Field(description=t.YEARS_CHECKED)
    next_deadline: date | None = Field(description=t.NEXT_DEADLINE)
    stopped_by: StopView | None = Field(description=t.STOPPED_BY)

    @model_validator(mode="after")
    def _status_fits(self) -> DeadlinesView:
        parts = (self.side, self.fiscal_year_end, self.first_annual_report)
        if self.status == "computed":
            fits = None not in parts and self.latest_annual_report is not None
            fits = fits and (self.next_deadline is None) == (self.stopped_by is not None)
        else:
            fits = parts == (None, None, None) and self.latest_annual_report is None
            fits = fits and not self.cycle_changes and self.years_checked == 0
            fits = fits and self.next_deadline is None and self.stopped_by is None
        if not fits:
            raise _refuse("deadlines", self.status)
        return self


class ListRedFlagsResult(ResultBase):
    scope_note: str = Field(default=t.SCOPE_NOTE, description=t.RESULT_SCOPE_NOTE)
    cutoff: date = Field(description=t.CUTOFF)
    window: FlagWindowView = Field(description=t.WINDOW)
    flags: tuple[FlagView, ...] = Field(description=t.FLAGS)
    flag_counts: tuple[FlagCountView, ...] = Field(description=t.FLAG_COUNTS)
    history: tuple[FlagView, ...] = Field(description=t.HISTORY)
    history_omitted: int = Field(description=t.HISTORY_OMITTED)
    context: tuple[ContextKindView, ...] = Field(description=t.CONTEXT)
    deadlines: DeadlinesView = Field(description=t.DEADLINES)
    ipo_header_lookup: IpoHeaderLookupView = Field(description=t.IPO_HEADER_LOOKUP)
    form25_lookups: tuple[Form25LookupView, ...] = Field(description=t.FORM25_LOOKUPS)
    abandonment_lookups: tuple[AbandonmentLookupView, ...] = Field(
        description=t.ABANDONMENT_LOOKUPS
    )
    mentions: tuple[MentionView, ...] = Field(description=t.MENTIONS)
    notice_search: NoticeSearchView = Field(description=t.NOTICE_SEARCH)
    auditor_search: AuditorSearchView = Field(description=t.AUDITOR_SEARCH)
    going_concern_search: GoingConcernSearchView = Field(description=t.GOING_CONCERN_SEARCH)
    auditor_note: AuditorNoteView | None = Field(description=t.AUDITOR_NOTE)

    @model_validator(mode="after")
    def _counts_are_whole(self) -> ListRedFlagsResult:
        """The cutoff is evaluated_on (D46); every kind is listed once in its fixed order; the
        counts are whole: every flag in the window shown, and every one before it counted whether
        cited or not; and the counts each search reads are that search's (D84, D87)."""
        counts = self.flag_counts
        fits = (
            self.cutoff == self.evaluated_on == self.window.last_day
            and tuple(count.kind for count in counts) == get_args(FlagKind)
            and tuple(kind.kind for kind in self.context) == get_args(ContextKind)
            and sum(count.in_window for count in counts) == len(self.flags)
            and sum(count.before_window for count in counts)
            == len(self.history) + self.history_omitted
            and self.history_omitted >= 0
        )
        fits = fits and self._notices_fit() and self._warnings_fit() and self._orders_fit()
        if not fits:
            raise _refuse("list_red_flags", self.cutoff.isoformat())
        return self

    def _total(self, kind: FlagKind | ContextKind) -> int:
        """A flag or context kind's count, in the window and before it."""
        flags = sum(c.in_window + c.before_window for c in self.flag_counts if c.kind == kind)
        return flags + sum(k.in_window + k.before_window for k in self.context if k.kind == kind)

    def _notices_fit(self) -> bool:
        """looked_for is false exactly for a failed search's own kinds; and every 6-K the notice
        search read is one of its four kinds' counts, a mention, or a lookup not_read."""
        failed = {
            "reported_auditor_change": self.auditor_search.status == "unavailable",
            "going_concern_doubt": self.going_concern_search.status == "unavailable",
            "registration_abandoned": any(s.status != "read" for s in self.abandonment_lookups),
        } | dict.fromkeys(QUOTED_FLAGS, self.notice_search.status == "unavailable")
        if any(c.looked_for == failed.get(c.kind, False) for c in self.flag_counts):
            return False
        kinds: tuple[FlagKind | ContextKind, ...] = (
            *sorted(QUOTED_FLAGS),
            "exchange_notice_matched",
            "regained_compliance",
        )
        terms = sum(self._total(kind) for kind in kinds)
        search = self.notice_search
        return terms + len(self.mentions) + search.listed("not_read") == search.read

    def _warnings_fit(self) -> bool:
        """Every filing each new search read is one of its kinds' counts, a mention or a lookup
        not_read; and the note covers exactly the auditor-change flags (D87)."""
        flagged = self._total("reported_auditor_change")
        doubted = self._total("going_concern_doubt")
        alleviated = self._total("going_concern_alleviated")
        fits = auditor_fits(self.auditor_search, flagged)
        fits = fits and concern_fits(self.going_concern_search, doubted, alleviated)
        note = self.auditor_note
        return fits and (note is None or note.covers == flagged + self._total("auditor_change"))

    def _orders_fit(self) -> bool:
        """Each order the abandonment searches found is one flag, counted once (D96)."""
        flags = [f for f in (*self.flags, *self.history) if f.kind == "registration_abandoned"]
        shown = {flag.filing.accession_no: flag.file_numbers for flag in flags}
        return orders_fit(self.abandonment_lookups, self._total("registration_abandoned"), shown)
