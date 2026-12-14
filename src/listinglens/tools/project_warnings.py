from __future__ import annotations

from typing import Final, NamedTuple

from listinglens.core.errors import InputValidationError
from listinglens.domain.citation import PassageLocator
from listinglens.domain.identifiers import AccessionNumber
from listinglens.domain.warning import (
    AuditorOutcome,
    AuditorReading,
    GoingConcernOutcome,
    GoingConcernReading,
)
from listinglens.tools.models_notices import LISTED
from listinglens.tools.models_warnings import (
    MENTIONED,
    AuditorSearchView,
    GoingConcernSearchView,
    MentionReason,
    PassageQuoteView,
    WarningLookupView,
    WarningMentionView,
)
from listinglens.tools.project_route import cite, failure_kind
from listinglens.tools.warnings_step import AuditorStep, ConcernStep, WarningStep

# The auditor-change and going-concern steps as the tool shows them (D87): every value copied
# from the steps' readings, never recomputed. Each quote is joined to its flag or context entry
# by its own search and the accession it was read from, never across searches. The rows arrive as
# the company's record holds them and are cited by the route projection's cite; nothing here
# imports flags/, reader/ or routes/.
AUDITOR_MENTIONS: Final[dict[AuditorOutcome, MentionReason]] = {
    "ratification": "ratification",
    "retelling": "retelling",
    "conditional": "conditional",
    "not_announcing": "not_announcing",
    "letter": "letter",
    "no_change": "no_change",
}
CONCERN_MENTIONS: Final[dict[GoingConcernOutcome, MentionReason]] = {
    "hypothetical": "hypothetical",
    "negated": "negated",
    "described": "described",
    "earlier_report": "earlier_report",
    "no_doubt": "no_doubt",
}
Quotes = dict[str, PassageQuoteView]


def passage_view(quote: PassageLocator) -> PassageQuoteView:
    return PassageQuoteView(
        kind=quote.kind,
        cik=quote.cik.padded,
        accession_no=quote.accession_no.dashed,
        document_name=quote.document_name,
        section_label=quote.section_label,
        anchor_text=quote.anchor_text,
        byte_start=quote.byte_start,
        byte_end=quote.byte_end,
        char_start=quote.char_start,
        char_end=quote.char_end,
    )


class _Parts(NamedTuple):
    read: int
    text_rules: str | None
    reading_rules: str | None
    lookups: tuple[WarningLookupView, ...]


def _one(versions: set[str], field: str) -> str | None:
    """The rules version every reading carries, or None when none was read."""
    if len(versions) > 1:
        raise InputValidationError(field=field, value=", ".join(sorted(versions)))
    return next(iter(versions), None)


def _outside(accession: AccessionNumber) -> WarningLookupView:
    return WarningLookupView(
        status="not_in_record",
        filing=None,
        accession_no=accession.dashed,
        document=None,
        error=None,
        not_read=None,
    )


def _parts[R: (AuditorReading, GoingConcernReading)](step: WarningStep[R], field: str) -> _Parts:
    """The counts and lookups both searches share: every document that could not be fetched, in
    the order fetched, then each filing whose reading is not_read, newest first, then the newest
    ten past the limit, then the first ten hits not in the record by accession number, so EFTS's
    order, which changes from call to call, never decides which are shown."""
    read = [got.reading for got in step.fetched if got.reading is not None]
    lookups = [
        WarningLookupView(
            status="unavailable",
            filing=cite(got.row),
            accession_no=None,
            document=got.document,
            error=failure_kind(got.error),
            not_read=None,
        )
        for got in step.fetched
        if got.error is not None
    ]
    lookups += [
        WarningLookupView(
            status="not_read",
            filing=cite(found.row),
            accession_no=None,
            document=found.reading.document_name,
            error=None,
            not_read=found.reading.not_read,
        )
        for found in step.filings
        if found.reading.not_read is not None
    ]
    lookups += [
        WarningLookupView(
            status="limit_reached",
            filing=cite(row),
            accession_no=None,
            document=document,
            error=None,
            not_read=None,
        )
        for row, document in step.limit_reached[:LISTED]
    ]
    outside = sorted(step.not_in_record, key=lambda accession: accession.dashed)
    lookups += [_outside(accession) for accession in outside[:LISTED]]
    return _Parts(
        read=len(read),
        text_rules=_one({reading.text_rules for reading in read}, field),
        reading_rules=_one({reading.reading_rules for reading in read}, field),
        lookups=tuple(lookups),
    )


