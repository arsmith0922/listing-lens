from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from listinglens.core.errors import InputValidationError
from listinglens.domain.company import ResolvedCompany
from listinglens.domain.settling import SettlingReading
from listinglens.domain.statement import SectionsUnread, StatementSections
from listinglens.ingestion.service import IngestionService
from listinglens.reader.sections import read_sections
from listinglens.reader.settling import read_settling
from listinglens.routes.document import (
    DocumentChoice,
    MainDocument,
    NotRead,
    Untyped,
    document_to_read,
    main_document,
)
from listinglens.routes.models import STRICT, RouteResult, SettlingDocument
from listinglens.tools.models_removal import LookupFailure
from listinglens.tools.project_route import LOOKUP_FAILURES, failure_kind
from listinglens.tools.settle_step import SettleStep, phrases_asked

# The read step (D97), for one company and called by no tool yet: from classify_pathway's settled
# answer to the sections of the document that is read, or to the one reason why nothing is. The
# route layer chooses the filing from the settle step's own reads, so stepping back is never worked
# out a second time. The step then asks again for that filing's index page and its document, which
# the cache keeps for good, and reads the contents. NotRead says that the company is not read,
# DocumentNotRead that its document was chosen and could not be. A page or a document that fails
# with one of the seven kinds is a reason with its kind: any other error is not caught (D80). An
# answer and a settle step that do not belong together are refused. No model is called, and the
# filing's text is data: nothing in it changes what is chosen or how it is cut.
DocumentUnread = Literal[Untyped, "unavailable", "document_changed", SectionsUnread]


class StatementRead(BaseModel):
    """The document that is read: its choice and main document, its sections, and its bytes, which
    every section's text and every quote are checked against. Whoever holds this holds the bytes,
    and nothing else keeps them. They are left out of its printed form."""

    model_config = STRICT

    main: MainDocument
    sections: StatementSections
    body: bytes = Field(repr=False)

    @model_validator(mode="after")
    def _one_document(self) -> StatementRead:
        """The sections are read, and are this document's: its filing, its name and its size."""
        filing, held = self.main.choice.filing, self.sections
        named = (held.cik, held.accession_no, held.document_name, held.document_size)
        own = (filing.cik, filing.accession_no, self.main.document, len(self.body))
        if held.not_read is not None or named != own:
            raise InputValidationError(field="sections", value=filing.accession_no.dashed)
        return self


class DocumentNotRead(BaseModel):
    """The company is read and its document could not be: the filing chosen, the reason, the main
    document once it was found, and the kind of the failure when its page or it was unavailable."""

    model_config = STRICT

    choice: DocumentChoice
    reason: DocumentUnread
    main: MainDocument | None = None
    error: LookupFailure | None = None

    @model_validator(mode="after")
    def _parts_fit(self) -> DocumentNotRead:
        untyped = self.reason in ("no_main_document", "main_document_ambiguous")
        fits = (
            (self.error is not None) == (self.reason == "unavailable")
            and (self.main is None or self.main.choice == self.choice)
            and (self.reason == "unavailable" or untyped == (self.main is None))
        )
        if not fits:
            raise InputValidationError(field="document_not_read", value=self.reason)
        return self


def statement_step(
    ingestion: IngestionService,
    company: ResolvedCompany,
    result: RouteResult,
    step: SettleStep,
    earlier: Sequence[SettlingDocument],
) -> StatementRead | DocumentNotRead | NotRead:
    """The result and the step are what settle_step gave, and the earlier statements what it was
    given. Another company's result, a step with no read for the role chosen, and a read or a list
    of statements stepped over that does not fit the result are refused."""
    if company.cik != result.cik:
        raise InputValidationError(field="company", value=company.cik.padded)
    choice = document_to_read(result, step.reads(), earlier)
    if isinstance(choice, NotRead):
        return choice
    settled = _settled_reading(choice, step)
    accession, main = choice.filing.accession_no, None
    try:
        found = main_document(choice, ingestion.filing_documents(company, accession))
        if not isinstance(found, MainDocument):
            return DocumentNotRead(choice=choice, reason=found)
        main = found
        if main.document != settled.document_name:
            return DocumentNotRead(choice=choice, reason="document_changed", main=main)
        body = ingestion.primary_document(company, accession, main.document).content
    except LOOKUP_FAILURES as error:
        kind = failure_kind(error)
        return DocumentNotRead(choice=choice, reason="unavailable", main=main, error=kind)
    if not _reads_the_same(body, settled, step):
        return DocumentNotRead(choice=choice, reason="document_changed", main=main)
    sections = read_sections(body, main.document, cik=choice.cik, accession=accession)
    if sections.not_read is not None:
        return DocumentNotRead(choice=choice, reason=sections.not_read, main=main)
    return StatementRead(main=main, sections=sections, body=body)


def _settled_reading(choice: DocumentChoice, step: SettleStep) -> SettlingReading:
    """The settle step's own reading of the document chosen. Refused when the statements it stepped
    over are not the ones the choice cites."""
    for each in step.documents:
        stepped_over = tuple(past.document.filing for past in each.passed_over)
        ours = each.document.filing == choice.filing and stepped_over == choice.passed_over
        if ours and each.reading is not None:
            return each.reading
    raise InputValidationError(field="passed_over", value=choice.filing.accession_no.dashed)


def _reads_the_same(body: bytes, settled: SettlingReading, step: SettleStep) -> bool:
    """Whether the document's start gives the settle step's own reading again: the same settling
    phrases, at the same places, with the same quotes. Any other change is not noticed, whether it
    is in the start or past it. The bytes are not compared: two fetches of one document can differ
    by a script tag the SEC adds before its end, which is not text."""
    again = read_settling(
        body,
        settled.document_name,
        cik=settled.cik,
        accession=settled.accession_no,
        phrases=phrases_asked(step.phrases),
    )
    return again == settled
