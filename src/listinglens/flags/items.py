from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta
from typing import Final, NamedTuple

from listinglens.domain.filing import FilingRef
from listinglens.domain.identifiers import AccessionNumber
from listinglens.domain.removal import Provision
from listinglens.flags import forms as ff
from listinglens.flags.models import (
    SEVERITY,
    ContextEntry,
    ContextKind,
    Detail,
    Flag,
    FlagKind,
    MatchedBy,
)
from listinglens.routes import events as ev
from listinglens.routes import forms

# The flags and context an 8-K's items give (D82), read with the route layer's items_of: only
# form 8-K, only when every piece is in the two-digit format, on whole item numbers, and only on
# 8-Ks filed on or after 2004-08-23. An 8-K/A is never read. A 3.01 filed within ten days of a
# Form 25 on or before the cutoff that is an exchange transfer, a class removal marked 12d2-2(a),
# or the company's own delisting is context, never a flag. A 6-K exchange notice is matched by the
# same rule, matched below (D84).
NOTICE_DAYS: Final = timedelta(days=10)
Key = tuple[date, tuple[date, datetime, str]]  # newest first: the date, then the filing's order
ITEM_FLAGS: Final[dict[str, FlagKind]] = {
    ff.LISTING_NOTICE: "listing_notice",
    ff.NON_RELIANCE: "non_reliance",
    ff.BANKRUPTCY: "bankruptcy",
    ff.AUDITOR_CHANGE: "auditor_change",
    ff.OBLIGATION_TRIGGERED: "obligation_triggered",
}


class Ends(NamedTuple):
    """The Form 25s on or before the cutoff a 3.01 may belong to."""

    transfers: tuple[FilingRef, ...]
    redeemed: tuple[FilingRef, ...]  # class removals marked 12d2-2(a)
    delistings: tuple[FilingRef, ...]  # every other: no transfer and no class removal


def ends_of(
    counted: Sequence[FilingRef],
    removed: Sequence[FilingRef],
    boxes: Mapping[AccessionNumber, Provision],
) -> Ends:
    form25s = [ref for ref in counted if ref.form_type in forms.DELISTINGS]
    transfers = tuple(ref for ref in form25s if ev.transfer_of(counted, ref) is not None)
    taken = {ref.accession_no for ref in removed}
    return Ends(
        transfers=transfers,
        redeemed=tuple(ref for ref in removed if boxes.get(ref.accession_no) in ff.REDEEMED),
        delistings=tuple(
            ref for ref in form25s if ref not in transfers and ref.accession_no not in taken
        ),
    )


def flag(
    kind: FlagKind,
    ref: FilingRef,
    item: str | None = None,
    detail: Detail | None = None,
    file_numbers: tuple[str, ...] = (),
) -> tuple[Key, Flag]:
    """A flag dated by its own filing. A late-filing notice's period, and an annual report's
    going-concern doubt's (D87), is the record's report date; a 6-K's doubt has none."""
    dated = kind == "late_filing_notice"
    dated = dated or (kind == "going_concern_doubt" and ref.form_type in ff.ANNUAL)
    found = Flag(
        kind=kind,
        severity=SEVERITY[kind],
        on=ref.filed_date,
        filing=ev.cite(ref),
        item=item,
        period=ref.report_date if dated else None,
        report=None,
        detail=detail,
        file_numbers=file_numbers,
    )
    return (ref.filed_date, ev.order(ref)), found


def entry(
    kind: ContextKind, ref: FilingRef, match: tuple[MatchedBy, FilingRef] | None = None
) -> tuple[Key, ContextEntry]:
    found = ContextEntry(
        kind=kind,
        filing=ev.cite(ref),
        matched=None if match is None else ev.cite(match[1]),
        matched_by=None if match is None else match[0],
    )
    return (ref.filed_date, ev.order(ref)), found


def read_items(ref: FilingRef) -> tuple[str, ...]:
    """The 8-K's items in the record's order, once each, when they are read at all."""
    if ref.filed_date < ff.ITEMS_RENUMBERED or not ev.items_of(ref):
        return ()
    return tuple(dict.fromkeys(ref.items))


def matched(ref: FilingRef, ends: Ends) -> tuple[MatchedBy, FilingRef] | None:
    """The Form 25 a notice filed on the row's day belongs to, and how: an exchange transfer, a
    class removal marked 12d2-2(a), then the company's own delisting, within NOTICE_DAYS."""
    ways: tuple[tuple[MatchedBy, tuple[FilingRef, ...]], ...] = (
        ("exchange_transfer", ends.transfers),
        ("class_removal", ends.redeemed),
        ("own_delisting", ends.delistings),
    )
    for by, form25s in ways:
        near = ev.first(form25s, lambda f: abs(f.filed_date - ref.filed_date) <= NOTICE_DAYS)
        if near is not None:
            return by, near
    return None


def from_items(
    counted: Sequence[FilingRef], ends: Ends
) -> tuple[list[tuple[Key, Flag]], list[tuple[Key, ContextEntry]]]:
    """Each read 8-K's flags, one per flag item in the record's order, and its context."""
    flags: list[tuple[Key, Flag]] = []
    context: list[tuple[Key, ContextEntry]] = []
    for ref in counted:
        for item in read_items(ref):
            if item == ff.OFFICER_CHANGE:
                context.append(entry("officer_change", ref))
            kind = ITEM_FLAGS.get(item)
            if kind is None:
                continue
            match = matched(ref, ends) if kind == "listing_notice" else None
            if match is not None:
                context.append(entry("listing_notice_matched", ref, match))
            else:
                flags.append(flag(kind, ref, item))
    return flags, context
