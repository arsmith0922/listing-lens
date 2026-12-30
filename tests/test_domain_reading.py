"""The outcomes of a reading (D98): what each model refuses, that an unconfirmed claim cannot be
used as a fact, and the company's VIE answer from its two sections."""

from __future__ import annotations

from typing import Generic, get_args

import pytest
from pydantic import BaseModel, ValidationError

from listinglens.core.errors import InputValidationError
from listinglens.domain.citation import PassageLocator
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.reading import (
    AuditorFacts,
    Commitment,
    Confirmed,
    FactNotRead,
    NotStated,
    StatementFacts,
    SummaryNotAsked,
    Unconfirmed,
    UnderwritingFacts,
    Unproven,
    Unread,
    VieAnswer,
    VieDisagreement,
    VieFact,
    company_vie,
)

ACCESSION = AccessionNumber.parse("0001234567-26-000002")
ANSWERS: tuple[VieAnswer, ...] = get_args(VieAnswer)
FAILURES: tuple[Unread, ...] = tuple(r for r in get_args(Unread) if r != "section_missing")
SILENT = NotStated()
REFUSED = (InputValidationError, ValidationError)
MISSING = FactNotRead(reason="section_missing")


def _place(
    text: str = "Alder LLP of Oxford",
    *,
    cik: int = 1,
    accession: AccessionNumber = ACCESSION,
    document: str = "f1.htm",
) -> PassageLocator:
    return PassageLocator(
        cik=Cik.parse(cik),
        accession_no=accession,
        document_name=document,
        section_label="Experts",
        anchor_text=text,
        byte_start=0,
        byte_end=900,
        char_start=10,
        char_end=10 + len(text),
    )


COVER, STRUCTURE = _place("the words of the cover"), _place("the words of the structure")


def _yes(answer: VieAnswer, *places: PassageLocator) -> Confirmed[VieAnswer]:
    return Confirmed[VieAnswer](answer=answer, citations=places or (COVER,))


def _no(answer: VieAnswer, reason: Unproven = "words_missing") -> Unconfirmed[VieAnswer]:
    return Unconfirmed[VieAnswer](claimed=answer, reason=reason)


def _name(name: str, *places: PassageLocator) -> Confirmed[str]:
    return Confirmed[str](answer=name, citations=places or (_place(),))


def _facts(**changed: object) -> StatementFacts:
    held: dict[str, object] = {
        "cik": Cik.parse(1),
        "accession_no": ACCESSION,
        "document_name": "f1.htm",
        "model": "a-model",
        "prompt_version": "1",
        "reading_rules": "1",
        "underwriting": UnderwritingFacts(underwriters=(_name("Alder LLP"),), commitment=SILENT),
        "auditor": AuditorFacts(auditor=_name("Alder LLP"), location=_name("Oxford")),
        "cover_vie": _yes("uses_one"),
        "structure_vie": SILENT,
        "summary_vie": SummaryNotAsked(reason="not_needed"),
        "vie": _yes("uses_one"),
    }
    return StatementFacts.model_validate({**held, **changed})


def test_an_unconfirmed_claim_cannot_be_used_as_a_fact() -> None:
    claim = _no("uses_one")
    assert set(Confirmed[VieAnswer].model_fields) == {"status", "answer", "citations"}
    assert set(type(claim).model_fields) == {"status", "claimed", "reason"}
    assert not hasattr(claim, "answer") and not hasattr(claim, "citations")
    shared = set(Confirmed[VieAnswer].__mro__) & set(type(claim).__mro__)
    assert shared == {*BaseModel.__mro__, Generic}  # no base class of the reading's own
    kinds: tuple[type[BaseModel], ...] = (
        Confirmed[VieAnswer], Unconfirmed[VieAnswer], NotStated, FactNotRead, VieDisagreement
    )  # fmt: skip
    assert len({kind.model_fields["status"].default for kind in kinds}) == 5
    assert (len(get_args(Unproven)), len(get_args(Unread))) == (10, 11)


