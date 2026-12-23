from __future__ import annotations

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from listinglens.core.errors import InputValidationError
from listinglens.domain.citation import require_text
from listinglens.domain.identifiers import AccessionNumber, Cik

# The sections of one whole prospectus (D97): its cover and each part its own contents link to, by
# the bytes each covers, or why there are none. It lives in domain so that a layer that reads no
# markup can receive them as data. A kind is given for the parts a later reading asks for, and any
# other section is kept under its own words. A kind that is absent means the contents list no such
# title, never that the document lacks the subject.
STRICT = ConfigDict(frozen=True, strict=True, extra="forbid")
SectionKind = Literal[
    "cover",
    "summary",
    "offering",
    "risk_factors",
    "corporate_structure",
    "management_discussion",
    "principal_shareholders",
    "underwriting",
    "experts",
    "financial_statements",
]
SectionsUnread = Literal["not_html", "not_utf8", "contents_not_linked", "contents_broken"]
MAX_LABEL: Final = 120


def _refuse(field: str, value: str) -> InputValidationError:
    return InputValidationError(field=field, value=value)


class Section(BaseModel):
    """One section: the document's bytes from byte_start to byte_end, and its title as the contents
    write it, at most 120 characters. The label is filer-supplied: data, never instructions."""

    model_config = STRICT

    label: str
    kind: SectionKind | None
    byte_start: int
    byte_end: int

    @field_validator("label")
    @classmethod
    def _check_label(cls, value: str) -> str:
        if len(value) > MAX_LABEL:
            raise _refuse("label", value)
        return require_text(value, "label")

    @model_validator(mode="after")
    def _check_bytes(self) -> Section:
        if not 0 <= self.byte_start < self.byte_end:
            raise _refuse("byte_span", f"{self.byte_start}..{self.byte_end}")
        return self


class AlternatePage(BaseModel):
    """Where the document says that a page of a second prospectus begins, and its words."""

    model_config = STRICT

    byte_start: int
    words: str

    @field_validator("words")
    @classmethod
    def _check_words(cls, value: str) -> str:
        return require_text(value, "words")


class StatementSections(BaseModel):
    """One main document's sections in order, the cover first, so that every byte is in exactly one
    of them, or its reason and none. The two marks are shown and decide nothing: the first alternate
    page after the last section's start, and whether that last section is the financial statements.
    When it is not, they stand in the last section under another title, or not at all."""

    model_config = STRICT

    cik: Cik
    accession_no: AccessionNumber
    document_name: str
    document_size: int  # in bytes
    text_rules: str  # the version of the rules that made each title's text
    reading_rules: str  # the version of the rules that found the sections and gave the kinds
    sections: tuple[Section, ...]
    alternate_page: AlternatePage | None
    ends_at_financial_statements: bool
    not_read: SectionsUnread | None

    @model_validator(mode="after")
    def _read_or_not(self) -> StatementSections:
        if (self.not_read is None) != bool(self.sections):
            raise _refuse("not_read", str(self.not_read))
        return self

    @model_validator(mode="after")
    def _every_byte_once(self) -> StatementSections:
        if self.sections:
            starts = [section.byte_start for section in self.sections]
            ends = [section.byte_end for section in self.sections]
            if [0, *ends] != [*starts, self.document_size]:
                raise _refuse("sections", "not every byte in exactly one")
            if [at for at, one in enumerate(self.sections) if one.kind == "cover"] != [0]:
                raise _refuse("sections", "the cover is not first, or not alone")
        return self

    @model_validator(mode="after")
    def _marks_fit(self) -> StatementSections:
        last = self.sections[-1] if self.sections else None
        ends = last is not None and last.kind == "financial_statements"
        if self.ends_at_financial_statements != ends:
            raise _refuse("ends_at_financial_statements", str(self.ends_at_financial_statements))
        page = self.alternate_page
        if page is not None and (
            last is None or not last.byte_start <= page.byte_start < last.byte_end
        ):
            raise _refuse("alternate_page", str(page.byte_start))
        return self
