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

# classify_pathway's settlement (D86): whether the start of each candidate document was read, the
# first phrase found there for each route, quoted, and the route they settle. The literals are the
# route layer's and the settle step's, declared again because only the projection, the service
# and the step may import routes/; a test pins each one. A quote is filing text, marked as data.
Role = Literal[
    "registration_statement", "final_prospectus", "merger_registration", "merger_prospectus"
]
PhraseStatus = Literal["provisional", "calibrated", "blocking"]
SettleStatus = Literal["not_needed", "no_calibrated_phrase", "withheld", "read"]
DocumentStatus = Literal["read", "no_document", "unavailable", "not_read"]


def _refuse(field: str, value: str) -> InputValidationError:
    return InputValidationError(field=field, value=value)


class FoundPhraseView(BaseModel):
    model_config = TOOL_CONFIG

    route: Pathway = Field(description=t.FOUND_ROUTE)
    phrase: str = Field(description=t.FOUND_PHRASE)
    status: PhraseStatus = Field(description=t.FOUND_STATUS)
    uses: int = Field(description=t.USES)
    quote: QuoteView = Field(description=t.QUOTE)


class SettlementDocumentView(BaseModel):
    model_config = TOOL_CONFIG

    role: Role = Field(description=t.ROLE)
    filing: SecRecordCitationView = Field(description=t.FILING)
    document: str | None = Field(description=t.DOCUMENT)
    status: DocumentStatus = Field(description=t.DOCUMENT_STATUS)
    error: LookupFailure | None = Field(description=LOOKUP_ERROR)
    not_read: SettlingUnread | None = Field(description=t.NOT_READ)
    found: tuple[FoundPhraseView, ...] = Field(description=t.FOUND)

    @model_validator(mode="after")
    def _status_fits(self) -> SettlementDocumentView:
        """An error exactly when unavailable, a reason exactly when not_read, no name exactly
        when no_document, and phrases only when read, at most one per route, each quoted from
        this filing's own document."""
        here = (self.filing.cik, self.filing.accession_no, self.document)
        fits = (
            (self.error is not None) == (self.status == "unavailable")
            and (self.not_read is not None) == (self.status == "not_read")
            and (self.document is None) == (self.status == "no_document")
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
