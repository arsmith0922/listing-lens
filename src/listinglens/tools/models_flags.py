from __future__ import annotations

from datetime import date
from typing import Literal, get_args

from pydantic import BaseModel, Field, model_validator

from listinglens.core.errors import InputValidationError
from listinglens.tools import flags_text as t
from listinglens.tools.echo import TOOL_CONFIG, ResultBase
from listinglens.tools.models_removal import Form25LookupView
from listinglens.tools.models_route import IpoHeaderLookupView
from listinglens.tools.models_structure import SecRecordCitationView

# The result of list_red_flags (D82): the flags layer's answer as of today, every filing cited in
# D77's sec_record shape, the window's flags never capped, the history and the context cited up
# to their caps with every count whole, and the IPO header and Form 25 lookups that decide which
# Form 25 is read. The literals are the flags layer's, declared again here because only the
# projection and the service may import flags/; a test pins each one to the layer's.
FlagKind = Literal[
    "listing_notice",
    "non_reliance",
    "bankruptcy",
    "missed_annual_report",
    "exchange_struck_class",
    "exchange_deficiency_notice",
    "exchange_delisting_step",
    "late_filing_notice",
    "auditor_change",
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
]
MatchedBy = Literal["exchange_transfer", "class_removal", "own_delisting"]
DeadlineStatus = Literal["computed", "no_annual_report", "forty_f_filer", "no_deciding_filing"]
Side = Literal["domestic_forms", "foreign_issuer_forms"]
StopKind = Literal["form_15", "record_silent"]
Cite = SecRecordCitationView


def _refuse(field: str, value: str) -> InputValidationError:
    return InputValidationError(field=field, value=value)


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


class FlagCountView(BaseModel):
    model_config = TOOL_CONFIG

    kind: FlagKind = Field(description=t.COUNT_KIND)
    severity: Severity = Field(description=t.COUNT_SEVERITY)
    in_window: int = Field(description=t.IN_WINDOW)
    before_window: int = Field(description=t.BEFORE_WINDOW)


class ContextEntryView(BaseModel):
    model_config = TOOL_CONFIG

    filing: Cite = Field(description=t.ENTRY_FILING)
    matched: Cite | None = Field(description=t.MATCHED)
    matched_by: MatchedBy | None = Field(description=t.MATCHED_BY)


class ContextKindView(BaseModel):
    model_config = TOOL_CONFIG

    kind: ContextKind = Field(description=t.CONTEXT_KIND)
    in_window: int = Field(description=t.IN_WINDOW)
    before_window: int = Field(description=t.BEFORE_WINDOW)
    cited: tuple[ContextEntryView, ...] = Field(description=t.CITED)
    omitted: int = Field(description=t.OMITTED)

    @model_validator(mode="after")
    def _count_is_whole(self) -> ContextKindView:
        if self.omitted < 0 or len(self.cited) + self.omitted != self.in_window:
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

    @model_validator(mode="after")
    def _counts_are_whole(self) -> ListRedFlagsResult:
        """The cutoff is evaluated_on (D46); every kind is listed once in its fixed order; and
        the counts are whole: every flag in the window shown, and every one before it counted
        whether cited or not."""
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
        if not fits:
            raise _refuse("list_red_flags", self.cutoff.isoformat())
        return self
