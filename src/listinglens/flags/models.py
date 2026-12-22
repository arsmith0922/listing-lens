from __future__ import annotations

from datetime import date, timedelta
from itertools import pairwise
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, model_validator

from listinglens.core.errors import InputValidationError
from listinglens.domain.identifiers import Cik
from listinglens.flags.dates import years_before
from listinglens.issuer.models import FilesAs, FilingSource
from listinglens.routes.models import CitedFiling

# What the flags layer returns (D82): every red flag and context filing on or before a cutoff,
# each cited by filing, each flag kind with a fixed severity and nothing scored, and how the
# annual-report deadlines were checked. The company's own delisting is the outcome, never a flag.
# The 6-K exchange notices (D84) are two more flag kinds and two more context kinds, and the
# auditor changes and going-concern doubt (D87) two more flag kinds, with a detail, and one more
# context kind, with the auditor note beside them. A registration an SEC order declared abandoned
# (D96) is one more flag kind, naming every registration the order was found for.
STRICT = ConfigDict(frozen=True, strict=True, extra="forbid")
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
StopKind = Literal["form_15", "record_silent"]
# Who ended an auditor's engagement, or whose words a going-concern doubt is in (D87): one key.
Detail = Literal["dismissed", "resigned", "not_stated", "auditor_report", "company"]
NoteFactKind = Literal["business_address", "filer_category", "filer_forms"]
WINDOW_YEARS: Final = 3
# Every kind in its fixed order, so a count of zero shows a kind looked for and not found.
FLAG_KINDS: Final[tuple[FlagKind, ...]] = (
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
)
CONTEXT_KINDS: Final[tuple[ContextKind, ...]] = (
    "officer_change",
    "amended_periodic_report",
    "comment_letter",
    "comment_response",
    "listing_notice_matched",
    "exchange_notice_matched",
    "regained_compliance",
    "going_concern_alleviated",
)
SEVERITY: Final[dict[FlagKind, Severity]] = {
    "listing_notice": "high",
    "non_reliance": "high",
    "bankruptcy": "high",
    "missed_annual_report": "high",
    "exchange_struck_class": "high",
    "exchange_deficiency_notice": "high",
    "exchange_delisting_step": "high",
    "going_concern_doubt": "high",
    "registration_abandoned": "high",
    "late_filing_notice": "medium",
    "auditor_change": "medium",
    "reported_auditor_change": "medium",
    "obligation_triggered": "medium",
}
ITEM_KINDS: Final[frozenset[FlagKind]] = frozenset(
    {"listing_notice", "non_reliance", "bankruptcy", "auditor_change", "obligation_triggered"}
)
PERIOD_KINDS: Final[frozenset[FlagKind]] = frozenset(
    {"late_filing_notice", "missed_annual_report", "going_concern_doubt"}
)
# The kinds with a detail, and the values each may take (D87); every other kind's detail is null.
DETAILS: Final[dict[FlagKind, frozenset[Detail]]] = {
    "reported_auditor_change": frozenset({"dismissed", "resigned", "not_stated"}),
    "going_concern_doubt": frozenset({"auditor_report", "company"}),
}
# The auditor-change kinds the auditor note covers: an 8-K item 4.01 and a 6-K's report (D87).
AUDITOR_KINDS: Final[frozenset[FlagKind]] = frozenset({"auditor_change", "reported_auditor_change"})
NOTE_FACTS: Final[tuple[NoteFactKind, ...]] = ("business_address", "filer_category", "filer_forms")
# The context kinds that name the Form 25 a notice was filed within ten days of.
MATCHED_KINDS: Final[frozenset[ContextKind]] = frozenset(
    {"listing_notice_matched", "exchange_notice_matched"}
)


def _refuse(field: str, value: str) -> InputValidationError:
    return InputValidationError(field=field, value=value)


def first_day(cutoff: date) -> date:
    """The first day counted: the day after the cutoff's date three years earlier."""
    return years_before(cutoff, WINDOW_YEARS) + timedelta(days=1)


class Flag(BaseModel):
    """One red flag: dated by its filing, or for a missed annual report by the deadline that
    passed, when it cites the latest annual report for an earlier fiscal year."""

    model_config = STRICT

    kind: FlagKind
    severity: Severity
    on: date
    filing: CitedFiling
    item: str | None
    period: date | None
    report: CitedFiling | None
    detail: Detail | None = None
    file_numbers: tuple[str, ...] = ()  # the registrations an order was found for (D96)

    @model_validator(mode="after")
    def _parts_fit(self) -> Flag:
        missed = self.kind == "missed_annual_report"
        allowed = DETAILS.get(self.kind)
        fits = (
            self.severity == SEVERITY[self.kind]
            and (self.detail is None if allowed is None else self.detail in allowed)
            and (self.item is not None) == (self.kind in ITEM_KINDS)
            and bool(self.file_numbers) == (self.kind == "registration_abandoned")
            and len(set(self.file_numbers)) == len(self.file_numbers)
            and (self.period is None or self.kind in PERIOD_KINDS)
            and (self.period is not None or not missed)
            and (self.report is None or missed)
            and (missed or self.on == self.filing.filed_date)
            and (self.report is None or self.report.filed_date > self.on)
        )
        if not fits:
            raise _refuse("flag", self.kind)
        return self


