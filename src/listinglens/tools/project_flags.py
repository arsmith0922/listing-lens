from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from typing import Final, Literal, NamedTuple

from listinglens.domain.identifiers import Cik
from listinglens.flags.models import (
    CONTEXT_KINDS,
    FLAG_KINDS,
    SEVERITY,
    AuditorNote,
    ContextEntry,
    ContextKind,
    Deadlines,
    Flag,
    FlagKind,
    NoteFact,
    RedFlags,
)
from listinglens.ingestion.endpoints import filing_directory_url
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
from listinglens.tools.models_structure import SecRecordCitationView
from listinglens.tools.models_warnings import AuditorNoteView, NoteFactView, PassageQuoteView
from listinglens.tools.project_abandonment import AbandonmentStep, abandonment_lookups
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
from listinglens.tools.project_warnings import (
    alleviation_quotes,
    auditor_letters,
    auditor_quotes,
    auditor_search_view,
    concern_quotes,
    going_concern_search_view,
)
from listinglens.tools.warnings_step import AuditorStep, ConcernStep

# The flags layer's answer as the tool shows it (D82): each value copied, never recomputed. The
# window's flags are all shown; the history cites its latest ten and the context its latest five
# per kind in the window, and every count stays whole. The filings arrive as the layer cited them
# and are shown in D77's shape by the route projection's cite, since only it and the service may
# import routes/. Since D84 each flag and context entry a 6-K reading gave carries that reading's
# quote, and since D87 each an auditor-change or going-concern reading gave carries its passage
# quote and the auditor change its letter, each joined by its own search and accession, never
# across searches; flags/ itself reads no text. The auditor note is shown once, with its facts
# cited as get_issuer_structure cites them.
HISTORY_CITED: Final = 10
CONTEXT_CITED: Final = 5
Quote = QuoteView | PassageQuoteView


class Joined(NamedTuple):
    """The quotes of each search, and the auditor letters, by the accession read from."""

    notices: Mapping[str, Quote]
    auditor: Mapping[str, Quote]
    concern: Mapping[str, Quote]
    alleviation: Mapping[str, Quote]
    letters: Mapping[str, str]

    def quote(self, kind: FlagKind | ContextKind, accession: str) -> Quote | None:
        by_kind: dict[str, Mapping[str, Quote]] = {
            "exchange_deficiency_notice": self.notices,
            "exchange_delisting_step": self.notices,
            "exchange_notice_matched": self.notices,
            "regained_compliance": self.notices,
            "reported_auditor_change": self.auditor,
            "going_concern_doubt": self.concern,
            "going_concern_alleviated": self.alleviation,
        }
        quotes = by_kind.get(kind)
        return None if quotes is None else quotes.get(accession)


def _flag(flag: Flag, joined: Joined) -> FlagView:
    accession = flag.filing.accession_no.dashed
    letter = joined.letters.get(accession) if flag.kind == "reported_auditor_change" else None
    return FlagView(
        kind=flag.kind,
        severity=flag.severity,
        on=flag.on,
        filing=cite(flag.filing),
        item=flag.item,
        period=flag.period,
        report=None if flag.report is None else cite(flag.report),
        detail=flag.detail,
        auditor_letter=letter,
        quote=joined.quote(flag.kind, accession),
        file_numbers=flag.file_numbers,
    )


def _entry(entry: ContextEntry, joined: Joined) -> ContextEntryView:
    return ContextEntryView(
        filing=cite(entry.filing),
        matched=None if entry.matched is None else cite(entry.matched),
        matched_by=entry.matched_by,
        quote=joined.quote(entry.kind, entry.filing.accession_no.dashed),
    )


def _fact(fact: NoteFact, cik: Cik) -> NoteFactView:
    """A fact cited as get_issuer_structure cites it: the address and the category by their field
    of the record, the forms by their deciding filing as of the cutoff."""
    source = fact.filing
    if source is None:
        field: Literal["business_address", "filer_category"] = (
            "business_address" if fact.fact == "business_address" else "filer_category"
        )
        where = SecRecordCitationView(
            cik=cik.padded,
            field=field,
            accession_no=None,
            form_type=None,
            filed_date=None,
            index_url=None,
        )
    else:
        where = SecRecordCitationView(
            cik=cik.padded,
            field="filing",
            accession_no=source.accession_no.dashed,
            form_type=source.form_type,
            filed_date=source.filed_date,
            index_url=filing_directory_url(cik, source.accession_no),
        )
    return NoteFactView(fact=fact.fact, value=fact.value, cite=where)


def _note(note: AuditorNote | None, cik: Cik) -> AuditorNoteView | None:
    if note is None:
        return None
    return AuditorNoteView(covers=note.covers, facts=tuple(_fact(f, cik) for f in note.facts))


def _context(found: RedFlags, kind: ContextKind, quotes: Joined) -> ContextKindView:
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
    auditor: AuditorStep,
    concern: ConcernStep,
    searched: AbandonmentStep,
) -> ListRedFlagsResult:
    window = [flag for flag in found.flags if found.counted(flag.on)]
    history = [flag for flag in found.flags if not found.counted(flag.on)]
    quotes = Joined(
        notices=quotes_of(notices),
        auditor=auditor_quotes(auditor),
        concern=concern_quotes(concern),
        alleviation=alleviation_quotes(concern),
        letters=auditor_letters(auditor),
    )
    failed: dict[FlagKind, bool] = dict.fromkeys(QUOTED_FLAGS, notices.status == "unavailable")
    failed["reported_auditor_change"] = auditor.status == "unavailable"
    failed["going_concern_doubt"] = concern.status == "unavailable"
    failed["registration_abandoned"] = any(done.status != "read" for done in searched.lookups)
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
                looked_for=not failed.get(kind, False),
            )
            for kind in FLAG_KINDS
        ),
        history=tuple(_flag(flag, quotes) for flag in history[:HISTORY_CITED]),
        history_omitted=max(len(history) - HISTORY_CITED, 0),
        context=tuple(_context(found, kind, quotes) for kind in CONTEXT_KINDS),
        deadlines=_deadlines(found.deadlines),
        ipo_header_lookup=ipo_lookup_view(ipo),
        form25_lookups=tuple(form25_lookup_view(lookup) for lookup in form25),
        abandonment_lookups=abandonment_lookups(searched),
        mentions=mention_views(notices),
        notice_search=notice_search_view(notices),
        auditor_search=auditor_search_view(auditor),
        going_concern_search=going_concern_search_view(concern),
        auditor_note=_note(found.auditor_note, found.cik),
    )
