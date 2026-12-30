from __future__ import annotations

from collections.abc import Sequence
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from listinglens.core.errors import InputValidationError
from listinglens.domain.citation import PassageLocator
from listinglens.domain.identifiers import AccessionNumber, Cik

# The facts read from a prospectus's sections by a small model (D98): the underwriters and whether
# they must buy, the auditor and its location, and whether the company has a VIE structure. Each is
# one of four outcomes, and only Confirmed is a fact: code found its quote in the document and the
# quote passed every check. Unconfirmed carries what the model claimed and nothing to rest it on,
# under another field name and with no base class in common, so it cannot be used as a fact by
# mistake. The models check what they claim, so a wrong one cannot be built by hand either. The
# summary has a fifth outcome (D99): the model was not asked about it.
STRICT = ConfigDict(frozen=True, strict=True, extra="forbid")
Commitment = Literal["firm_commitment", "best_efforts"]
VieAnswer = Literal["uses_one", "ended", "has_none"]
Unproven = Literal[
    "no_quote",
    "quote_too_short",
    "quote_too_long",
    "quote_not_found",
    "name_not_in_section",
    "name_not_in_quote",
    "words_missing",
    "not_shown_as_underwriter",
    "parts_disagree",
    "section_disagrees",
]
Unread = Literal[
    "section_missing",  # the contents list no such section, which says nothing of the document
    "section_repeated",  # the contents list it more than once, and picking one would hide the other
    "section_too_long",
    "marker_in_section",
    "answer_invalid",
    "not_silent",  # the model said not stated, and the section or the model's own quote speaks
    "refused",
    "cut_off",
    "context_full",
    "provider_failed",
    "budget_stopped",
]


def _refuse(field: str, value: str) -> InputValidationError:
    return InputValidationError(field=field, value=value)


class Confirmed[A: str](BaseModel):
    """An answer whose quote stands in the document and passed every check, with its citation, or
    two when a company's cover and its structure section agree."""

    model_config = STRICT

    status: Literal["confirmed"] = "confirmed"
    answer: A
    citations: Annotated[tuple[PassageLocator, ...], Field(min_length=1, max_length=2)]


class Unconfirmed[A: str](BaseModel):
    """What the model claimed and code could not confirm (Austin, 2026-12-24). It is never a fact:
    it has no citation, and its claim is not called an answer."""

    model_config = STRICT

    status: Literal["unconfirmed"] = "unconfirmed"
    claimed: A
    reason: Unproven


class NotStated(BaseModel):
    """The section was read and does not state the fact. It never means no."""

    model_config = STRICT

    status: Literal["not_stated"] = "not_stated"


class FactNotRead(BaseModel):
    """No answer that can be used was obtained, for one reason."""

    model_config = STRICT

    status: Literal["not_read"] = "not_read"
    reason: Unread


class SummaryNotAsked(BaseModel):
    """The model was not asked about the summary: another section speaks or could not be read, the
    contents list no summary, or no name of the structure and no word of control stands in it."""

    model_config = STRICT

    status: Literal["not_asked"] = "not_asked"
    reason: Literal["not_needed", "no_summary", "no_words"]


NameFact = Confirmed[str] | Unconfirmed[str] | NotStated | FactNotRead
VieFact = Confirmed[VieAnswer] | Unconfirmed[VieAnswer] | NotStated | FactNotRead
SummaryVie = (
    Confirmed[VieAnswer] | Unconfirmed[VieAnswer] | NotStated | FactNotRead | SummaryNotAsked
)


def _one_citation(field: str, fact: BaseModel) -> None:
    """A fact of one section rests on one quote. Only a company's VIE answer may have two."""
    if isinstance(fact, Confirmed) and len(fact.citations) != 1:
        raise _refuse(field, f"{len(fact.citations)} citations")


def _named_in_its_quote(field: str, fact: BaseModel) -> None:
    """A confirmed name or place stands in its own quote, any run of whitespace equal to another."""
    _one_citation(field, fact)
    if isinstance(fact, Confirmed):
        name, quote = str(fact.answer), fact.citations[0].anchor_text
        if not name.strip() or " ".join(name.split()) not in " ".join(quote.split()):
            raise _refuse(field, name)


class UnderwritingFacts(BaseModel):
    """The underwriters in the model's order, each confirmed or not by itself, and what they must
    buy."""

    model_config = STRICT

    underwriters: tuple[Confirmed[str] | Unconfirmed[str], ...] | NotStated | FactNotRead
    commitment: Confirmed[Commitment] | Unconfirmed[Commitment] | NotStated | FactNotRead

    @model_validator(mode="after")
    def _facts_fit(self) -> UnderwritingFacts:
        if isinstance(self.underwriters, tuple):
            if not self.underwriters:
                raise _refuse("underwriters", "an empty list")
            for each in self.underwriters:
                _named_in_its_quote("underwriters", each)
        _one_citation("commitment", self.commitment)
        return self


class AuditorFacts(BaseModel):
    model_config = STRICT

    auditor: NameFact
    location: NameFact

    @model_validator(mode="after")
    def _facts_fit(self) -> AuditorFacts:
        _named_in_its_quote("auditor", self.auditor)
        _named_in_its_quote("location", self.location)
        return self


