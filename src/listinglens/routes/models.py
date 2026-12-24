from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Final, Literal

from pydantic import BaseModel, model_validator

from listinglens.core.errors import InputValidationError
from listinglens.domain.identifiers import Cik
from listinglens.domain.issuer import FormerName
from listinglens.domain.pathway import Pathway
from listinglens.domain.settling import PhraseMatch
from listinglens.routes.models_registration import STRICT as STRICT
from listinglens.routes.models_registration import UNREAD
from listinglens.routes.models_registration import AbandonmentState as AbandonmentState
from listinglens.routes.models_registration import CitedFiling as CitedFiling
from listinglens.routes.models_registration import Listing as Listing
from listinglens.routes.models_registration import Registration as Registration

# What the route layer returns (D78): one of three outcomes, every event cited by filing and
# holding as of the cutoff. The one fact that may be the record as the SEC serves it now is a
# blank check's SIC (D79: unless the SEC header of the IPO's registration statement gives it), and
# SpacEvidence says which. STRICT, CitedFiling, Registration and Listing are in
# models_registration.py (D96).
Stage = Literal[
    "in_registration",
    "effective",
    "final_prospectus",
    "listed",
    "merger_pending",
    "merger_completed",
    "withdrawn",
    "abandoned",
    "delisted",
    "deregistered",
]
Outcome = Literal["route", "candidates", "not_established"]
EventKind = Literal[
    "registration_filed",
    "effective",
    "final_prospectus",
    "merger_prospectus",
    "listing_registered",
    "exchange_certified",
    "registered_without_exchange",
    "merger_communication",
    "merger_proxy",
    "merger_completed",
    "shell_merger",
    "withdrawn",
    "abandoned",
    "delisted",
    "deregistered",
    "counterparty_link",
    "listing_transferred",
    "class_removed",
]
Reason = Literal["offering_forms_alike", "blank_check_before_listing", "merger_partner_unknown"]
Role = Literal[
    "registration_statement", "final_prospectus", "merger_registration", "merger_prospectus"
]
# calibrated may settle, provisional never does, and blocking stops any settling (D86).
PhraseStatus = Literal["provisional", "calibrated", "blocking"]
LookedFor = Literal[
    "effective_offering_registration",
    "merger_registration",
    "shell_merger",
    "registration_in_progress",
]
LOOKED_FOR: Final[tuple[LookedFor, ...]] = (
    "effective_offering_registration",
    "merger_registration",
    "shell_merger",
    "registration_in_progress",
)


def _refuse(field: str, value: str) -> InputValidationError:
    return InputValidationError(field=field, value=value)


class RouteEvent(BaseModel):
    model_config = STRICT

    kind: EventKind
    filing: CitedFiling


class StageFact(BaseModel):
    """A stage reached, the day it was reached and the filings it rests on."""

    model_config = STRICT

    stage: Stage
    on: date
    filings: tuple[CitedFiling, ...]


def furthest(stages: Sequence[StageFact], registration: Registration | None) -> Stage | None:
    """The last stage reached. Null with none, and null when it is in_registration and the search
    for an order declaring the entry abandoned did not read (D96): either could be true."""
    last = stages[-1].stage if stages else None
    unread = registration is not None and registration.abandonment in UNREAD
    return None if unread and last == "in_registration" else last


class SpacEvidence(BaseModel):
    """A blank check's SIC and where it came from (D79): the record as the SEC serves it now, or
    the SEC header of the entry's first registration statement, which holds as of that filing and
    so as of the cutoff, and is cited."""

    model_config = STRICT

    cik: Cik
    sic: str
    as_of: Literal["record_as_served", "cutoff"]
    source: Literal["record", "registration_header"]
    filing: CitedFiling | None

    @model_validator(mode="after")
    def _source_fits(self) -> SpacEvidence:
        header = self.source == "registration_header"
        if header != (self.filing is not None) or header != (self.as_of == "cutoff"):
            raise _refuse("spac_evidence", self.source)
        return self


class Counterparty(BaseModel):
    """The listed blank-check company a merger registration's company merged with: named by the
    SEC header of the company's first 425, which appears in both records."""

    model_config = STRICT

    cik: Cik
    link: CitedFiling
    header_sic: str | None
    spac_evidence: SpacEvidence
    completed: CitedFiling | None


