"""What the frozen checks make of the right answers on the five prospectuses recorded after the
rules were frozen (D98). The answers are the hand-written oracles in fresh_facts_oracles, and each
outcome is pinned as it is: confirmed by its quote in the document's own bytes, not stated, or
unconfirmed with its reason. Nothing is mended because of them. No model is called."""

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
# The right answers that the checks do not confirm, each for the want of the deciding words.
UNCONFIRMED = {
    (NIP_GROUP, "commitment"),  # "obligated, severally and not jointly, to take": a not before take
    (PONY_AI, "cover"),  # "we terminated", and the rule knows only "were" and "been terminated"
    (PONY_AI, STRUCTURE),  # the same
    # A line ends at each printed line of this document, and a sentence never runs over one, so the
    # firm's name stands in one sentence and the words that make it the auditor in two others.
    (SPACEX, "auditor"),
}
# The facts whose silence the checks take although the section states them, for the same reasons.
MISSED = {(NIP_GROUP, "commitment"), (SPACEX, "auditor")}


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


def _as_pinned(name: str, part: str, fact: object, answer: str, quote: str) -> bool:
    """Whether the fact is confirmed as the answer, by the quote, in the document's own bytes, or is
    one of the four that are not confirmed, with its reason."""
    if (name, part) in UNCONFIRMED:
        return isinstance(fact, Unconfirmed) and (fact.claimed, fact.reason) == (
            answer,
            "words_missing",
        )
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
        assert _as_pinned(name, "underwriter", fact, firm, quote), firm
    quote = oracle.commitment_quote
    assert _as_pinned(name, "commitment", facts.commitment, oracle.commitment, quote)


@pytest.mark.parametrize("name", NAMES)
def test_the_auditor_and_its_location(name: str) -> None:
    oracle, facts = o.AUDITORS[name], _auditor(name)
    assert _as_pinned(name, "auditor", facts.auditor, oracle.name, oracle.quote)
    if oracle.location is None or oracle.location_quote is None or oracle.city is None:
        assert facts.location == NotStated() and name == SPACEX
    else:
        assert _as_pinned(name, "location", facts.location, oracle.location, oracle.location_quote)
        assert oracle.city in oracle.location


@pytest.mark.parametrize(("name", "kind"), VIE_SECTIONS)
def test_the_vie_answer_of_each_section(name: str, kind: str) -> None:
    oracle = _oracle(name, kind)
    fact = _vie(name, kind, oracle)
    if oracle is None:
        assert fact == NotStated()
    else:
        assert _as_pinned(name, kind, fact, oracle.answer, oracle.quote)


@pytest.mark.parametrize("name", NAMES)
def test_the_company_s_vie_answer(name: str) -> None:
    oracle = o.STRUCTURES[name]
    assert oracle.listed == (STRUCTURE in _held(name).sections)
    fact = company_vie(*(_vie(name, kind, _oracle(name, kind)) for kind in ("cover", STRUCTURE)))
    if oracle.company is None:
        assert fact == NotStated() and name in (XIANGTAI, SPACEX)
    elif name == PONY_AI:
        assert isinstance(fact, Unconfirmed)
        assert (fact.claimed, fact.reason) == (oracle.company, "words_missing")
    else:
        assert isinstance(fact, Confirmed) and fact.answer == oracle.company
        spoken = [each.quote for each in (oracle.cover, oracle.structure) if each is not None]
        assert [" ".join(each.anchor_text.split()) for each in fact.citations] == spoken


def test_one_other_wording_would_confirm_each_of_the_four() -> None:
    """So the reasons above are the only ones."""
    commitment = o.UNDERWRITING[NIP_GROUP]
    jointly = ", severally and not jointly,"
    several = _changed(NIP_GROUP, "underwriting", jointly, "")
    form = UnderwritingForm(
        underwriters=(),
        commitment_quote=commitment.commitment_quote.replace(jointly, ""),
        commitment=commitment.commitment,
    )
    assert isinstance(check_underwriting(form, *several).commitment, Confirmed)
    active, passive = "e terminated the contractual", "e say were terminated the contractual"
    for kind in ("cover", STRUCTURE):
        oracle = _oracle(PONY_AI, kind)
        assert oracle is not None
        ended = VieForm(
            control_quote=None,
            ended_quote=oracle.quote.replace(active, passive),
            none_quote=None,
            answer="ended",
        )
        assert isinstance(check_vie(ended, *_changed(PONY_AI, kind, active, passive)), Confirmed)
    assert isinstance(_auditor(SPACEX, _changed(SPACEX, "experts", "\n", " ")).auditor, Confirmed)


@pytest.mark.parametrize("name", NAMES)
def test_a_silence_is_refused_but_for_two_stated_facts(name: str) -> None:
    sections, silent = _held(name).sections, FactNotRead(reason="not_silent")
    empty = UnderwritingForm(underwriters=(), commitment_quote=None, commitment="not_stated")
    firms = check_underwriting(empty, *sections["underwriting"])
    null = AuditorForm(auditor_quote=None, auditor=None, location_quote=None, location=None)
    experts = check_auditor(null, *sections["experts"])
    assert firms.underwriters == silent
    assert experts.location == (NotStated() if name == SPACEX else silent)  # which states none
    for part, fact in (("commitment", firms.commitment), ("auditor", experts.auditor)):
        assert fact == (NotStated() if (name, part) in MISSED else silent), part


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
