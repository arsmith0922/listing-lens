from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Final, Literal

from pydantic import BaseModel, model_validator

from listinglens.core.errors import InputValidationError
from listinglens.domain.filing import ListedDocument
from listinglens.domain.identifiers import Cik
from listinglens.domain.pathway import Pathway
from listinglens.routes.models import (
    STRICT,
    CandidateSet,
    CitedFiling,
    Role,
    RouteResult,
    SettlingDocument,
)

# Which document the reader reads (D94): one for each company, as of the route result's cutoff,
# and only for a settled traditional IPO (Austin's decisions of 2026-12-19). Its candidate set is
# D86's naming of D78's entry, so the entry is read from the result and never derived a second
# time: this module imports no route module but the models. The set's final prospectus when it has
# one, else its registration statement. Then its main document: the one file the filing's own list
# types as the filing's form, never the file the record names. typed_file holds that rule once, for
# this choice and for classify_pathway's settle step (D97).
Untyped = Literal["no_main_document", "main_document_ambiguous"]
NotReadReason = Literal[
    "no_entry",
    "entry_withdrawn",
    "entry_abandoned",
    "not_settled",
    "route_not_read",
    "no_main_document",
    "main_document_ambiguous",
]
_READ: Final[tuple[Role, ...]] = ("final_prospectus", "registration_statement")  # in that order
_DOCUMENT_REASONS: Final[frozenset[NotReadReason]] = frozenset(
    {"no_main_document", "main_document_ambiguous"}
)


class DocumentChoice(BaseModel):
    """The filing the reader reads: its role in the entry, the filing cited, the file the record
    names (never trusted alone) and the day the entry took effect, if it has, as of the cutoff."""

    model_config = STRICT

    cik: Cik
    cutoff: date
    route: Pathway
    file_number: str
    role: Role
    filing: CitedFiling
    named_document: str | None
    effective_on: date | None

    @model_validator(mode="after")
    def _fits(self) -> DocumentChoice:
        """Filed by the cutoff, which a RouteResult does not check of its documents. A settled
        traditional IPO's filing of one of the two roles read, of the company itself. A final
        prospectus never before the entry took effect."""
        if self.filing.filed_date > self.cutoff:
            raise InputValidationError(field="cutoff", value=self.cutoff.isoformat())
        effective = self.effective_on
        fits = (
            self.route == Pathway.TRADITIONAL_IPO
            and self.role in _READ
            and self.filing.cik == self.cik
            and (
                self.role != "final_prospectus"
                or (effective is not None and effective <= self.filing.filed_date)
            )
        )
        if not fits:
            raise InputValidationError(
                field="document_choice", value=self.filing.accession_no.dashed
            )
        return self


class MainDocument(BaseModel):
    """The choice and its main document: the one file its filing lists typed as the filing's form,
    its sequence in that list, and whether the record named that same file."""

    model_config = STRICT

    choice: DocumentChoice
    document: str
    sequence: int
    named_by_record: bool

    @model_validator(mode="after")
    def _named_fits(self) -> MainDocument:
        if self.named_by_record != (self.choice.named_document == self.document):
            raise InputValidationError(field="named_by_record", value=self.document)
        return self


class NotRead(BaseModel):
    """Nothing read, for one reason of the closed seven. The filing is cited only when its own
    document list named no main document or more than one."""

    model_config = STRICT

    cik: Cik
    cutoff: date
    reason: NotReadReason
    filing: CitedFiling | None

    @model_validator(mode="after")
    def _filing_fits(self) -> NotRead:
        if (self.filing is not None) != (self.reason in _DOCUMENT_REASONS):
            raise InputValidationError(field="not_read", value=self.reason)
        return self


def role_document(candidates: CandidateSet) -> SettlingDocument:
    """The set's final prospectus when it has one, else its registration statement, whatever the
    gate says: the recorder names its filings with this too, so the role has one rule."""
    for role in _READ:
        found = [document for document in candidates.documents if document.role == role]
        if len(found) == 1:
            return found[0]
        if found:
            raise InputValidationError(field="documents", value=role)
    raise InputValidationError(field="documents", value=candidates.why)


def _gate(result: RouteResult) -> NotReadReason | None:
    """The first of the five reasons about the route that holds, in the closed order."""
    if result.outcome == "not_established":
        return "no_entry"
    if any(fact.stage == "withdrawn" for fact in result.stages):
        return "entry_withdrawn"
    if any(fact.stage == "abandoned" for fact in result.stages):
        return "entry_abandoned"
    if result.outcome == "candidates":
        return "not_settled"
    if result.route != Pathway.TRADITIONAL_IPO:
        return "route_not_read"
    return None


def document_to_read(result: RouteResult) -> DocumentChoice | NotRead:
    """The filing chosen for a settled traditional IPO, or the reason nothing is read. A document
    filed after the result's cutoff is refused, never read."""
    reason = _gate(result)
    if reason is not None:
        return NotRead(cik=result.cik, cutoff=result.cutoff, reason=reason, filing=None)
    candidates, registration = result.candidates, result.registration
    if candidates is None or registration is None:  # classify settles D86's set, never less
        raise InputValidationError(field="candidates", value=str(result.route))
    document = role_document(candidates)
    effective = [fact.on for fact in result.stages if fact.stage == "effective"]
    return DocumentChoice(
        cik=result.cik,
        cutoff=result.cutoff,
        route=Pathway.TRADITIONAL_IPO,
        file_number=registration.file_number,
        role=document.role,
        filing=document.filing,
        named_document=document.primary_document,
        effective_on=effective[0] if effective else None,
    )


def typed_file(filing: CitedFiling, listed: Sequence[ListedDocument]) -> ListedDocument | Untyped:
    """The one listed file typed as the filing's form, or why there is none: no such file, or more
    than one. The list is the filing's own, from whichever index page it was read. A list that
    repeats a sequence or a file name is refused."""
    sequences = [document.sequence for document in listed]
    names = [document.filename for document in listed]
    if len(set(sequences)) != len(sequences) or len(set(names)) != len(names):
        raise InputValidationError(field="listed", value=filing.accession_no.dashed)
    typed = [document for document in listed if document.document_type == filing.form_type]
    if len(typed) == 1:
        return typed[0]
    return "main_document_ambiguous" if typed else "no_main_document"


def main_document(
    choice: DocumentChoice, listed: Sequence[ListedDocument]
) -> MainDocument | NotRead:
    """The chosen filing's typed file, whatever file the record names, or not read."""
    found = typed_file(choice.filing, listed)
    if not isinstance(found, ListedDocument):
        return NotRead(cik=choice.cik, cutoff=choice.cutoff, reason=found, filing=choice.filing)
    return MainDocument(
        choice=choice,
        document=found.filename,
        sequence=found.sequence,
        named_by_record=found.filename == choice.named_document,
    )