class ShellMerger(BaseModel):
    """The 8-K that made a reporting shell an operating company, and what supports it."""

    model_config = STRICT

    merger: CitedFiling
    items: tuple[str, ...]
    reported_before: CitedFiling
    reported_after: CitedFiling | None
    shell_registration: CitedFiling | None
    successors: tuple[CitedFiling, ...]
    former_names: tuple[FormerName, ...]


class SettlingPhrase(BaseModel):
    model_config = STRICT

    route: Pathway
    phrase: str
    roles: tuple[Role, ...]
    status: PhraseStatus


class SettlingDocument(BaseModel):
    """One of the entry's filings by its role, and its primary document as the record names it,
    null when it names none. The name is shown and never decides which file is read: that is the
    one file the filing's own list types as its form (D97)."""

    model_config = STRICT

    role: Role
    filing: CitedFiling
    primary_document: str | None


class ReadDocument(BaseModel):
    """The one file read for one of the set's documents (D97): the filing it is from, which can be
    an earlier statement of the entry, and its name in that filing's own list."""

    model_config = STRICT

    role: Role
    filing: CitedFiling
    document: str


class CandidateSet(BaseModel):
    """Two or more routes the forms cannot separate, the filings all of them rest on, and the
    fixed phrases that would settle them with the filings, by role, they are looked for in first.
    Nothing here reads filing text."""

    model_config = STRICT

    routes: tuple[Pathway, ...]
    why: Reason
    because: str
    evidence: tuple[CitedFiling, ...]
    settle_by: tuple[SettlingPhrase, ...]
    documents: tuple[SettlingDocument, ...]

    @model_validator(mode="after")
    def _routes_fit(self) -> CandidateSet:
        named = {phrase.route for phrase in self.settle_by if phrase.status != "blocking"}
        if len(set(self.routes)) != len(self.routes) or len(self.routes) < 2:
            raise _refuse("candidates", ",".join(self.routes))
        if not named <= set(self.routes):
            raise _refuse("settle_by", ",".join(sorted(named)))
        return self


class Settlement(BaseModel):
    """A route and a use of one of its phrases the reader found (D86): the phrase, its cited match
    and the quote around it, each checked by the reader's own model."""

    model_config = STRICT

    route: Pathway
    found: PhraseMatch


class RouteResult(BaseModel):
    model_config = STRICT

    cik: Cik
    cutoff: date
    outcome: Outcome
    route: Pathway | None
    candidates: CandidateSet | None
    looked_for: tuple[LookedFor, ...]
    stage: Stage | None
    stages: tuple[StageFact, ...]  # every stage reached, in the route's order
    registration: Registration | None
    listing: Listing | None
    events: tuple[RouteEvent, ...]  # oldest first
    counterparty: Counterparty | None
    spac_evidence: SpacEvidence | None
    shell: ShellMerger | None
    settled_by: tuple[Settlement, ...] = ()  # the accepted settlements, when phrases settled it

    @model_validator(mode="after")
    def _parts_fit(self) -> RouteResult:
        none = self.outcome == "not_established"
        settled = bool(self.settled_by)
        fits = (
            (self.outcome == "route") == (self.route is not None)
            and (self.outcome == "candidates" or settled) == (self.candidates is not None)
            and self.looked_for == (LOOKED_FOR if none else ())
            and self.stage == furthest(self.stages, self.registration)
            and (self.counterparty is None or self.route == Pathway.DE_SPAC)
            and (self.shell is not None) == (self.route == Pathway.REVERSE_MERGER)
            and (self.registration is None) == (none or self.shell is not None)
        )
        if not fits:
            raise _refuse("route_result", self.outcome)
        return self

    @model_validator(mode="after")
    def _settled_fits(self) -> RouteResult:
        """A settled result is a route of the set it settled, and every settlement names that route
        with one of the set's calibrated phrases."""
        if not self.settled_by or self.candidates is None:
            return self
        allowed = {
            (self.route, p.phrase) for p in self.candidates.settle_by if p.status == "calibrated"
        }
        named = {(s.route, s.found.phrase) for s in self.settled_by}
        if self.outcome != "route" or self.route not in self.candidates.routes or named - allowed:
            raise _refuse("settled_by", str(self.route))
        return self
