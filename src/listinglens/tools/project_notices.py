from __future__ import annotations

from typing import Final, NamedTuple

from listinglens.core.errors import IngestionError, InputValidationError
from listinglens.domain.filing import FilingRef
from listinglens.domain.identifiers import AccessionNumber
from listinglens.domain.notice import NoticeReading
from listinglens.tools.models_notices import (
    LISTED,
    MentionView,
    NoticeLookupView,
    NoticeSearchView,
)
from listinglens.tools.models_removal import QuoteView
from listinglens.tools.models_route import LookupStatus
from listinglens.tools.project_removal import quote_view
from listinglens.tools.project_route import cite, failure_kind

# The 6-K notice step as the tool shows it (D84): every value copied from the step's readings,
# never recomputed. Each quote is joined to its flag, context entry or mention by the accession it
# was read from. The rows arrive as the company's record holds them and are cited by the route
# projection's cite; nothing here imports flags/, reader/ or routes/.


class NoticeDocument(NamedTuple):
    """One 6-K the step chose to read: its record row, the document, and the reading, or the
    failure, if one of the seven, when the document could not be fetched."""

    row: FilingRef
    document: str
    reading: NoticeReading | None = None
    error: IngestionError | None = None


class NoticeStep(NamedTuple):
    """What the notice step did: whether it searched, the failure when the search failed, whether
    the search filled its window, each document chosen, newest first, the 6-Ks past the limit,
    newest first, and the hits the record does not hold, in the order found."""

    status: LookupStatus
    error: IngestionError | None = None
    truncated: bool = False
    documents: tuple[NoticeDocument, ...] = ()
    limit_reached: tuple[FilingRef, ...] = ()
    not_in_record: tuple[AccessionNumber, ...] = ()

    def readings(self) -> list[NoticeReading]:
        return [doc.reading for doc in self.documents if doc.reading is not None]


NOT_SEARCHED: Final = NoticeStep("not_needed")


def _quote(reading: NoticeReading) -> QuoteView | None:
    return None if reading.quote is None else quote_view(reading.quote)


def quotes_of(step: NoticeStep) -> dict[str, QuoteView]:
    """Each quote by the accession it was read from."""
    found: dict[str, QuoteView] = {}
    for reading in step.readings():
        quote = _quote(reading)
        if quote is not None:
            found[reading.accession_no.dashed] = quote
    return found


def mention_views(step: NoticeStep) -> tuple[MentionView, ...]:
    """Each 6-K read that announces none of the notices, newest first, every one."""
    return tuple(
        MentionView(filing=cite(doc.row), quote=quote)
        for doc in step.documents
        if doc.reading is not None
        and doc.reading.outcome == "not_a_notice"
        and (quote := _quote(doc.reading)) is not None
    )


def _document_lookup(doc: NoticeDocument) -> NoticeLookupView | None:
    """unavailable for a document that could not be fetched, not_read for one read to no
    outcome, and nothing for one read to an outcome."""
    reason = None if doc.reading is None else doc.reading.not_read
    if doc.error is None and reason is None:
        return None
    return NoticeLookupView(
        status="unavailable" if doc.error is not None else "not_read",
        filing=cite(doc.row),
        accession_no=None,
        document=doc.document,
        error=failure_kind(doc.error),
        not_read=reason,
    )


def _limit_reached(row: FilingRef) -> NoticeLookupView:
    return NoticeLookupView(
        status="limit_reached",
        filing=cite(row),
        accession_no=None,
        document=None,
        error=None,
        not_read=None,
    )


def _outside(accession: AccessionNumber) -> NoticeLookupView:
    return NoticeLookupView(
        status="not_in_record",
        filing=None,
        accession_no=accession.dashed,
        document=None,
        error=None,
        not_read=None,
    )


def _one(versions: set[str]) -> str | None:
    """The rules version every reading carries, or None when none was read."""
    if len(versions) > 1:
        raise InputValidationError(field="notice_search", value=", ".join(sorted(versions)))
    return next(iter(versions), None)


def notice_search_view(step: NoticeStep) -> NoticeSearchView:
    """The search: its counts whole, every document not read to an outcome listed, newest first,
    then the newest ten past the limit, then the first ten hits not in the record by accession
    number, so EFTS's order, which changes from call to call, never decides which are shown."""
    read = step.readings()
    outside = sorted(step.not_in_record, key=lambda accession: accession.dashed)
    lookups = [found for doc in step.documents if (found := _document_lookup(doc)) is not None]
    lookups += [_limit_reached(row) for row in step.limit_reached[:LISTED]]
    lookups += [_outside(accession) for accession in outside[:LISTED]]
    return NoticeSearchView(
        status=step.status,
        error=failure_kind(step.error),
        truncated=step.truncated,
        matched=len(step.documents) + len(step.limit_reached),
        read=len(read),
        limit_reached=len(step.limit_reached),
        not_in_record=len(step.not_in_record),
        text_rules=_one({reading.text_rules for reading in read}),
        reading_rules=_one({reading.reading_rules for reading in read}),
        notice_lookups=tuple(lookups),
    )