class VieDisagreement(BaseModel):
    """The cover and the structure section give different answers, and neither is picked."""

    model_config = STRICT

    status: Literal["disagreement"] = "disagreement"
    cover: Confirmed[VieAnswer] | Unconfirmed[VieAnswer]
    structure: Confirmed[VieAnswer] | Unconfirmed[VieAnswer]

    @model_validator(mode="after")
    def _they_differ(self) -> VieDisagreement:
        _one_citation("cover", self.cover)
        _one_citation("structure", self.structure)
        if _given(self.cover) == _given(self.structure):
            raise _refuse("structure", str(_given(self.structure)))
        return self


def _given(fact: VieFact) -> VieAnswer | None:
    """The answer a section gives, confirmed or not, or None when it gives none."""
    if isinstance(fact, Confirmed):
        return fact.answer
    return fact.claimed if isinstance(fact, Unconfirmed) else None


def _failed(facts: Sequence[VieFact]) -> FactNotRead | None:
    """The first section that exists and was not read. One that the contents do not list has not
    failed."""
    for fact in facts:
        if isinstance(fact, FactNotRead) and fact.reason != "section_missing":
            return fact
    return None


def company_vie(cover: VieFact, structure: VieFact) -> VieFact | VieDisagreement:
    """What the cover and the structure section say together: the one that speaks, both cited when
    they agree, and a disagreement when they differ. An unconfirmed claim can cause a disagreement
    and can never confirm anything. When one section exists and was not read, only uses_one stands:
    nothing else, silence included, is the company's answer while that section might have said
    otherwise."""
    both = (cover, structure)
    speak = [fact for fact in both if isinstance(fact, Confirmed | Unconfirmed)]
    if len(speak) == 2 and _given(cover) != _given(structure):
        return VieDisagreement(cover=speak[0], structure=speak[1])
    failed = _failed(both)
    if failed is not None and not (speak and _given(speak[0]) == "uses_one"):
        return failed
    confirmed = [fact for fact in speak if isinstance(fact, Confirmed)]
    if len(confirmed) == 2:
        cited = tuple(place for fact in confirmed for place in fact.citations)
        return Confirmed[VieAnswer](answer=confirmed[0].answer, citations=cited)
    if speak:
        return confirmed[0] if confirmed else speak[0]
    if isinstance(cover, FactNotRead) and isinstance(structure, FactNotRead):
        return cover
    return NotStated()


def summary_needed(cover: VieFact, structure: VieFact) -> bool:
    """Whether both sections say nothing of a VIE: each was read and is silent, or the contents list
    none of its kind. One that was not read for any other reason might have spoken."""
    missing = FactNotRead(reason="section_missing")
    return all(isinstance(fact, NotStated) or fact == missing for fact in (cover, structure))


def document_vie(
    cover: VieFact, structure: VieFact, summary: SummaryVie
) -> VieFact | VieDisagreement:
    """One company's answer from its three sections. The summary is asked only when the two others
    say nothing, and then what it gives is the answer. Refused when it was asked without need, or
    when its reason for not being asked is not the right one."""
    needed = summary_needed(cover, structure)
    if isinstance(summary, SummaryNotAsked):
        if needed == (summary.reason == "not_needed"):
            raise _refuse("summary_vie", summary.reason)
        return company_vie(cover, structure)
    if not needed:
        raise _refuse("summary_vie", summary.status)
    return summary


class StatementFacts(BaseModel):
    """The facts of one document, with the model and the versions they were read under. Every
    citation is of this document, and the company's VIE answer is what its three VIE sections
    give."""

    model_config = STRICT

    cik: Cik
    accession_no: AccessionNumber
    document_name: str
    model: str
    prompt_version: str
    reading_rules: str
    underwriting: UnderwritingFacts
    auditor: AuditorFacts
    cover_vie: VieFact
    structure_vie: VieFact
    summary_vie: SummaryVie
    vie: VieFact | VieDisagreement

    @model_validator(mode="after")
    def _one_document(self) -> StatementFacts:
        held = self.underwriting.underwriters
        names: tuple[BaseModel, ...] = held if isinstance(held, tuple) else ()
        facts = (*names, self.underwriting.commitment, self.auditor.auditor, self.auditor.location)
        here = (self.cik, self.accession_no, self.document_name)
        for fact in (*facts, self.cover_vie, self.structure_vie, self.summary_vie):
            for place in fact.citations if isinstance(fact, Confirmed) else ():
                if (place.cik, place.accession_no, place.document_name) != here:
                    raise _refuse("citations", place.accession_no.dashed)
        return self

    @model_validator(mode="after")
    def _the_company_s_answer(self) -> StatementFacts:
        _one_citation("cover_vie", self.cover_vie)
        _one_citation("structure_vie", self.structure_vie)
        _one_citation("summary_vie", self.summary_vie)
        if self.vie != document_vie(self.cover_vie, self.structure_vie, self.summary_vie):
            raise _refuse("vie", self.vie.status)
        return self