def test_a_confirmed_answer_has_one_citation_or_two() -> None:
    _yes("ended", COVER, STRUCTURE)
    for places in ((), (COVER, STRUCTURE, COVER)):
        with pytest.raises(REFUSED):
            Confirmed[VieAnswer](answer="ended", citations=places)
    with pytest.raises(REFUSED):
        Confirmed[VieAnswer].model_validate({"answer": "perhaps", "citations": (COVER,)})
    with pytest.raises(REFUSED):
        Unconfirmed[VieAnswer].model_validate(
            {"claimed": "ended", "reason": "no_quote", "citations": (COVER,)}
        )


def test_every_underwriter_stands_in_its_one_quote() -> None:
    good = _name("Alder LLP")
    claim = Unconfirmed[str](claimed="Birch LLP", reason="name_not_in_section")
    wrapped = _name("Alder LLP", _place("by Alder\nLLP now"))
    for firms in ((good,), (claim,), (good, claim), (wrapped, good)):
        UnderwritingFacts(underwriters=firms, commitment=SILENT)
    twice = _name("Alder LLP", _place(), _place())
    for bad in (_name("Birch LLP"), _name("alder LLP"), _name(" "), twice):
        for firms in ((bad,), (good, bad), (bad, good)):
            with pytest.raises(REFUSED):
                UnderwritingFacts(underwriters=firms, commitment=SILENT)
    with pytest.raises(REFUSED):
        UnderwritingFacts(underwriters=(), commitment=SILENT)


def test_a_commitment_has_one_citation() -> None:
    def facts(*places: PassageLocator) -> UnderwritingFacts:
        held = Confirmed[Commitment](answer="best_efforts", citations=places)
        return UnderwritingFacts(underwriters=SILENT, commitment=held)

    facts(COVER)
    with pytest.raises(REFUSED):
        facts(COVER, STRUCTURE)


@pytest.mark.parametrize("field", ["auditor", "location"])
def test_an_auditor_and_its_location_stand_in_their_one_quote(field: str) -> None:
    def facts(fact: Confirmed[str] | NotStated) -> AuditorFacts:
        return AuditorFacts.model_validate({"auditor": SILENT, "location": SILENT, field: fact})

    facts(_name("Alder LLP"))
    for bad in (_name("Birch LLP"), _name(" "), _name("Alder LLP", _place(), _place())):
        with pytest.raises(REFUSED):
            facts(bad)


def test_a_disagreement_holds_two_different_answers_with_one_citation_each() -> None:
    VieDisagreement(cover=_yes("uses_one"), structure=_no("ended"))
    two = _yes("ended", COVER, STRUCTURE)
    for cover, structure in (
        (_yes("ended"), _yes("ended")),
        (_yes("ended"), _no("ended")),
        (two, _yes("uses_one")),
        (_yes("uses_one"), two),
    ):
        with pytest.raises(REFUSED):
            VieDisagreement(cover=cover, structure=structure)


@pytest.mark.parametrize("answer", ANSWERS)
def test_two_sections_that_agree_are_one_answer(answer: VieAnswer) -> None:
    cover, structure = _yes(answer, COVER), _yes(answer, STRUCTURE)
    assert company_vie(cover, structure) == _yes(answer, COVER, STRUCTURE)
    assert company_vie(cover, _no(answer)) == cover
    assert company_vie(_no(answer), structure) == structure
    both = company_vie(_no(answer, "words_missing"), _no(answer, "parts_disagree"))
    assert both == _no(answer, "words_missing")  # two claims never make a fact


@pytest.mark.parametrize("answer", ANSWERS)
def test_two_sections_that_differ_are_a_disagreement(answer: VieAnswer) -> None:
    for other in (each for each in ANSWERS if each != answer):
        for cover in (_yes(answer), _no(answer)):
            for structure in (_yes(other, STRUCTURE), _no(other)):
                held = company_vie(cover, structure)
                assert held == VieDisagreement(cover=cover, structure=structure)


@pytest.mark.parametrize("answer", ANSWERS)
def test_one_section_that_speaks_is_the_answer(answer: VieAnswer) -> None:
    for fact in (_yes(answer), _no(answer)):
        for other in (SILENT, MISSING):
            assert company_vie(fact, other) == company_vie(other, fact) == fact


