from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Final

from listinglens.flags.models import (
    CONTEXT_KINDS,
    FLAG_KINDS,
    SEVERITY,
    ContextEntry,
    ContextKind,
    Deadlines,
    Flag,
    RedFlags,
)
from listinglens.tools.echo import CompanyEcho
from listinglens.tools.models_flags import (
    QUOTED_FLAGS,
    ContextEntryView,
    ContextKindView,
    DeadlinesView,
    FlagCountView,
    FlagView,
    FlagWindowView,
    ListRedFlagsResult,
    StopView,
)
from listinglens.tools.models_removal import QuoteView
from listinglens.tools.project_notices import (
    NoticeStep,
    mention_views,
    notice_search_view,
    quotes_of,
)
from listinglens.tools.project_route import (
    Form25Lookup,
    Lookup,
    cite,
    form25_lookup_view,
    ipo_lookup_view,
)

# The flags layer's answer as the tool shows it (D82): each value copied, never recomputed. The
# window's flags are all shown; the history cites its latest ten and the context its latest five
# per kind in the window, and every count stays whole. The filings arrive as the layer cited them
# and are shown in D77's shape by the route projection's cite, since only it and the service may
# import routes/. Since D84 each flag and context entry a 6-K reading gave carries that reading's
# quote, joined by accession; flags/ itself reads no text.
HISTORY_CITED: Final = 10
CONTEXT_CITED: Final = 5


Quotes = dict[str, QuoteView]


def _flag(flag: Flag, quotes: Quotes) -> FlagView:
    return FlagView(
        kind=flag.kind,
        severity=flag.severity,
        on=flag.on,
        filing=cite(flag.filing),
        item=flag.item,
        period=flag.period,
        report=None if flag.report is None else cite(flag.report),
        quote=quotes.get(flag.filing.accession_no.dashed),
    )


def _entry(entry: ContextEntry, quotes: Quotes) -> ContextEntryView:
    return ContextEntryView(
        filing=cite(entry.filing),
        matched=None if entry.matched is None else cite(entry.matched),
        matched_by=entry.matched_by,
        quote=quotes.get(entry.filing.accession_no.dashed),
    )


def _context(found: RedFlags, kind: ContextKind, quotes: Quotes) -> ContextKindView:
    ours = [entry for entry in found.context if entry.kind == kind]
    window = [entry for entry in ours if found.counted(entry.filing.filed_date)]
    return ContextKindView(
        kind=kind,
        in_window=len(window),
        before_window=len(ours) - len(window),
        cited=tuple(_entry(entry, quotes) for entry in window[:CONTEXT_CITED]),
        omitted=max(len(window) - CONTEXT_CITED, 0),
    )


def _deadlines(facts: Deadlines) -> DeadlinesView:
    stop = facts.stopped_by
    return DeadlinesView(
        status=facts.status,
        side=None if facts.side == "no_deciding_filing" else facts.side,
        fiscal_year_end=facts.fiscal_year_end,
        first_annual_report=None if facts.first_report is None else cite(facts.first_report),
        latest_annual_report=None if facts.latest_report is None else cite(facts.latest_report),
        cycle_changes=tuple(cite(change) for change in facts.cycle_changes),
        years_checked=facts.years_checked,
        next_deadline=facts.next_deadline,
        stopped_by=None if stop is None else StopView(kind=stop.kind, filing=cite(stop.filing)),
    )


def flags_result(
    company: CompanyEcho,
    today: date,
    found: RedFlags,
    ipo: Lookup,
    form25: Sequence[Form25Lookup],
    notices: NoticeStep,
) -> ListRedFlagsResult:
    window = [flag for flag in found.flags if found.counted(flag.on)]
    history = [flag for flag in found.flags if not found.counted(flag.on)]
    quotes = quotes_of(notices)
    failed = notices.status == "unavailable"
    return ListRedFlagsResult(
        company=company,
        evaluated_on=today,
        cutoff=found.cutoff,
        window=FlagWindowView(first_day=found.first_day, last_day=found.cutoff),
        flags=tuple(_flag(flag, quotes) for flag in window),
        flag_counts=tuple(
            FlagCountView(
                kind=kind,
                severity=SEVERITY[kind],
                in_window=sum(flag.kind == kind for flag in window),
                before_window=sum(flag.kind == kind for flag in history),
                looked_for=not (failed and kind in QUOTED_FLAGS),
            )
            for kind in FLAG_KINDS
        ),
        history=tuple(_flag(flag, quotes) for flag in history[:HISTORY_CITED]),
        history_omitted=max(len(history) - HISTORY_CITED, 0),
        context=tuple(_context(found, kind, quotes) for kind in CONTEXT_KINDS),
        deadlines=_deadlines(found.deadlines),
        ipo_header_lookup=ipo_lookup_view(ipo),
        form25_lookups=tuple(form25_lookup_view(lookup) for lookup in form25),
        mentions=mention_views(notices),
        notice_search=notice_search_view(notices),
    )
