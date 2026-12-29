"""What the checks make of the right answers on the five prospectuses that were recorded after the
rules of version 1 were frozen (D98). The answers are the hand-written oracles in
fresh_facts_oracles. Version 1 left four of them unconfirmed, and the live run showed the same.
Version 2 was mended on them, and these pins show what it gives: every answer is confirmed by its
quote in the document's own bytes, or is not stated. So they are no measure of new documents. No
model is called."""

from __future__ import annotations

import lzma
from functools import cache
from typing import NamedTuple

import pytest

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.reading import (
    AuditorFacts,
    Confirmed,
    FactNotRead,
    NotStated,
    Unconfirmed,
    UnderwritingFacts,
    VieFact,
    company_vie,
)
from listinglens.reader.fact_checks import check_auditor, check_underwriting
from listinglens.reader.fact_forms import AuditorForm, NamedUnderwriter, UnderwritingForm, VieForm
from listinglens.reader.quote_search import Searchable, Source, searchable
from listinglens.reader.quotes import Where, verify_passage
from listinglens.reader.sections import read_sections, section_text
from listinglens.reader.vie_checks import check_vie
from tests import fresh_facts_oracles as o
from tests.conftest import EDGAR_FIXTURES_DIR
from tests.fresh_oracles import DARKIRIS, FRESH, NIP_GROUP, PONY_AI, SPACEX, XIANGTAI
from tests.reading_oracles_vie import Vie

CIK, ACC = Cik.parse(1), AccessionNumber.parse("0001234567-26-000002")
NAMES = tuple(FRESH)
PARTS = {"uses_one": "control_quote", "ended": "ended_quote", "has_none": "none_quote"}
STRUCTURE = "corporate_structure"
VIE_SECTIONS = [
    (name, kind)
    for name, held in o.STRUCTURES.items()
    for kind in ("cover", STRUCTURE)
    if kind == "cover" or held.listed
]


class Held(NamedTuple):
    body: bytes
    sections: dict[str, tuple[Searchable, Source]]


@cache
def _held(name: str) -> Held:
    body = lzma.decompress((EDGAR_FIXTURES_DIR / f"fresh_{name}.xz").read_bytes())
    where = Where(CIK, ACC, name)
    sections: dict[str, tuple[Searchable, Source]] = {}
    for each in read_sections(body, name, cik=CIK, accession=ACC).sections:
        text = section_text(body, each)
        assert text is not None
        source = Source(where, each.label, (each.byte_start, each.byte_end))
        sections[each.kind or each.label] = (searchable(text), source)
    return Held(body, sections)


def _changed(name: str, kind: str, old: str, new: str) -> tuple[Searchable, Source]:
    """A section with one wording changed, once at least."""
    held, source = _held(name).sections[kind]
    assert old in held.text
    return searchable(held.text.replace(old, new)), source


def _oracle(name: str, kind: str) -> Vie | None:
    held = o.STRUCTURES[name]
    return held.cover if kind == "cover" else held.structure


def _underwriting(name: str, section: tuple[Searchable, Source] | None = None) -> UnderwritingFacts:
    oracle = o.UNDERWRITING[name]
    form = UnderwritingForm(
        underwriters=tuple(NamedUnderwriter(quote=q, name=n) for q, n in oracle.underwriters),
        commitment_quote=oracle.commitment_quote,
        commitment=oracle.commitment,
    )
    return check_underwriting(form, *(section or _held(name).sections["underwriting"]))


def _auditor(name: str, section: tuple[Searchable, Source] | None = None) -> AuditorFacts:
    oracle = o.AUDITORS[name]
    form = AuditorForm(
        auditor_quote=oracle.quote,
        auditor=oracle.name,
        location_quote=oracle.location_quote,
        location=oracle.location,
    )
    return check_auditor(form, *(section or _held(name).sections["experts"]))


def _vie(name: str, kind: str, held: Vie | None) -> VieFact:
    if kind not in _held(name).sections:
        return FactNotRead(reason="section_missing")
    given = {"answer": "not_stated"} if held is None else {
        "answer": held.answer, PARTS[held.answer]: held.quote,
    }  # fmt: skip
    form = VieForm.model_validate({**dict.fromkeys(PARTS.values()), **given})
    return check_vie(form, *_held(name).sections[kind])


def _confirmed(name: str, fact: object, answer: str, quote: str) -> bool:
    """Whether the fact is confirmed as the answer, by the quote, in the document's own bytes."""
    if not isinstance(fact, Confirmed) or len(fact.citations) != 1:
        return False
    place = fact.citations[0]
    return (
        fact.answer == answer
        and " ".join(place.anchor_text.split()) == quote
        and verify_passage(_held(name).body, place)
    )


@pytest.mark.parametrize("name", NAMES)
def test_every_underwriter_and_the_commitment(name: str) -> None:
    oracle, facts = o.UNDERWRITING[name], _underwriting(name)
    assert isinstance(facts.underwriters, tuple)
    for fact, (quote, firm) in zip(facts.underwriters, oracle.underwriters, strict=True):
        assert _confirmed(name, fact, firm, quote), firm
    assert _confirmed(name, facts.commitment, oracle.commitment, oracle.commitment_quote)


