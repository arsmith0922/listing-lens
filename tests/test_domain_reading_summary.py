"""The summary in a document's VIE answer (D99): when it is needed, that what it gives is then the
company's answer, and that a document whose summary was asked without need, or was not asked for a
reason that is not the right one, cannot be built. What the cover and the structure section give
between them is in test_domain_reading."""

from __future__ import annotations

from typing import get_args

import pytest

from listinglens.domain.identifiers import AccessionNumber
from listinglens.domain.reading import (
    Confirmed,
    FactNotRead,
    NotStated,
    StatementFacts,
    SummaryNotAsked,
    SummaryVie,
    Unconfirmed,
    Unproven,
    VieFact,
    company_vie,
    document_vie,
    summary_needed,
)
from tests.test_domain_reading import (
    ANSWERS,
    FAILURES,
    MISSING,
    REFUSED,
    SILENT,
    _facts,
    _no,
    _place,
    _yes,
)

SUMMARY = _place("the words of the summary")
NOTHING: tuple[VieFact, ...] = (SILENT, MISSING)  # what says nothing of a VIE
QUIET = [(cover, structure) for cover in NOTHING for structure in NOTHING]
FAILED = tuple(FactNotRead(reason=reason) for reason in FAILURES)
SOMETHING: tuple[VieFact, ...] = (*map(_yes, ANSWERS), *map(_no, ANSWERS), *FAILED)
LOUD = [
    *((one, other) for one in SOMETHING for other in (*NOTHING, _yes("uses_one"))),
    *((other, one) for one in SOMETHING for other in NOTHING),
]
UNPROVEN: tuple[Unproven, ...] = get_args(Unproven)
GIVEN: tuple[SummaryVie, ...] = (  # every way a summary that was asked about can end
    *(_yes(answer, SUMMARY) for answer in ANSWERS),
    *(_no(answer, reason) for answer in ANSWERS for reason in UNPROVEN),
    SILENT,
    *FAILED,
)
NEEDLESS = SummaryNotAsked(reason="not_needed")
NO_SUMMARY, NO_WORDS = SummaryNotAsked(reason="no_summary"), SummaryNotAsked(reason="no_words")


def _document(
    cover: VieFact, structure: VieFact, summary: SummaryVie, vie: object
) -> StatementFacts:
    return _facts(cover_vie=cover, structure_vie=structure, summary_vie=summary, vie=vie)


def test_the_summary_is_needed_only_when_both_sections_say_nothing() -> None:
    assert all(summary_needed(cover, structure) for cover, structure in QUIET)
    assert not any(summary_needed(cover, structure) for cover, structure in LOUD)
    assert len(LOUD) == 80  # 16 facts that are something, each on both sides


@pytest.mark.parametrize(("cover", "structure"), QUIET)
def test_what_a_needed_summary_gives_is_the_company_s_answer(
    cover: VieFact, structure: VieFact
) -> None:
    for summary in GIVEN:
        assert document_vie(cover, structure, summary) == summary
        _document(cover, structure, summary, summary)
        for other in (SILENT, MISSING, _yes("uses_one"), _yes("has_none", SUMMARY)):
            if other != summary:
                with pytest.raises(REFUSED):
                    _document(cover, structure, summary, other)


@pytest.mark.parametrize("why", [NO_SUMMARY, NO_WORDS], ids=["no summary", "no words"])
def test_a_summary_that_was_not_asked_leaves_the_silence_of_the_two(why: SummaryNotAsked) -> None:
    for cover, structure in QUIET:
        held = document_vie(cover, structure, why)
        assert held == company_vie(cover, structure)
        assert held == (MISSING if cover == structure == MISSING else SILENT)
        _document(cover, structure, why, held)


def test_a_summary_that_was_not_needed_changes_nothing() -> None:
    for cover, structure in LOUD:
        held = document_vie(cover, structure, NEEDLESS)
        assert held == company_vie(cover, structure) and not isinstance(held, NotStated)
        _document(cover, structure, NEEDLESS, held)


def test_a_summary_asked_without_need_is_refused() -> None:
    for cover, structure in LOUD:
        held = company_vie(cover, structure)
        for summary in GIVEN:
            with pytest.raises(REFUSED):
                document_vie(cover, structure, summary)
            with pytest.raises(REFUSED):
                _document(cover, structure, summary, held)


def test_a_reason_for_not_asking_that_is_not_the_right_one_is_refused() -> None:
    wrong = [
        *((*pair, NEEDLESS) for pair in QUIET),
        *((*pair, why) for pair in LOUD for why in (NO_SUMMARY, NO_WORDS)),
    ]
    for cover, structure, why in wrong:
        with pytest.raises(REFUSED):
            document_vie(cover, structure, why)
        with pytest.raises(REFUSED):
            _document(cover, structure, why, company_vie(cover, structure))


def test_a_summary_s_answer_has_one_citation_and_it_is_of_this_document() -> None:
    twice = _yes("uses_one", SUMMARY, SUMMARY)
    away = (
        _place(cik=2),
        _place(document="f2.htm"),
        _place(accession=AccessionNumber.parse("0001234567-26-000003")),
    )
    for held in (twice, *(_yes("uses_one", place) for place in away)):
        with pytest.raises(REFUSED):
            _document(SILENT, SILENT, held, held)
    one = _yes("uses_one", SUMMARY)
    assert _document(SILENT, SILENT, one, one).vie == one


def test_not_asked_is_an_outcome_of_its_own_and_the_facts_survive_as_json() -> None:
    kinds = (Confirmed, Unconfirmed, NotStated, FactNotRead, SummaryNotAsked)
    assert len({kind.model_fields["status"].default for kind in kinds}) == 5
    assert set(SummaryNotAsked.model_fields) == {"status", "reason"}
    for reason in ("refused", "section_missing", None):
        with pytest.raises(REFUSED):
            SummaryNotAsked.model_validate({"reason": reason})
    for held in (*GIVEN, NO_SUMMARY, NO_WORDS):
        vie = document_vie(SILENT, MISSING, held)
        facts = _document(SILENT, MISSING, held, vie)
        again = StatementFacts.model_validate_json(facts.model_dump_json())
        assert again == facts and type(again.summary_vie) is type(held)
