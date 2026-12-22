from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

from listinglens.core.errors import FactInvalid
from listinglens.memo import vocab_v2 as v
from listinglens.memo.citations import Cik10
from listinglens.memo.values import Identity
from listinglens.tools.echo import TOOL_CONFIG

# The typed values of the v2 kinds (D88): the company as the SEC's record states it, its route to
# market, and the warnings in its own filings. As in values.py, every model is frozen, strict and
# closed, tagged by `type`, and holds dates, counts, booleans, members of the closed vocabularies
# and bounded ASCII labels from the SEC's record. It never holds a quote, a phrase found in a
# filing, a document name or a URL: a flag's quote goes to the fact set's quote table (ruling 1).
SecCode = Annotated[str, StringConstraints(pattern=r"^[A-Z0-9]{1,4}$")]
Item = Annotated[str, StringConstraints(pattern=r"^[0-9]{1,2}\.[0-9]{2}$")]
Count = Annotated[int, Field(ge=0)]


class _Value(BaseModel):
    model_config = TOOL_CONFIG


def _refuse(kind: str, why: str) -> FactInvalid:
    return FactInvalid(kind, why)


class IncorporationValue(_Value):
    type: Literal["incorporation"] = "incorporation"
    code: SecCode
    place: Identity | None
    as_of: v.AsOf


class BusinessAddressValue(_Value):
    type: Literal["business_address"] = "business_address"
    city: Identity | None
    code: SecCode | None
    place: Identity | None
    as_of: v.AsOf

    @model_validator(mode="after")
    def _a_place_has_its_code(self) -> BusinessAddressValue:
        if self.place is not None and self.code is None:
            raise _refuse(self.type, "a place without its code")
        return self


class FilerFormsValue(_Value):
    type: Literal["filer_forms"] = "filer_forms"
    files_as: v.FilesAs
    form_type: Identity | None
    filed: date | None
    as_of: v.AsOf

    @model_validator(mode="after")
    def _the_deciding_filing_fits(self) -> FilerFormsValue:
        none = self.files_as == "no_deciding_filing"
        if (self.form_type is None) != none or (self.filed is None) != none:
            raise _refuse(self.type, "the deciding filing does not fit files_as")
        return self


class FilerCategoryValue(_Value):
    type: Literal["filer_category"] = "filer_category"
    category: Identity
    as_of: v.AsOf


class RouteValue(_Value):
    type: Literal["route"] = "route"
    outcome: v.Outcome
    route: v.Route | None
    candidates: tuple[v.Route, ...]
    reason: v.Reason | None
    settlement: v.SettleStatus
    settled_by: v.SettledBy | None
    phrase: v.Phrase | None
    stage: v.Stage | None
    stage_on: date | None
    counterparty_cik: Cik10 | None

    @model_validator(mode="after")
    def _the_parts_fit_the_outcome(self) -> RouteValue:
        is_route = self.outcome == "route"
        fits = (self.route is not None) == is_route == (self.settled_by is not None)
        fits = fits and bool(self.candidates) == (self.reason is not None)
        fits = fits and (self.outcome != "candidates" or bool(self.candidates))
        fits = fits and (self.phrase is not None) == (self.settled_by == "phrase")
        fits = fits and (self.stage is None) == (self.stage_on is None)
        if not fits:
            raise _refuse(self.type, "the route's parts do not fit its outcome")
        return self


class RouteQuestionValue(_Value):
    type: Literal["route_question"] = "route_question"
    asked: v.Route
    relation: v.Relation


class LookupValue(_Value):
    type: Literal["lookup"] = "lookup"
    tool: v.LookupTool
    lookup: v.LookupName
    error: v.LookupReason

    @model_validator(mode="after")
    def _only_an_abandonment_search_has_a_limit(self) -> LookupValue:
        """The limit's words are about the three searches for an SEC order (D96), so no other
        lookup may give it. A Form 25 past its own limit writes no fact."""
        if self.error == "limit_reached" and self.lookup != "abandonment":
            raise _refuse(self.type, "only an abandonment search may be past the limit")
        return self


class FlagWindowValue(_Value):
    type: Literal["flag_window"] = "flag_window"
    first_day: date
    last_day: date

    @model_validator(mode="after")
    def _the_window_is_ordered(self) -> FlagWindowValue:
        if self.first_day > self.last_day:
            raise _refuse(self.type, "the window ends before it begins")
        return self


class FlagValue(_Value):
    type: Literal["flag"] = "flag"
    flag: v.FlagKind
    severity: v.Severity
    window: v.WindowMark
    on: date
    form_type: Identity
    filed: date
    period: date | None
    report_filed: date | None
    detail: v.Detail | None
    item: Item | None
    letter: bool

    @model_validator(mode="after")
    def _the_flag_fits_its_kind(self) -> FlagValue:
        if self.severity != v.SEVERITY[self.flag]:
            raise _refuse(self.type, "the severity is not its kind's fixed severity")
        if self.letter and self.flag != "reported_auditor_change":
            raise _refuse(self.type, "a letter beside a flag of another kind")
        return self


class DeadlinesValue(_Value):
    type: Literal["deadlines"] = "deadlines"
    status: v.DeadlineStatus
    side: v.Side | None
    years_checked: Count
    stopped_by: v.StopKind | None

    @model_validator(mode="after")
    def _the_parts_fit_the_status(self) -> DeadlinesValue:
        computed = self.status == "computed"
        idle = self.years_checked == 0 and self.stopped_by is None
        if (self.side is not None) != computed or not (computed or idle):
            raise _refuse(self.type, "the parts do not fit the status")
        return self


class SearchValue(_Value):
    type: Literal["search"] = "search"
    search: v.SearchName
    status: v.SearchStatus
    matched: Count
    read: Count
    after_decision: Count | None
    limit_reached: Count
    not_in_record: Count
    truncated: bool
    unavailable: Count
    mentions: Count
    kinds_not_looked_for: tuple[v.FlagKind, ...]

    @model_validator(mode="after")
    def _the_parts_fit_the_search(self) -> SearchValue:
        """after_decision exactly for the two searches that have it (D87), and the kinds not
        looked for are the search's own, sorted, and only when it failed."""
        missed = list(self.kinds_not_looked_for)
        fits = (self.after_decision is None) == (self.search == "notice")
        fits = fits and missed == sorted(set(missed))
        fits = fits and set(missed) <= set(v.SEARCH_KINDS[self.search])
        fits = fits and (not missed or self.status == "unavailable")
        if not fits:
            raise _refuse(self.type, "the parts do not fit the search")
        return self


class AuditorNoteValue(_Value):
    type: Literal["auditor_note"] = "auditor_note"
    covers: Annotated[int, Field(ge=1)]
    business_address: SecCode | None
    filer_category: Identity | None
    filer_forms: v.FilesAs | None

    @model_validator(mode="after")
    def _the_category_goes_with_the_forms(self) -> AuditorNoteValue:
        if (self.filer_category is None) != (self.filer_forms is None):
            raise _refuse(self.type, "the category and the forms come together")
        return self