def _auditor_mentions(step: AuditorStep) -> list[WarningMentionView]:
    found = []
    for item in step.filings:
        reading = item.reading
        reason = None if reading.outcome is None else AUDITOR_MENTIONS.get(reading.outcome)
        if reason is not None and reading.quote is not None:
            found.append(
                WarningMentionView(
                    filing=cite(item.row),
                    reason=reason,
                    quote=passage_view(reading.quote),
                    auditor_letter=item.letter,
                )
            )
    return found


def _concern_mentions(step: ConcernStep) -> list[WarningMentionView]:
    found = []
    for item in step.filings:
        reading = item.reading
        reason = None if reading.outcome is None else CONCERN_MENTIONS.get(reading.outcome)
        if reason is not None and reading.quote is not None:
            found.append(
                WarningMentionView(
                    filing=cite(item.row),
                    reason=reason,
                    quote=passage_view(reading.quote),
                    auditor_letter=None,
                )
            )
    return found


def auditor_search_view(step: AuditorStep) -> AuditorSearchView:
    """The search: its counts whole, its newest three mentions, and its lookups."""
    parts = _parts(step, "auditor_search")
    mentions = _auditor_mentions(step)
    return AuditorSearchView(
        status=step.status,
        error=failure_kind(step.error),
        truncated=step.truncated,
        matched=step.matched,
        read=parts.read,
        after_decision=step.after_decision,
        limit_reached=len(step.limit_reached),
        not_in_record=len(step.not_in_record),
        readings=len(step.filings),
        text_rules=parts.text_rules,
        reading_rules=parts.reading_rules,
        mentions=tuple(mentions[:MENTIONED]),
        mentions_omitted=max(len(mentions) - MENTIONED, 0),
        lookups=parts.lookups,
    )


def going_concern_search_view(step: ConcernStep) -> GoingConcernSearchView:
    parts = _parts(step, "going_concern_search")
    mentions = _concern_mentions(step)
    return GoingConcernSearchView(
        status=step.status,
        error=failure_kind(step.error),
        truncated=step.truncated,
        matched=step.matched,
        read=parts.read,
        after_decision=step.after_decision,
        limit_reached=len(step.limit_reached),
        not_in_record=len(step.not_in_record),
        readings=len(step.filings),
        text_rules=parts.text_rules,
        reading_rules=parts.reading_rules,
        mentions=tuple(mentions[:MENTIONED]),
        mentions_omitted=max(len(mentions) - MENTIONED, 0),
        lookups=parts.lookups,
        alleviations_beside=sum(
            item.reading.outcome == "existing" and item.reading.alleviation is not None
            for item in step.filings
        ),
    )


def auditor_quotes(step: AuditorStep) -> Quotes:
    """Each reported change's quote, by the accession it was read from."""
    return {
        item.row.accession_no.dashed: passage_view(item.reading.quote)
        for item in step.filings
        if item.reading.outcome == "change" and item.reading.quote is not None
    }


def auditor_letters(step: AuditorStep) -> dict[str, str]:
    """Each filing's matched EX-16 letter, by accession."""
    return {
        item.row.accession_no.dashed: item.letter
        for item in step.filings
        if item.letter is not None
    }


def concern_quotes(step: ConcernStep) -> Quotes:
    """Each existing doubt's quote, by accession."""
    return {
        item.row.accession_no.dashed: passage_view(item.reading.quote)
        for item in step.filings
        if item.reading.outcome == "existing" and item.reading.quote is not None
    }


def alleviation_quotes(step: ConcernStep) -> Quotes:
    """Each alleviation's quote, by accession: an alleviated reading's own quote, or the one kept
    beside an existing doubt (R6)."""
    found: Quotes = {}
    for item in step.filings:
        reading = item.reading
        kept = reading.quote if reading.outcome == "alleviated" else reading.alleviation
        if kept is not None:
            found[item.row.accession_no.dashed] = passage_view(kept)
    return found