@pytest.mark.parametrize("name", NAMES)
def test_the_auditor_and_its_location(name: str) -> None:
    oracle, facts = o.AUDITORS[name], _auditor(name)
    assert _confirmed(name, facts.auditor, oracle.name, oracle.quote)
    if oracle.location is None or oracle.location_quote is None or oracle.city is None:
        assert facts.location == NotStated() and name == SPACEX
    else:
        assert _confirmed(name, facts.location, oracle.location, oracle.location_quote)
        assert oracle.city in oracle.location


@pytest.mark.parametrize(("name", "kind"), VIE_SECTIONS)
def test_the_vie_answer_of_each_section(name: str, kind: str) -> None:
    oracle = _oracle(name, kind)
    fact = _vie(name, kind, oracle)
    if oracle is None:
        assert fact == NotStated()
    else:
        assert _confirmed(name, fact, oracle.answer, oracle.quote)


@pytest.mark.parametrize("name", NAMES)
def test_the_company_s_vie_answer(name: str) -> None:
    oracle = o.STRUCTURES[name]
    assert oracle.listed == (STRUCTURE in _held(name).sections)
    fact = company_vie(*(_vie(name, kind, _oracle(name, kind)) for kind in ("cover", STRUCTURE)))
    if oracle.company is None:
        assert fact == NotStated() and name in (XIANGTAI, SPACEX)
    else:
        assert isinstance(fact, Confirmed) and fact.answer == oracle.company
        spoken = [each.quote for each in (oracle.cover, oracle.structure) if each is not None]
        assert [" ".join(each.anchor_text.split()) for each in fact.citations] == spoken


def test_the_words_that_version_2_reads_are_what_confirms_each_of_the_four() -> None:
    """With one other wording in the document and in the quote, each is unconfirmed again."""

    def unproven(fact: object) -> bool:
        return isinstance(fact, Unconfirmed) and fact.reason == "words_missing"

    commitment = o.UNDERWRITING[NIP_GROUP]
    jointly, alone = "severally and not jointly", "not jointly"
    several = _changed(NIP_GROUP, "underwriting", jointly, alone)
    form = UnderwritingForm(
        underwriters=(),
        commitment_quote=commitment.commitment_quote.replace(jointly, alone),
        commitment=commitment.commitment,
    )
    assert unproven(check_underwriting(form, *several).commitment)
    ends, stops = "e terminated the contractual", "e stopped the contractual"
    for kind in ("cover", STRUCTURE):
        oracle = _oracle(PONY_AI, kind)
        assert oracle is not None
        ended = VieForm(
            control_quote=None,
            ended_quote=oracle.quote.replace(ends, stops),
            none_quote=None,
            answer="ended",
        )
        assert unproven(check_vie(ended, *_changed(PONY_AI, kind, ends, stops)))
    held = _held(SPACEX).sections["experts"]
    assert "an independent\nregistered" in held[0].text  # a line ends at each printed line
    auditor = o.AUDITORS[SPACEX]
    experts = AuditorForm(
        auditor_quote=auditor.quote.replace("an independent", "a"),
        auditor=auditor.name,
        location_quote=None,
        location=None,
    )
    assert unproven(
        check_auditor(experts, *_changed(SPACEX, "experts", "an independent", "a")).auditor
    )


@pytest.mark.parametrize("name", NAMES)
def test_a_silence_is_refused_wherever_the_section_states_the_fact(name: str) -> None:
    sections, silent = _held(name).sections, FactNotRead(reason="not_silent")
    empty = UnderwritingForm(underwriters=(), commitment_quote=None, commitment="not_stated")
    firms = check_underwriting(empty, *sections["underwriting"])
    null = AuditorForm(auditor_quote=None, auditor=None, location_quote=None, location=None)
    experts = check_auditor(null, *sections["experts"])
    assert (firms.underwriters, firms.commitment, experts.auditor) == (silent,) * 3
    assert experts.location == (NotStated() if name == SPACEX else silent)  # which states none


def test_a_vie_section_is_silent_only_when_it_uses_and_ended_none() -> None:
    silences = {each: _vie(*each, None) for each in VIE_SECTIONS}
    spoken = {(name, kind) for name in (NIP_GROUP, PONY_AI) for kind in ("cover", STRUCTURE)}
    assert {each for each, fact in silences.items() if fact != NotStated()} == spoken
    assert all(silences[each] == FactNotRead(reason="not_silent") for each in spoken)


def test_the_oracles_cover_every_section() -> None:
    assert set(o.UNDERWRITING) == set(o.AUDITORS) == set(o.STRUCTURES) == set(NAMES)
    assert [len(o.UNDERWRITING[name].underwriters) for name in NAMES] == [1, 4, 5, 1, 22]
    answers = {each: held.answer for each in VIE_SECTIONS if (held := _oracle(*each)) is not None}
    assert len(VIE_SECTIONS) == 8 and answers == {
        (NIP_GROUP, "cover"): "ended",
        (NIP_GROUP, STRUCTURE): "ended",
        (PONY_AI, "cover"): "ended",
        (PONY_AI, STRUCTURE): "ended",
        (DARKIRIS, "cover"): "has_none",
    }
