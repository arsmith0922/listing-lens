from __future__ import annotations

from collections.abc import Collection, Sequence

from listinglens.core.errors import InputValidationError
from listinglens.domain.filing import FilingRef
from listinglens.domain.identifiers import AccessionNumber
from listinglens.domain.removal import RemovalReading
from listinglens.routes import events as ev
from listinglens.routes import forms
from listinglens.routes.models import CitedFiling, RouteEvent, RouteResult

# Form 25 readings in the route layer (D81). The route layer reads no text: it receives each
# reading as data and reads only its accession and its effect. Only a class removal changes
# anything: it is taken out of the filings the rules read, so it is never an end, and is cited as
# class_removed. Every other Form 25 stays an end exactly as before: one read as a delisting or
# not_read, and one with no reading (not fetched, past the limit, unavailable or with no document).


def split(
    counted: Sequence[FilingRef], readings: Sequence[RemovalReading]
) -> tuple[tuple[FilingRef, ...], tuple[FilingRef, ...]]:
    """The filings the rules read, without each Form 25 read as a class removal, and those Form
    25s. A reading is matched to its filing by accession; one whose accession is not a Form 25 in
    the filings (on or before the cutoff) that is no exchange transfer (D79), or that is given
    twice, is refused, never applied."""
    held = {ref.accession_no: ref for ref in counted}
    seen: set[AccessionNumber] = set()
    for reading in readings:
        ref = held.get(reading.accession_no)
        if (
            ref is None
            or ref.form_type not in forms.DELISTINGS
            or ev.transfer_of(counted, ref) is not None
            or reading.accession_no in seen
        ):
            raise InputValidationError(field="readings", value=reading.accession_no.dashed)
        seen.add(reading.accession_no)
    removals = {r.accession_no for r in readings if r.effect == "class_removal"}
    removed = tuple(ref for ref in counted if ref.accession_no in removals)
    return tuple(ref for ref in counted if ref.accession_no not in removals), removed


def with_removals(
    result: RouteResult, removed: Sequence[FilingRef], refs: Sequence[FilingRef]
) -> RouteResult:
    """The result with a class_removed event for each Form 25 taken out, in the events' own order
    (by filing date, then acceptance time, then accession), each event's filing found among the
    refs of the company and any counterparty by its company and accession."""
    if not removed:
        return result
    known = {(ref.cik, ref.accession_no): ref for ref in (*refs, *removed)}
    added = [RouteEvent(kind="class_removed", filing=ev.cite(ref)) for ref in removed]
    events = sorted(
        (*result.events, *added),
        key=lambda event: ev.order(known[(event.filing.cik, event.filing.accession_no)]),
    )
    return RouteResult.model_validate({**dict(result), "events": tuple(events)})


def removal_to_check(result: RouteResult, asked: Collection[AccessionNumber]) -> CitedFiling | None:
    """The Form 25 whose primary document a caller reads next: the one the delisted stage rests
    on, which by D78 comes after the listing took effect and is never an exchange transfer (D79),
    unless it was asked about already. Only a class removal can make a later Form 25 the stage,
    so they come in filing order."""
    stage = next((fact for fact in result.stages if fact.stage == "delisted"), None)
    if stage is None or stage.filings[0].accession_no in asked:
        return None
    return stage.filings[0]
