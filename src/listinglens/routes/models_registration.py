"""The filing row every route model cites, and the entry registration and first listing that rest
on it (D78), moved out of routes/models.py so it stays under the line cap (D96). routes/models.py
imports STRICT and each class back under the same name, so every caller keeps its import and each
class is the same object."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, model_validator

from listinglens.core.errors import InputValidationError
from listinglens.domain.identifiers import AccessionNumber, Cik

STRICT = ConfigDict(frozen=True, strict=True, extra="forbid")


def _refuse(field: str, value: str) -> InputValidationError:
    return InputValidationError(field=field, value=value)


class CitedFiling(BaseModel):
    """One filing row of one company's submissions record."""

    model_config = STRICT

    cik: Cik
    accession_no: AccessionNumber
    form_type: str
    filed_date: date


class Registration(BaseModel):
    """The entry registration, which is its file number. Drafts are the confidential submissions
    before its first public statement, counted only once that statement is filed: the SEC
    publishes them later and the record does not say when."""

    model_config = STRICT

    file_number: str
    began: CitedFiling
    drafts: int
    first_draft: date | None
    amendments: int
    post_effective_amendments: int

    @model_validator(mode="after")
    def _drafts_fit(self) -> Registration:
        if (self.drafts == 0) != (self.first_draft is None):
            raise _refuse("drafts", str(self.drafts))
        return self


class Listing(BaseModel):
    """The first exchange registration (Form 8-A12B) of a class and its exchange's certification.
    The registration takes effect on the latest of the 8-A12B, the certification and the entry's
    effectiveness (Rule 12d1-2). effective_on is null when the record does not show it took
    effect. The record does not say which class it registers (common shares, ADSs, units,
    warrants or notes)."""

    model_config = STRICT

    registered: CitedFiling
    certified: CitedFiling | None
    effective_on: date | None

    @model_validator(mode="after")
    def _effect_fits(self) -> Listing:
        if self.effective_on is None:
            return self
        if self.certified is None or self.effective_on < max(
            self.registered.filed_date, self.certified.filed_date
        ):
            raise _refuse("effective_on", self.effective_on.isoformat())
        return self
