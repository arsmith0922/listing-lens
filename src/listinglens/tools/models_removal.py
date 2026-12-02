from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from listinglens.core.errors import InputValidationError
from listinglens.domain.removal import ClassReason, Effect, NotRead, Provision, SecurityClass
from listinglens.tools import removal_text as t
from listinglens.tools.echo import TOOL_CONFIG
from listinglens.tools.models_structure import SecRecordCitationView
from listinglens.tools.route_text import LOOKUP_ERROR

# classify_pathway's Form 25 lookups (D81): each Form 25 the delisted stage rested on, what was
# done with it, and when read, its classes, those it could not read (D83) and its box, each with
# its quote. A quote has TextLocator's exact keys, so step 5 can copy it; it is filing text,
# marked as data, and the memo writer never sees it (D53). The literals are domain's own: no
# routes import is needed.
Form25Status = Literal["read", "no_document", "unavailable", "limit_reached"]
LookupFailure = Literal[
    "filing_not_found",
    "company_not_found",
    "malformed_payload",
    "upstream_error",
    "rate_limited",
    "response_too_large",
    "too_many_redirects",
]


class QuoteView(BaseModel):
    model_config = TOOL_CONFIG

    kind: Literal["text"] = Field(description=t.QUOTE_KIND)
    cik: str = Field(description=t.QUOTE_CIK)
    accession_no: str = Field(description=t.QUOTE_ACCESSION)
    document_name: str = Field(description=t.QUOTE_DOCUMENT)
    section_label: str = Field(description=t.QUOTE_SECTION)
    anchor_text: str = Field(description=t.QUOTE_ANCHOR)
    char_start: int = Field(description=t.QUOTE_START)
    char_end: int = Field(description=t.QUOTE_END)


class ClassView(BaseModel):
    model_config = TOOL_CONFIG

    kind: SecurityClass = Field(description=t.CLASS_KIND)
    quote: QuoteView = Field(description=t.CLASS_QUOTE)


class UnreadClassView(BaseModel):
    model_config = TOOL_CONFIG

    reason: ClassReason = Field(description=t.UNREAD_REASON)
    quote: QuoteView | None = Field(description=t.UNREAD_QUOTE)


class ProvisionView(BaseModel):
    model_config = TOOL_CONFIG

    provision: Provision = Field(description=t.PROVISION_BOX)
    quote: QuoteView = Field(description=t.PROVISION_QUOTE)


class Form25LookupView(BaseModel):
    model_config = TOOL_CONFIG

    status: Form25Status = Field(description=t.STATUS)
    filing: SecRecordCitationView = Field(description=t.FILING)
    document: str | None = Field(description=t.DOCUMENT)
    text_rules: str | None = Field(description=t.TEXT_RULES)
    effect: Effect | None = Field(description=t.EFFECT)
    classes: tuple[ClassView, ...] = Field(description=t.CLASSES)
    unread: tuple[UnreadClassView, ...] = Field(description=t.UNREAD)
    not_read: NotRead | None = Field(description=t.NOT_READ)
    provision: ProvisionView | None = Field(description=t.PROVISION)
    error: LookupFailure | None = Field(description=LOOKUP_ERROR)

    @model_validator(mode="after")
    def _status_fits(self) -> Form25LookupView:
        """read has its document, rules and effect and no error; every other status has nothing
        read, and an error exactly when unavailable."""
        read = (self.document, self.text_rules, self.effect)
        if self.status == "read":
            fits = None not in read and self.error is None
        else:
            nothing = read == (None, None, None) and not self.classes and not self.unread
            fits = nothing and self.not_read is None and self.provision is None
            fits = fits and (self.status == "unavailable") == (self.error is not None)
        if not fits:
            raise InputValidationError(field="form25_lookups", value=self.status)
        return self
