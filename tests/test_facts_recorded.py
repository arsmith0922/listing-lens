"""The checks on the 50 sections of the 13 whole prospectuses (D98): the right answer for each is
confirmed and cites the document's own characters, "not stated" is refused wherever the section
speaks, and the wrong answers that a small model is likely to give are refused. The answers are the
hand-written oracles in reading_oracles and reading_oracles_vie. No model is called."""

from __future__ import annotations

import lzma
from collections import Counter
from functools import cache
from typing import NamedTuple

import pytest

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.reading import (
    Confirmed,
    FactNotRead,
    NotStated,
    Unconfirmed,
    VieFact,
    company_vie,
)
from listinglens.reader.fact_checks import check_auditor, check_underwriting
from listinglens.reader.fact_forms import AuditorForm, NamedUnderwriter, UnderwritingForm, VieForm
from listinglens.reader.fact_words import sentences_of
from listinglens.reader.quote_search import Searchable, Source, searchable
from listinglens.reader.quotes import Where, verify_passage
from listinglens.reader.sections import read_sections, section_text
from listinglens.reader.vie_checks import check_vie
from tests import reading_oracles as o
from tests import reading_oracles_vie as v
from tests.conftest import EDGAR_FIXTURES_DIR
from tests.statement_oracles import STATEMENTS

CIK, ACC = Cik.parse(1), AccessionNumber.parse("0001234567-26-000002")
NAMES = tuple(STATEMENTS)
PARTS = {"uses_one": "control_quote", "ended": "ended_quote", "has_none": "none_quote"}
VIE_SECTIONS = [
    (name, kind)
    for name, held in v.STRUCTURES.items()
    for kind in ("cover", "corporate_structure")
    if kind == "cover" or held.listed
]
DDCS = (o.DDC_F1, o.DDC)


class Held(NamedTuple):
    body: bytes
    sections: dict[str, tuple[Searchable, Source]]


@cache
def _held(name: str) -> Held:
    body = lzma.decompress((EDGAR_FIXTURES_DIR / f"whole_{name}.xz").read_bytes())
    where = Where(CIK, ACC, name)
    read = read_sections(body, name, cik=CIK, accession=ACC)
    sections: dict[str, tuple[Searchable, Source]] = {}
    for each in read.sections:
        text = section_text(body, each)
        assert text is not None
        source = Source(where, each.label, (each.byte_start, each.byte_end))
        sections[each.kind or each.label] = (searchable(text), source)
    return Held(body, sections)


def _oracle(name: str, kind: str) -> v.Vie | None:
    held = v.STRUCTURES[name]
    return held.cover if kind == "cover" else held.structure


def _vie(name: str, kind: str, answer: str, **quotes: str) -> VieFact:
    blank = dict.fromkeys(PARTS.values())
    form = VieForm.model_validate({**blank, **quotes, "answer": answer})
    return check_vie(form, *_held(name).sections[kind])


def _right_vie(name: str, kind: str) -> VieFact:
    if kind not in _held(name).sections:
        return FactNotRead(reason="section_missing")
    held = _oracle(name, kind)
    if held is None:
        return _vie(name, kind, "not_stated")
    return _vie(name, kind, held.answer, **{PARTS[held.answer]: held.quote})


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


def _refused(fact: object) -> str:
    assert isinstance(fact, Unconfirmed), fact
    return fact.reason


@pytest.mark.parametrize("name", NAMES)
def test_every_underwriter_and_the_commitment_are_confirmed(name: str) -> None:
    oracle = o.UNDERWRITING[name]
    form = UnderwritingForm(
        underwriters=tuple(NamedUnderwriter(quote=q, name=n) for q, n in oracle.underwriters),
        commitment_quote=oracle.commitment_quote,
        commitment=oracle.commitment,
    )
    facts = check_underwriting(form, *_held(name).sections["underwriting"])
    assert isinstance(facts.underwriters, tuple)
    for fact, (quote, firm) in zip(facts.underwriters, oracle.underwriters, strict=True):
        assert _confirmed(name, fact, firm, quote), firm
    assert _confirmed(name, facts.commitment, oracle.commitment, oracle.commitment_quote)


