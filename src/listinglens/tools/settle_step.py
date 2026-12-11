from __future__ import annotations

from collections.abc import Sequence
from typing import Final, Literal, NamedTuple

from listinglens.core.errors import IngestionError
from listinglens.domain.company import ResolvedCompany
from listinglens.domain.settling import SettlingReading
from listinglens.ingestion.service import IngestionService
from listinglens.reader.normalize import TEXT_RULES
from listinglens.reader.settling import read_settling
from listinglens.reader.settling_words import READING_RULES
from listinglens.routes.models import RouteResult, Settlement, SettlingDocument, SettlingPhrase
from listinglens.routes.settle import settled
from listinglens.tools.project_route import LOOKUP_FAILURES, Form25Lookup, Lookup

# classify_pathway's settle step (D86), for the company only and never for list_red_flags: when the
# answer has candidates whose reason holds a calibrated phrase, each main document the candidate
# set names is fetched by its name (D81) and its start read for the set's phrases, in the set's
# order. Nothing is read when the IPO header lookup was needed and failed, or when a Form 25 was
# not read as a delisting or a class removal: either can leave the company in a candidate set it
# does not belong to. A route settles only when every document was read. A document that fails
# with one of the seven kinds is listed with its kind; any other error is not caught (D80).
SettleStatus = Literal["not_needed", "no_calibrated_phrase", "withheld", "read"]
DocumentStatus = Literal["read", "no_document", "unavailable", "not_read"]
_DECIDED: Final = frozenset({"delisting", "class_removal"})


class SettleDocument(NamedTuple):
    """One candidate document: what was done with it, its reading when fetched, its failure."""

    document: SettlingDocument
    status: DocumentStatus
    reading: SettlingReading | None = None
    error: IngestionError | None = None


class SettleStep(NamedTuple):
    """The step's status, the set's phrases, each document in the set's order and, when read, the
    versions of the rules that read them."""

    status: SettleStatus
    phrases: tuple[SettlingPhrase, ...] = ()
    documents: tuple[SettleDocument, ...] = ()
    text_rules: str | None = None
    reading_rules: str | None = None


def settle_step(
    ingestion: IngestionService,
    company: ResolvedCompany,
    result: RouteResult,
    ipo: Lookup,
    form25: Sequence[Form25Lookup],
) -> tuple[RouteResult, SettleStep]:
    """The result, settled when every document was read and its phrases settle it, and the step."""
    candidates = result.candidates
    if candidates is None:
        return result, SettleStep("not_needed")
    phrases = candidates.settle_by
    if not any(phrase.status == "calibrated" for phrase in phrases):
        return result, SettleStep("no_calibrated_phrase", phrases)
    if _withheld(ipo, form25):
        return result, SettleStep("withheld", phrases)
    wanted = tuple(dict.fromkeys(phrase.phrase for phrase in phrases))
    documents = tuple(_document(ingestion, company, d, wanted) for d in candidates.documents)
    step = SettleStep("read", phrases, documents, TEXT_RULES, READING_RULES)
    if any(document.status != "read" for document in documents):
        return result, step
    return settled(result, _settlements(phrases, documents)), step


def _withheld(ipo: Lookup, form25: Sequence[Form25Lookup]) -> bool:
    """The IPO header lookup was needed and failed, or a Form 25 looked up was not read as a
    delisting or a class removal: limit_reached, no_document, unavailable or not_read."""
    if ipo.filing is not None and ipo.error is not None:
        return True
    return any(lookup.reading is None or lookup.reading.effect not in _DECIDED for lookup in form25)


def _document(
    ingestion: IngestionService,
    company: ResolvedCompany,
    document: SettlingDocument,
    phrases: Sequence[str],
) -> SettleDocument:
    """One main document, fetched by the name the record gives and read. A record that names none
    is not asked for."""
    name, filing = document.primary_document, document.filing
    if name is None:
        return SettleDocument(document, "no_document")
    try:
        raw = ingestion.primary_document(company, filing.accession_no, name)
    except LOOKUP_FAILURES as error:
        return SettleDocument(document, "unavailable", error=error)
    reading = read_settling(
        raw.content,
        raw.document_name,
        cik=filing.cik,
        accession=filing.accession_no,
        phrases=phrases,
    )
    status: DocumentStatus = "read" if reading.not_read is None else "not_read"
    return SettleDocument(document, status, reading)


def _settlements(
    phrases: Sequence[SettlingPhrase], documents: Sequence[SettleDocument]
) -> tuple[Settlement, ...]:
    """Each match, once for each route of the set whose phrase it is; settle() decides which
    count."""
    return tuple(
        Settlement(route=phrase.route, found=match)
        for document in documents
        if document.reading is not None
        for match in document.reading.matches
        for phrase in phrases
        if phrase.phrase == match.phrase
    )
