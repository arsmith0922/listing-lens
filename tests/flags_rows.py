"""Helpers for the flags-layer tests (D82): the layer run on a recorded or hand-built record at a
cutoff, a hand-built Form 25 reading with its box, and the compact shapes the hand oracles are
written in."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from datetime import date
from typing import NamedTuple

from listinglens.domain.citation import TextLocator
from listinglens.domain.filing import FilingRef
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.issuer import IssuerRecord
from listinglens.domain.removal import (
    ClassFound,
    Effect,
    Provision,
    ProvisionFound,
    RemovalReading,
    SecurityClass,
    UnreadClass,
)
from listinglens.flags.build import red_flags
from listinglens.flags.models import CONTEXT_KINDS, RedFlags
from listinglens.issuer.build import build_issuer_structure
from listinglens.routes.models import CitedFiling
from tests.conftest import RepositoryFactory
from tests.issuer_support import record_of
from tests.routes_records import FORM25, hand, reading_of, row
from tests.routes_support import HAND

D = date.fromisoformat


class F(NamedTuple):
    """One flag as an oracle writes it."""

    kind: str
    on: str
    accession: str
    item: str | None = None
    period: str | None = None
    report: str | None = None


class Dl(NamedTuple):
    """The deadline facts as an oracle writes them."""

    status: str
    side: str | None = None
    year_end: str | None = None
    first: str | None = None
    latest: str | None = None
    changes: tuple[str, ...] = ()
    checked: int = 0
    next: str | None = None
    stop: tuple[str, str] | None = None


NONE_YET = Dl("no_annual_report")
# Flags in the window and before it, context counts in the window and before it, deadline facts.
Oracle = tuple[list[F], list[F], dict[str, int], dict[str, int], Dl]


def flags_at(
    record: IssuerRecord, cutoff: str, readings: Sequence[RemovalReading] = ()
) -> RedFlags:
    day = D(cutoff)
    return red_flags(record, build_issuer_structure(record, day), day, readings)


def recorded(factory: RepositoryFactory, stem: str, cutoff: str) -> RedFlags:
    """A recorded company's flags, with its recorded Form 25 read when that Form 25 is on or
    before the cutoff, as the tool reads it (D81)."""
    record = record_of(factory, stem)
    readings = []
    if stem in FORM25:
        reading = reading_of(stem)
        filed = next(r.filed_date for r in record.filings if r.accession_no == reading.accession_no)
        readings = [reading] if filed <= D(cutoff) else []
    return flags_at(record, cutoff, readings)


def _dashed(filing: CitedFiling | None) -> str | None:
    return None if filing is None else filing.accession_no.dashed


def compact(found: RedFlags, in_window: bool) -> list[F]:
    """The flags in the window, or before it, newest first."""
    return [
        F(
            kind=flag.kind,
            on=flag.on.isoformat(),
            accession=flag.filing.accession_no.dashed,
            item=flag.item,
            period=None if flag.period is None else flag.period.isoformat(),
            report=_dashed(flag.report),
        )
        for flag in found.flags
        if found.counted(flag.on) == in_window
    ]


def context_counts(found: RedFlags, in_window: bool) -> dict[str, int]:
    """Each context kind's count in the window, or before it, zeros left out."""
    counts = Counter(
        e.kind for e in found.context if found.counted(e.filing.filed_date) == in_window
    )
    return {kind: counts[kind] for kind in CONTEXT_KINDS if counts[kind]}


def deadline_facts(found: RedFlags) -> Dl:
    facts = found.deadlines
    stop = facts.stopped_by
    return Dl(
        status=facts.status,
        side=facts.side,
        year_end=facts.fiscal_year_end,
        first=_dashed(facts.first_report),
        latest=_dashed(facts.latest_report),
        changes=tuple(change.accession_no.dashed for change in facts.cycle_changes),
        checked=facts.years_checked,
        next=None if facts.next_deadline is None else facts.next_deadline.isoformat(),
        stop=None if stop is None else (stop.kind, stop.filing.accession_no.dashed),
    )


def _quote(accession: AccessionNumber, cik: Cik, label: str, text: str, start: int) -> TextLocator:
    return TextLocator(
        cik=cik,
        accession_no=accession,
        document_name="primary_doc.xml",
        section_label=label,
        anchor_text=text,
        char_start=start,
        char_end=start + len(text),
    )


def hand_reading(
    accession: AccessionNumber, effect: Effect, box: Provision | None, cik: Cik = HAND
) -> RemovalReading:
    """A hand-built reading: warrants for a class removal, common stock for a delisting, an
    unknown class for not_read, and the box given, if any."""
    kind: SecurityClass = "warrants" if effect == "class_removal" else "common_equity"
    text = "Warrants" if effect == "class_removal" else "Common Stock"
    label = "Description of class of securities"
    found = (
        ()
        if effect == "not_read"
        else (ClassFound(kind=kind, quote=_quote(accession, cik, label, text, 0)),)
    )
    gizmos = UnreadClass(reason="unknown_class", quote=_quote(accession, cik, label, "Gizmos", 0))
    provision = None
    if box is not None:
        mark = f"17 CFR 240.{box}"
        quote = _quote(accession, cik, "Rule provision relied upon", mark, 100)
        provision = ProvisionFound(provision=box, quote=quote)
    return RemovalReading(
        accession_no=accession,
        document_name="primary_doc.xml",
        text_rules="1",
        effect=effect,
        classes=found,
        not_read="unknown_class" if effect == "not_read" else None,
        provision=provision,
        unread=(gizmos,) if effect == "not_read" else (),
    )


def dated(
    n: int, form: str, filed: str, items: str = "", period: str | None = None, number: str = ""
) -> FilingRef:
    """A hand-built row with its period (reportDate), when given."""
    ref = row(n, form, filed, number or None, items)
    return ref if period is None else ref.model_copy(update={"report_date": D(period)})


def hand_flags(
    *filings: FilingRef, cutoff: str, readings: Sequence[RemovalReading] = ()
) -> RedFlags:
    return flags_at(hand(*filings), cutoff, readings)


def kinds(found: RedFlags) -> list[tuple[str, str]]:
    """Each flag's kind and date, newest first."""
    return [(flag.kind, flag.on.isoformat()) for flag in found.flags]