@pytest.mark.parametrize("name", NAMES)
def test_the_auditor_and_its_location_are_confirmed(name: str) -> None:
    oracle = o.AUDITORS[name]
    form = AuditorForm(
        auditor_quote=oracle.quote,
        auditor=oracle.name,
        location_quote=oracle.location_quote,
        location=oracle.location,
    )
    facts = check_auditor(form, *_held(name).sections["experts"])
    assert _confirmed(name, facts.auditor, oracle.name, oracle.quote)
    if oracle.location is None or oracle.location_quote is None or oracle.city is None:
        assert facts.location == NotStated()
    else:
        assert _confirmed(name, facts.location, oracle.location, oracle.location_quote)
        assert oracle.city in oracle.location


@pytest.mark.parametrize(("name", "kind"), VIE_SECTIONS)
def test_the_vie_answer_of_each_section_is_confirmed(name: str, kind: str) -> None:
    oracle, fact = _oracle(name, kind), _right_vie(name, kind)
    if oracle is None:
        assert fact == NotStated()
    else:
        assert _confirmed(name, fact, oracle.answer, oracle.quote)


@pytest.mark.parametrize("name", NAMES)
def test_the_company_s_vie_answer_is_its_oracle(name: str) -> None:
    oracle = v.STRUCTURES[name]
    assert oracle.listed == ("corporate_structure" in _held(name).sections)
    fact = company_vie(_right_vie(name, "cover"), _right_vie(name, "corporate_structure"))
    if oracle.company is None:
        assert fact == NotStated()
        return
    assert isinstance(fact, Confirmed) and fact.answer == oracle.company
    spoken = [each.quote for each in (oracle.cover, oracle.structure) if each is not None]
    assert [" ".join(each.anchor_text.split()) for each in fact.citations] == spoken


def test_the_oracles_cover_every_section() -> None:
    assert set(o.UNDERWRITING) == set(o.AUDITORS) == set(v.STRUCTURES) == set(NAMES)
    assert len(NAMES) == 13 and len(VIE_SECTIONS) == 24
    assert sum(len(each.underwriters) for each in o.UNDERWRITING.values()) == 39
    answers = [_oracle(*each) for each in VIE_SECTIONS]
    given = Counter(each.answer for each in answers if each is not None)
    assert given == {"uses_one": 6, "ended": 4, "has_none": 3}
    texts = [_held(name).sections[kind][0].text for name in NAMES
             for kind in ("cover", "corporate_structure", "underwriting", "experts")
             if kind in _held(name).sections]  # fmt: skip
    assert (len(texts), len(set(texts))) == (50, 46)


@pytest.mark.parametrize("name", NAMES)
def test_an_underwriting_or_experts_section_is_never_silent(name: str) -> None:
    sections, silent = _held(name).sections, FactNotRead(reason="not_silent")
    empty = UnderwritingForm(underwriters=(), commitment_quote=None, commitment="not_stated")
    facts = check_underwriting(empty, *sections["underwriting"])
    assert (facts.underwriters, facts.commitment) == (silent, silent)
    null = AuditorForm(auditor_quote=None, auditor=None, location_quote=None, location=None)
    experts = check_auditor(null, *sections["experts"])
    assert experts.auditor == silent
    # Xiao-I names no place. Lafayette names Henderson with no address word: a known miss
    missed = name in (o.AIXI, o.LAFAYETTE)
    assert experts.location == (NotStated() if missed else silent)


@pytest.mark.parametrize(("name", "kind"), VIE_SECTIONS)
def test_a_vie_section_is_silent_only_when_it_uses_and_ended_none(name: str, kind: str) -> None:
    oracle = _oracle(name, kind)
    speaks = oracle is not None and oracle.answer in ("uses_one", "ended")
    expected = FactNotRead(reason="not_silent") if speaks else NotStated()
    assert _vie(name, kind, "not_stated") == expected


@pytest.mark.parametrize(
    ("name", "firm"), [(o.AGMH, "Signature Bank"), (o.LUCKIN, "Louis Dreyfus Company B.V.")]
)
def test_a_firm_that_does_not_underwrite_is_refused(name: str, firm: str) -> None:
    form = UnderwritingForm(
        underwriters=(NamedUnderwriter(quote=firm, name=firm),),
        commitment_quote="The Underwriter must sell the minimum number of securities offered "
        "(1,000,000 Class A Ordinary Shares) if any shares are sold.",
        commitment="firm_commitment",
    )
    facts = check_underwriting(form, *_held(name).sections["underwriting"])
    assert isinstance(facts.underwriters, tuple)
    assert _refused(facts.underwriters[0]) == "not_shown_as_underwriter"
    expected = "words_missing" if name == o.AGMH else "quote_not_found"  # its minimum number
    assert _refused(facts.commitment) == expected


