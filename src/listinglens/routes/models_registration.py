"""The filing row every route model cites, and the entry registration and first listing that rest
on it (D78), moved out of routes/models.py so it stays under the line cap (D96). routes/models.py
imports STRICT and each class back under the same name, so every caller keeps its import and each
class is the same object."""

from __future__ import annotations

from datetime import date
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, model_validator

from listinglens.core.errors import InputValidationError
from listinglens.domain.identifiers import AccessionNumber, Cik

STRICT = ConfigDict(frozen=True, strict=True, extra="forbid")
RegistrationKind = Literal["offering", "merger"]
# What is known of an SEC order declaring a registration abandoned (D96): not_needed when it was
# not searched for, else the search's own status. The last two say nothing either way.
AbandonmentState = Literal["not_needed", "not_found", "abandoned", "unavailable", "limit_reached"]
UNREAD: Final[frozenset[AbandonmentState]] = frozenset({"unavailable", "limit_reached"})


def _refuse(field: str, value: str) -> InputValidationError:
    return InputValidationError(field=field, value=value)


class CitedFiling(BaseModel):
    """One filing row of one company's submissions record."""

    model_config = STRICT

    cik: Cik
    accession_no: AccessionNumber
    form_type: str
    filed_date: date


def _order_fits(state: AbandonmentState, order: CitedFiling | None) -> None:
    if (order is not None) != (state == "abandoned"):
        raise _refuse("abandoned_by", state)


class Registration(BaseModel):
    """The entry registration, which is its file number. Drafts are the confidential submissions
    before its first public statement, counted only once that statement is filed: the SEC
    publishes them later and the record does not say when. abandonment is not_needed when it was not
    searched for, and also in every answer given with no findings at all (D96)."""

    model_config = STRICT

    file_number: str
    began: CitedFiling
    drafts: int
    first_draft: date | None
    amendments: int
    post_effective_amendments: int
    abandonment: AbandonmentState = "not_needed"
    abandoned_by: CitedFiling | None = None

    @model_validator(mode="after")
    def _drafts_fit(self) -> Registration:
        if (self.drafts == 0) != (self.first_draft is None):
            raise _refuse("drafts", str(self.drafts))
        _order_fits(self.abandonment, self.abandoned_by)
        return self


class OtherRegistration(BaseModel):
    """A registration other than the entry (D96): its statements by date, its own drafts, and how
    it stands: the EFFECT, the RW and the SEC order, each cited when the record or search has it."""

    model_config = STRICT

    file_number: str
    kind: RegistrationKind
    began_on: date
    latest_on: date
    statements: int
    drafts: int
    first_draft: date | None
    effective: CitedFiling | None
    withdrawn: CitedFiling | None
    abandonment: AbandonmentState
    abandoned_by: CitedFiling | None

    @model_validator(mode="after")
    def _order_and_drafts_fit(self) -> OtherRegistration:
        if (self.drafts == 0) != (self.first_draft is None):
            raise _refuse("drafts", str(self.drafts))
        _order_fits(self.abandonment, self.abandoned_by)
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
