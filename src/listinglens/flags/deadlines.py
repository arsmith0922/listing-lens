from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta
from itertools import pairwise
from typing import Final, Literal, NamedTuple

from listinglens.domain.filing import FilingRef
from listinglens.flags import forms as ff
from listinglens.flags.dates import months_after, years_after
from listinglens.flags.items import Key
from listinglens.flags.models import SEVERITY, Deadlines, Flag, Stop
from listinglens.issuer.models import IssuerStructure
from listinglens.routes import events as ev
from listinglens.routes import forms

# The missed annual-report deadline (D82), never flagged early. The deadline for a fiscal year
# ending on Y is the most lenient the rules allow: Y plus 90 days for a domestic filer; plus four
# months for a foreign one, or six for a year ending before 2011-12-15 (Release 33-8959); 45 days
# more when that date falls from 2020-03-01 to 2020-07-01 (the SEC's order of 2020-03-25); then 15
# days (Rule 12b-25), whether or not a notice was filed; then 14 days for weekends, holidays and a
# 52- or 53-week year. A year is checked only once its deadline is before the cutoff.
Side = Literal["domestic_forms", "foreign_issuer_forms"]
DOMESTIC: Final = timedelta(days=90)
FOUR_MONTHS_FROM: Final = date(2011, 12, 15)
RELIEF_FROM, RELIEF_TO = date(2020, 3, 1), date(2020, 7, 1)
RELIEF: Final = timedelta(days=45)
EXTENSION: Final = timedelta(days=15)
MARGIN: Final = timedelta(days=14)
SAME_YEAR: Final = timedelta(days=7)  # a 52- or 53-week year ends within a week of its date
Report = tuple[date, FilingRef]  # an annual or transition report, by its period


class Found(NamedTuple):
    facts: Deadlines
    missed: list[tuple[Key, Flag]]


def deadline(year_end: date, side: Side) -> date:
    if side == "domestic_forms":
        due = year_end + DOMESTIC
    else:
        due = months_after(year_end, 4 if year_end >= FOUR_MONTHS_FROM else 6)
    if RELIEF_FROM <= due <= RELIEF_TO:
        due += RELIEF
    return due + EXTENSION + MARGIN


def side_of(facts: IssuerStructure) -> Side | None:
    """D77's side at the cutoff, and the foreign one, the more lenient, for a company that has
    filed both ways."""
    filer = facts.filer_forms
    if filer.files_as == "no_deciding_filing":
        return None
    if filer.files_as == "foreign_issuer_forms" or filer.other_side is not None:
        return "foreign_issuer_forms"
    return "domestic_forms"


def _reports(counted: Sequence[FilingRef]) -> list[Report]:
    """The annual and transition reports with a period, in period order; of two whose periods
    are within a week, only the first filed."""
    found = sorted(
        (
            (ref.report_date, ref)
            for ref in counted
            if ref.form_type in ff.ANNUAL | ff.TRANSITION and ref.report_date is not None
        ),
        key=lambda pair: (pair[0], ev.order(pair[1])),
    )
    kept: list[Report] = []
    for period, ref in found:
        if kept and period - kept[-1][0] <= SAME_YEAR:
            if ev.order(ref) < ev.order(kept[-1][1]):
                kept[-1] = (period, ref)
            continue
        kept.append((period, ref))
    return kept


def _off_cycle(last: date, period: date) -> bool:
    """Whether the period ends more than a week from every anniversary of the last one."""
    years = period.year - last.year
    return all(
        abs(period - years_after(last, n)) > SAME_YEAR for n in (years - 1, years, years + 1)
    )


def _cycles(reports: list[Report]) -> list[list[Report]]:
    """The reports split where a transition report or a changed year end starts a new cycle."""
    cycles = [[reports[0]]]
    for period, ref in reports[1:]:
        if ref.form_type in ff.TRANSITION or _off_cycle(cycles[-1][-1][0], period):
            cycles.append([(period, ref)])
        else:
            cycles[-1].append((period, ref))
    return cycles