def test_half_of_a_firm_s_two_names_is_unconfirmed() -> None:
    for half in ("Prime Executions, Inc.", o.FREEDOM):
        form = UnderwritingForm(
            underwriters=(NamedUnderwriter(quote=o.DBA, name=half),),
            commitment_quote=None,
            commitment="not_stated",
        )
        facts = check_underwriting(form, *_held(o.DDC_F1).sections["underwriting"])
        assert isinstance(facts.underwriters, tuple)
        assert _refused(facts.underwriters[0]) == "not_shown_as_underwriter", half


def _sentence(name: str, kind: str, start: str) -> str:
    """The one sentence of a section that starts so, from the document's own bytes."""
    found = {s for s in sentences_of(_held(name).sections[kind][0].text) if s.startswith(start)}
    assert len(found) == 1
    return found.pop()


def test_a_negator_in_a_real_sentence_denies_only_its_own_clause() -> None:
    start = "As a holding company with no material operation"
    words = _sentence(o.AIXI, "cover", start)
    assert _confirmed(
        o.AIXI, _vie(o.AIXI, "cover", "uses_one", control_quote=words), "uses_one", words
    )
    words = _sentence(o.AIXI, "BUSINESS", start)
    fact = _vie(o.AIXI, "BUSINESS", "uses_one", control_quote=words)
    assert _confirmed(o.AIXI, fact, "uses_one", words)
    assert _refused(_vie(o.AIXI, "BUSINESS", "has_none", none_quote=words)) == "words_missing"
    assert _vie(o.AIXI, "BUSINESS", "not_stated") == FactNotRead(reason="not_silent")
    kind, start = "management_discussion", "Appropriation is not required if the statutory"
    words = _sentence(o.LUCKIN, kind, start)
    assert _refused(_vie(o.LUCKIN, kind, "has_none", none_quote=words)) == "words_missing"


def test_the_engineers_of_a_reserve_report_do_not_place_the_auditor() -> None:
    held, source = _held(o.LAFAYETTE).sections["experts"]
    at = held.flat.index("Chapman Hydrogen")
    quote = held.flat[at : held.flat.index("Houston, Texas", at) + len("Houston, Texas")]
    form = AuditorForm(
        auditor_quote=o.AUDITORS[o.LAFAYETTE].quote,
        auditor=o.AUDITORS[o.LAFAYETTE].name,
        location_quote=quote,
        location="Houston, Texas",
    )
    assert _refused(check_auditor(form, held, source).location) == "words_missing"


@pytest.mark.parametrize("name", DDCS)
def test_contracts_that_a_later_sentence_ends_are_not_in_force(name: str) -> None:
    for kind, control in (
        ("cover", v.DDC_COVER_CONTROL),
        ("corporate_structure", v.DDC_STRUCTURE_CONTROL),
    ):
        assert _refused(_vie(name, kind, "uses_one", control_quote=control)) == "section_disagrees"
        ended = _oracle(name, kind)
        assert ended is not None
        both = {"control_quote": control, "ended_quote": ended.quote}
        for answer in ("uses_one", "ended"):
            assert _refused(_vie(name, kind, answer, **both)) == "parts_disagree"


@pytest.mark.parametrize(
    ("name", "kind", "answer", "quote", "reason"),
    [
        (o.HACKER, "cover", "uses_one", "enhancing supervision over China-based companies listed "
         "overseas using variable interest entity structure", "words_missing"),
        (o.HACKER, "cover", "has_none", "we have a direct equity ownership structure",
         "words_missing"),
        (o.GUITAR, "cover", "uses_one", "contractual arrangements with a variable interest entity "
         "to establish a VIE structure", "section_disagrees"),
        (o.JINGRUI, "corporate_structure", "has_none", "Neither we nor our subsidiaries own any "
         "shares in the VIEs", "words_missing"),
        (o.FITNESS, "summary", "uses_one", "enhancing supervision over Chinese-based companies "
         "listed overseas using a variable interest entity (\u201cVIE\u201d) structure",
         "words_missing"),
        (o.FITNESS, "summary", "uses_one", "using a variable interest entity (\u201cVIE\u201d) "
         "structure", "words_missing"),
        (o.AIXI, "cover", "uses_one", "the filing of the overseas listing of companies with "
         "contractual arrangements", "words_missing"),
    ],
)  # fmt: skip
def test_words_that_only_look_like_an_answer_are_refused(
    name: str, kind: str, answer: str, quote: str, reason: str
) -> None:
    assert _refused(_vie(name, kind, answer, **{PARTS[answer]: quote})) == reason
