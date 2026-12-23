from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from listinglens.core.errors import InputValidationError
from listinglens.domain.pathway import Pathway
from listinglens.domain.settling import SettlingUnread
from listinglens.tools import route_settle_text as t
from listinglens.tools.echo import TOOL_CONFIG
from listinglens.tools.models_removal import LookupFailure, QuoteView
from listinglens.tools.models_structure import SecRecordCitationView
from listinglens.tools.route_text import LOOKUP_ERROR

# classify_pathway's settlement (D86): for each candidate filing, the filing looked at last and the
# file its own document list types as its form, whether its start was read, each statement stepped
# over before it with the filer's own note (D97), the first phrase found for each route, quoted, and
# the route they settle. The literals are the route layer's and the settle step's, declared again
# because only the projection, the service and the step may import routes/; a test pins each one. A
# quote is filing text, marked as data.
Role = Literal[
    "registration_statement", "final_prospectus", "merger_registration", "merger_prospectus"
]
PhraseStatus = Literal["provisional", "calibrated", "blocking"]
SettleStatus = Literal["not_needed", "no_calibrated_phrase", "withheld", "read"]
DocumentStatus = Literal["read", "no_document", "no_prospectus", "unavailable", "not_read"]
_MOST_PASSED = 3  # the steps back one call takes, and one more when none holds a prospectus


def _refuse(field: str, value: str) -> InputValidationError:
    return InputValidationError(field=field, value=value)


class FoundPhraseView(BaseModel):
    model_config = TOOL_CONFIG

    route: Pathway = Field(description=t.FOUND_ROUTE)
    phrase: str = Field(description=t.FOUND_PHRASE)
    status: PhraseStatus = Field(description=t.FOUND_STATUS)
    uses: int = Field(description=t.USES)
    quote: QuoteView = Field(description=t.QUOTE)


class PassedOverView(BaseModel):
    model_config = TOOL_CONFIG

    filing: SecRecordCitationView = Field(description=t.PASSED_FILING)
    note: QuoteView = Field(description=t.PASSED_NOTE)

    @model_validator(mode="after")
    def _note_fits(self) -> PassedOverView:
        """The note is quoted from the filing stepped over."""
        if (self.note.cik, self.note.accession_no) != (self.filing.cik, self.filing.accession_no):
            raise _refuse("settlement.passed_over", self.note.accession_no)
        return self


class SettlementDocumentView(BaseModel):
    model_config = TOOL_CONFIG

    role: Role = Field(description=t.ROLE)
    filing: SecRecordCitationView = Field(description=t.FILING)
    document: str | None = Field(description=t.DOCUMENT)
    status: DocumentStatus = Field(description=t.DOCUMENT_STATUS)
    error: LookupFailure | None = Field(description=LOOKUP_ERROR)
    not_read: SettlingUnread | None = Field(description=t.NOT_READ)
    found: tuple[FoundPhraseView, ...] = Field(description=t.FOUND)
    passed_over: tuple[PassedOverView, ...] = Field(description=t.PASSED_OVER)

    @model_validator(mode="after")
    def _status_fits(self) -> SettlementDocumentView:
        """An error exactly when unavailable, a reason exactly when not_read, no name when
        no_document and otherwise only when unavailable, and phrases only when read, at most one
        per route, each quoted from this filing's own document."""
        here = (self.filing.cik, self.filing.accession_no, self.document)
        fits = (
            (self.error is not None) == (self.status == "unavailable")
            and (self.not_read is not None) == (self.status == "not_read")
            and (self.document is None or self.status != "no_document")
            and (self.document is not None or self.status in ("no_document", "unavailable"))
            and (not self.found or self.status == "read")
            and len({found.route for found in self.found}) == len(self.found)
            and all(
                (f.quote.cik, f.quote.accession_no, f.quote.document_name) == here
                for f in self.found
            )
        )
        if not fits:
            raise _refuse("settlement.documents", self.status)
        return self

    @model_validator(mode="after")
    def _passed_over_fits(self) -> SettlementDocumentView:
        """Only a registration statement is stepped over, none twice and newest first, at most
        three. This filing is one of them exactly when none holds a prospectus: then it is the
        last, under the file name its note is quoted from."""
        passed = [view.filing for view in self.passed_over]
        days = [str(filing.filed_date) for filing in passed]
        none = self.status == "no_prospectus"
        fits = (
            (not passed or self.role == "registration_statement")
            and len({filing.accession_no for filing in passed}) == len(passed)
            and days == sorted(days, reverse=True)
            and len(passed) <= _MOST_PASSED + none
            and none == (self.filing in passed)
        )
        if fits and none:
            last = self.passed_over[-1]
            fits = (last.filing, last.note.document_name) == (self.filing, self.document)
        if not fits:
            raise _refuse("settlement.passed_over", self.status)
        return self


class SettlementView(BaseModel):
    model_config = TOOL_CONFIG

    status: SettleStatus = Field(description=t.STATUS)
    text_rules: str | None = Field(description=t.TEXT_RULES)
    reading_rules: str | None = Field(description=t.READING_RULES)
    documents: tuple[SettlementDocumentView, ...] = Field(description=t.DOCUMENTS)
    settled: Pathway | None = Field(description=t.SETTLED)

    @model_validator(mode="after")
    def _status_fits(self) -> SettlementView:
        """Documents and both rule versions exactly when read, and settled the one route the
        calibrated phrases found name, with every document read and no blocking phrase found."""
        read = self.status == "read"
        if (
            read != bool(self.documents)
            or read != (self.text_rules is not None)
            or read != (self.reading_rules is not None)
            or self.settled != settled_route(self.documents)
        ):
            raise _refuse("settlement", self.status)
        return self


def settled_route(documents: tuple[SettlementDocumentView, ...]) -> Pathway | None:
    found = [f for document in documents for f in document.found]
    routes = {f.route for f in found if f.status == "calibrated"}
    if (
        len(routes) != 1
        or any(f.status == "blocking" for f in found)
        or any(document.status != "read" for document in documents)
    ):
        return None
    return next(iter(routes))