class _Walk:
    """The due years in order, each checked against its report, until a stop."""

    def __init__(
        self, counted: Sequence[FilingRef], reports: list[Report], cutoff: date, side: Side
    ) -> None:
        self.counted, self.reports, self.cutoff, self.side = counted, reports, cutoff, side
        self.form15 = ev.first(counted, lambda ref: ref.form_type in forms.DEREGISTRATIONS)
        self.cycles = _cycles(reports)
        self.missed: list[tuple[Key, Flag]] = []
        self.checked = 0
        self.stop: Stop | None = None

    def due(self, day: date) -> bool:
        return day < self.cutoff and (self.form15 is None or day < self.form15.filed_date)

    def _check(self, year_end: date, report: FilingRef | None = None) -> bool:
        """One due year, missed unless its report came by its deadline; False when the walk stops.
        A missed year whose report has not come, after which the record holds none of the
        company's own filings, is flagged and stops the walk: the record has fallen silent."""
        day = deadline(year_end, self.side)
        self.checked += 1
        if report is not None and report.filed_date <= day:
            return True
        prior = [ref for period, ref in self.reports if period < year_end - SAME_YEAR][-1]
        flag = Flag(
            kind="missed_annual_report",
            severity=SEVERITY["missed_annual_report"],
            on=day,
            filing=ev.cite(prior),
            item=None,
            period=year_end,
            report=None if report is None else ev.cite(report),
        )
        self.missed.append(((day, ev.order(prior)), flag))
        own = [ref for ref in self.counted if ref.form_type in ff.OWN]
        if report is None and not any(ref.filed_date > day for ref in own):
            self.stop = Stop(kind="record_silent", filing=ev.cite(own[-1]))
        return self.stop is None

    def run(self) -> date | None:
        """Walk every cycle; the next deadline not yet due, or None after a stop."""
        for index, cycle in enumerate(self.cycles):
            for (last, _), (period, ref) in pairwise(cycle):
                year_end = years_after(last, 1)
                while period - year_end > SAME_YEAR:
                    if self.due(deadline(year_end, self.side)) and not self._check(year_end):
                        return None
                    year_end = years_after(year_end, 1)
                if self.due(deadline(period, self.side)) and not self._check(period, ref):
                    return None
            if index == len(self.cycles) - 1:
                return self._after(cycle[-1][0])
        return None

    def _after(self, last: date) -> date | None:
        year_end = years_after(last, 1)
        while self.due(day := deadline(year_end, self.side)):
            if not self._check(year_end):
                return None
            year_end = years_after(year_end, 1)
        if self.form15 is not None:
            self.stop = Stop(kind="form_15", filing=ev.cite(self.form15))
            return None
        return day


def _unchecked(status: Literal["no_annual_report", "forty_f_filer", "no_deciding_filing"]) -> Found:
    facts = Deadlines(
        status=status,
        side=None,
        fiscal_year_end=None,
        first_report=None,
        latest_report=None,
        cycle_changes=(),
        years_checked=0,
        next_deadline=None,
        stopped_by=None,
    )
    return Found(facts, [])


def deadlines(counted: Sequence[FilingRef], facts: IssuerStructure, cutoff: date) -> Found:
    """The deadline facts and every missed year, as of the cutoff."""
    side = side_of(facts)
    reports = _reports(counted)
    if side is None:
        return _unchecked("no_deciding_filing")
    if any(ref.form_type == ff.FORTY_F for ref in counted):
        return _unchecked("forty_f_filer")
    if not reports:
        return _unchecked("no_annual_report")
    walk = _Walk(counted, reports, cutoff, side)
    upcoming = walk.run()
    filed = [ref for ref in counted if ref.form_type in ff.ANNUAL | ff.TRANSITION]
    found = Deadlines(
        status="computed",
        side=side,
        fiscal_year_end=reports[-1][0].strftime("%m-%d"),
        first_report=ev.cite(reports[0][1]),
        latest_report=ev.cite(max(filed, key=ev.order)),
        cycle_changes=tuple(ev.cite(cycle[0][1]) for cycle in walk.cycles[1:]),
        years_checked=walk.checked,
        next_deadline=upcoming,
        stopped_by=walk.stop,
    )
    return Found(found, walk.missed)
