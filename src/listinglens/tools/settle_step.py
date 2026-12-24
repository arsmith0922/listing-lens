from __future__ import annotations

from collections.abc import Sequence
from typing import Final, Literal, NamedTuple

from listinglens.core.errors import IngestionError
from listinglens.domain.citation import TextLocator
from listinglens.domain.company import ResolvedCompany
from listinglens.domain.filing import ListedDocument
from listinglens.domain.settling import SettlingReading
from listinglens.ingestion.service import IngestionService
from listinglens.reader.exhibit_only import exhibit_note
from listinglens.reader.normalize import TEXT_RULES
from listinglens.reader.settling import read_settling
from listinglens.reader.settling_words import READING_RULES
from listinglens.routes.document import typed_file
from listinglens.routes.models import (
    ReadDocument,
    RouteResult,
    Settlement,
    SettlingDocument,
    SettlingPhrase,
)
from listinglens.routes.settle import settled
from listinglens.tools.project_route import LOOKUP_FAILURES, Form25Lookup, Lookup

# classify_pathway's settle step (D86), for the company only and never for list_red_flags: when the
# answer has candidates whose reason holds a calibrated phrase, the main document of each filing the
# candidate set names is fetched and its start read for the set's phrases, in the set's order. Each
# is found through its filing's own index page: the one file that page types as the filing's form,
# whatever file the record names (D97). When the latest statement is an amendment that holds no
# prospectus, the step goes back through the entry's earlier statements, at most three, and reads
# the first that may hold one. A final prospectus is never stepped back from. Nothing is read when
# the IPO header lookup was needed and failed, or when a Form 25 was not read as a delisting or a
# class removal: either can leave the company in a candidate set it does not belong to. A route
# settles only when a document was read for every filing of the set. A page or a document that
# fails with one of the seven kinds is listed with its kind and ends that filing's search: any
# other error is not caught (D80).
SettleStatus = Literal["not_needed", "no_calibrated_phrase", "withheld", "read"]
DocumentStatus = Literal["read", "no_document", "no_prospectus", "unavailable", "not_read"]
_DECIDED: Final = frozenset({"delisting", "class_removal"})


class PassedOver(NamedTuple):
    """A statement stepped over, and the filer's own note that it only adds exhibits."""

    document: SettlingDocument
    note: TextLocator


class SettleDocument(NamedTuple):
    """The filing looked at last for one of the set's documents: what was done with it, the file
    its own page types as its form, once found, each statement stepped over before it, newest
    first, its reading when fetched and its failure."""

    document: SettlingDocument
    status: DocumentStatus
    name: str | None = None
    passed_over: tuple[PassedOver, ...] = ()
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

    def reads(self) -> tuple[ReadDocument, ...]:
        """The file read for each of the set's documents, in the set's order. A document that was
        not read has none."""
        return tuple(
            ReadDocument(
                role=each.document.role,
                filing=each.document.filing,
                document=each.reading.document_name,
            )
            for each in self.documents
            if each.status == "read" and each.reading is not None
        )


def phrases_asked(phrases: Sequence[SettlingPhrase]) -> tuple[str, ...]:
    """The phrases a document is read for, each once and in the set's order, for this step and for
    the read step, which reads the same document's start again (D97)."""
    return tuple(dict.fromkeys(phrase.phrase for phrase in phrases))


def settle_step(
    ingestion: IngestionService,
    company: ResolvedCompany,
    result: RouteResult,
    ipo: Lookup,
    form25: Sequence[Form25Lookup],
    earlier: Sequence[SettlingDocument],
) -> tuple[RouteResult, SettleStep]:
    """The result, settled when a document was read for every filing of the set and its phrases
    settle it, and the step. The earlier statements are what earlier_statements gives for the same
    record and result."""
    candidates = result.candidates
    if candidates is None:
        return result, SettleStep("not_needed")
    phrases = candidates.settle_by
    if not any(phrase.status == "calibrated" for phrase in phrases):
        return result, SettleStep("no_calibrated_phrase", phrases)
    if _withheld(ipo, form25):
        return result, SettleStep("withheld", phrases)
    wanted = phrases_asked(phrases)
    documents = tuple(
        _document(ingestion, company, own, earlier, wanted) for own in candidates.documents
    )
    step = SettleStep("read", phrases, documents, TEXT_RULES, READING_RULES)
    if any(document.status != "read" for document in documents):
        return result, step
    settlements = _settlements(phrases, documents)
    return settled(result, step.reads(), earlier, settlements), step


def _withheld(ipo: Lookup, form25: Sequence[Form25Lookup]) -> bool:
    """The IPO header lookup was needed and failed, or a Form 25 looked up was not read as a
    delisting or a class removal: limit_reached, no_document, unavailable or not_read."""
    if ipo.filing is not None and ipo.error is not None:
        return True
    return any(lookup.reading is None or lookup.reading.effect not in _DECIDED for lookup in form25)


def _document(
    ingestion: IngestionService,
    company: ResolvedCompany,
    own: SettlingDocument,
    earlier: Sequence[SettlingDocument],
    phrases: Sequence[str],
) -> SettleDocument:
    """The set's own filing, then the entry's earlier ones of its role, newest first: the first
    that is not stepped over is the answer, whatever became of it. When every one is stepped over,
    none holds a prospectus and the last is shown."""
    passed: list[PassedOver] = []
    for looked in (own, *(each for each in earlier if each.role == own.role)):
        found = _look(ingestion, company, looked, phrases)
        if not isinstance(found, PassedOver):
            return found._replace(passed_over=tuple(passed))
        passed.append(found)
    last = passed[-1]
    return SettleDocument(last.document, "no_prospectus", last.note.document_name, tuple(passed))


def _look(
    ingestion: IngestionService,
    company: ResolvedCompany,
    looked: SettlingDocument,
    phrases: Sequence[str],
) -> SettleDocument | PassedOver:
    """One filing: its own index page, then the one file that page types as its form, stepped over
    when it is a registration statement with no prospectus in it, else read."""
    filing, name = looked.filing, None
    try:
        typed = typed_file(filing, ingestion.filing_documents(company, filing.accession_no))
        if not isinstance(typed, ListedDocument):
            return SettleDocument(looked, "no_document")
        name = typed.filename
        raw = ingestion.primary_document(company, filing.accession_no, name)
    except LOOKUP_FAILURES as error:
        return SettleDocument(looked, "unavailable", name, error=error)
    if looked.role == "registration_statement":
        note = exhibit_note(raw.content, name, cik=filing.cik, accession=filing.accession_no)
        if note is not None:
            return PassedOver(looked, note)
    reading = read_settling(
        raw.content, name, cik=filing.cik, accession=filing.accession_no, phrases=phrases
    )
    status: DocumentStatus = "read" if reading.not_read is None else "not_read"
    return SettleDocument(looked, status, name, reading=reading)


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