class ContextEntry(BaseModel):
    """One context filing: counted and cited, never a flag. A 3.01 or a 6-K notice matched to a
    Form 25 names it."""

    model_config = STRICT

    kind: ContextKind
    filing: CitedFiling
    matched: CitedFiling | None
    matched_by: MatchedBy | None

    @model_validator(mode="after")
    def _match_fits(self) -> ContextEntry:
        named = self.kind in MATCHED_KINDS
        if (self.matched is not None) != named or (self.matched_by is not None) != named:
            raise _refuse("context", self.kind)
        return self


class Stop(BaseModel):
    """Why no later deadline is checked: a Form 15 (cited), or a record silent after a missed
    year (citing the company's last own filing)."""

    model_config = STRICT

    kind: StopKind
    filing: CitedFiling


class Deadlines(BaseModel):
    """How the annual-report deadlines were checked."""

    model_config = STRICT

    status: DeadlineStatus
    side: FilesAs | None
    fiscal_year_end: str | None  # MM-DD
    first_report: CitedFiling | None
    latest_report: CitedFiling | None
    cycle_changes: tuple[CitedFiling, ...]
    years_checked: int
    next_deadline: date | None
    stopped_by: Stop | None

    @model_validator(mode="after")
    def _status_fits(self) -> Deadlines:
        parts = (self.side, self.fiscal_year_end, self.first_report, self.latest_report)
        if self.status == "computed":
            fits = None not in parts and self.side != "no_deciding_filing"
            fits = fits and (self.next_deadline is None) == (self.stopped_by is not None)
        else:
            fits = parts == (None, None, None, None) and not self.cycle_changes
            fits = fits and self.years_checked == 0 and self.next_deadline is None
            fits = fits and self.stopped_by is None
        if not fits or self.years_checked < 0:
            raise _refuse("deadlines", self.status)
        return self


class NoteFact(BaseModel):
    """One record fact the auditor note rests on (D87): the place code, the category part, or
    foreign-issuer forms with the filing that decides them as of the cutoff."""

    model_config = STRICT

    fact: NoteFactKind
    value: str
    filing: FilingSource | None

    @model_validator(mode="after")
    def _filing_fits(self) -> NoteFact:
        if (self.filing is not None) != (self.fact == "filer_forms") or not self.value.strip():
            raise _refuse("note", self.fact)
        return self


class AuditorNote(BaseModel):
    """The note beside auditor-change flags for an issuer the record marks (D87): how many flags
    it covers and the facts it rests on, each once and in order, the category with the forms.
    It changes no flag, count, severity or score."""

    model_config = STRICT

    covers: int
    facts: tuple[NoteFact, ...]

    @model_validator(mode="after")
    def _facts_fit(self) -> AuditorNote:
        kinds = [fact.fact for fact in self.facts]
        fits = self.covers > 0 and bool(kinds) and kinds == sorted(set(kinds), key=NOTE_FACTS.index)
        fits = fits and ("filer_category" in kinds) == ("filer_forms" in kinds)
        if not fits:
            raise _refuse("note", str(self.covers))
        return self


class RedFlags(BaseModel):
    """Every flag and context filing on or before the cutoff, newest first, and the deadline
    facts. The window is from first_day to the cutoff; everything earlier is history. The
    auditor note, when set, covers exactly the auditor-change flags (D87)."""

    model_config = STRICT

    cik: Cik
    cutoff: date
    first_day: date
    flags: tuple[Flag, ...]
    context: tuple[ContextEntry, ...]
    deadlines: Deadlines
    auditor_note: AuditorNote | None = None

    @model_validator(mode="after")
    def _dates_fit(self) -> RedFlags:
        days = [flag.on for flag in self.flags]
        filed = [entry.filing.filed_date for entry in self.context]
        cited = [flag.filing for flag in self.flags] + [entry.filing for entry in self.context]
        fits = (
            self.first_day == first_day(self.cutoff)
            and all(later >= earlier for later, earlier in pairwise(days))
            and all(later >= earlier for later, earlier in pairwise(filed))
            and all(day <= self.cutoff for day in (*days, *filed))
            and all(filing.cik == self.cik for filing in cited)
            and (
                self.auditor_note is None
                or self.auditor_note.covers == sum(f.kind in AUDITOR_KINDS for f in self.flags)
            )
        )
        if not fits:
            raise _refuse("red_flags", self.cutoff.isoformat())
        return self

    def counted(self, day: date) -> bool:
        """Whether a day is in the window."""
        return self.first_day <= day <= self.cutoff