@pytest.mark.parametrize("reason", FAILURES)
def test_a_section_that_was_not_read_never_leaves_a_clean_answer(reason: Unread) -> None:
    failed = FactNotRead(reason=reason)
    said: tuple[VieFact, ...] = (_yes("has_none"), _yes("ended"), _no("has_none"), _no("ended"))
    for fact in (SILENT, MISSING, *said):
        assert company_vie(fact, failed) == company_vie(failed, fact) == failed
    for fact in (_yes("uses_one"), _no("uses_one")):
        assert company_vie(fact, failed) == company_vie(failed, fact) == fact


def test_the_first_failure_is_the_reason_and_a_missing_section_is_none() -> None:
    first, second = FactNotRead(reason="cut_off"), FactNotRead(reason="refused")
    assert company_vie(first, second) == first and company_vie(second, first) == second
    assert company_vie(SILENT, SILENT) == SILENT
    assert company_vie(SILENT, MISSING) == company_vie(MISSING, SILENT) == SILENT
    assert company_vie(MISSING, MISSING) == MISSING
    twice = FactNotRead(reason="section_repeated")  # listed twice is a failure, and not listed none
    assert company_vie(SILENT, twice) == company_vie(MISSING, twice) == twice


def test_the_company_s_answer_is_what_its_sections_give() -> None:
    _facts()
    two = {"cover_vie": _yes("ended", COVER), "structure_vie": _yes("ended", STRUCTURE)}
    _facts(**two, vie=_yes("ended", COVER, STRUCTURE))
    failed = FactNotRead(reason="cut_off")
    for changed in (
        {"vie": SILENT},
        {"vie": _no("uses_one")},
        {"structure_vie": _no("ended")},
        {**two, "vie": _yes("ended", COVER)},
        {"cover_vie": _yes("has_none"), "structure_vie": failed, "vie": _yes("has_none")},
    ):
        with pytest.raises(REFUSED):
            _facts(**changed)


@pytest.mark.parametrize("field", ["cover_vie", "structure_vie"])
def test_a_section_s_own_answer_has_one_citation(field: str) -> None:
    held = _yes("uses_one", COVER, STRUCTURE)
    with pytest.raises(REFUSED):
        _facts(**{"cover_vie": SILENT, "structure_vie": SILENT, field: held, "vie": held})


OTHERS = (_place(cik=2), _place(document="f2.htm"),
          _place(accession=AccessionNumber.parse("0001234567-26-000003")))  # fmt: skip


@pytest.mark.parametrize("place", OTHERS)
def test_every_citation_is_of_this_document(place: PassageLocator) -> None:
    here, away = _name("Alder LLP"), _name("Alder LLP", place)
    vie = _yes("uses_one", place)
    commitment = Confirmed[Commitment](answer="best_efforts", citations=(place,))
    for changed in (
        {"underwriting": UnderwritingFacts(underwriters=(away,), commitment=SILENT)},
        {"underwriting": UnderwritingFacts(underwriters=(here, away), commitment=SILENT)},
        {"underwriting": UnderwritingFacts(underwriters=(here,), commitment=commitment)},
        {"auditor": AuditorFacts(auditor=away, location=SILENT)},
        {"auditor": AuditorFacts(auditor=SILENT, location=away)},
        {"cover_vie": vie, "vie": vie},
        {"cover_vie": SILENT, "structure_vie": vie, "vie": vie},
    ):
        with pytest.raises(REFUSED):
            _facts(**changed)


def test_the_facts_can_all_be_missing() -> None:
    failed = FactNotRead(reason="provider_failed")
    held = _facts(
        underwriting=UnderwritingFacts(underwriters=failed, commitment=failed),
        auditor=AuditorFacts(auditor=failed, location=failed),
        cover_vie=failed,
        structure_vie=MISSING,
        vie=failed,
    )
    assert StatementFacts.model_validate_json(held.model_dump_json()) == held
    assert StatementFacts.model_validate_json(_facts().model_dump_json()) == _facts()
