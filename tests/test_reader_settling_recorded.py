"""The settling reader on the 18 recorded role documents (D86): each reads as its oracle wrote it
by hand from the bytes; each phrase's status, recomputed by R3's rule from the recordings, the
uses past the trim and Lafayette Energy's window (D97), is the table's; each company settles on its
ruled route or stays unsettled; and each recording is the start of its document, cut where the
reader's window cannot notice."""

from __future__ import annotations

import json
from collections import Counter as Tally
from functools import cache

import pytest

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.pathway import Pathway
from listinglens.domain.settling import SettlingReading
from listinglens.reader import settling_words
from listinglens.reader.normalize import normalize
from listinglens.reader.quotes import verify
from listinglens.reader.settling import read_settling
from listinglens.reader.settling_words import READ_BUDGET
from listinglens.reader.window import is_html, window
from listinglens.routes.phrases import ROUTES
from tests import settling_oracles as o
from tests.conftest import EDGAR_FIXTURES_DIR
from tests.settling_evidence import LAFAYETTE, LAFAYETTE_RULED, LAFAYETTE_WINDOW

PHRASES = tuple(dict.fromkeys(phrase.phrase for phrase in o.TABLE))
TRIM = READ_BUDGET + 65_536  # A1: each recording is the window at this budget
PRIOR = "settling_prior_lcaa_0001047469-21-000495_a2242955zs-1a.htm"  # kept apart (A4)
MANIFEST: dict[str, dict[str, str | int | bool]] = {
    entry["file"]: entry
    for entry in json.loads((EDGAR_FIXTURES_DIR / "manifest.json").read_bytes())
}


# What decides each status: the 18 documents and Lafayette's window, for every phrase of its reason.
EVIDENCE = (*o.DOCUMENTS, LAFAYETTE)
COMPANIES = {**o.COMPANIES, LAFAYETTE.stem: LAFAYETTE_RULED}
PRIOR_DOCUMENT = o.Document("lcaa", "0001047469-21-000495", PRIOR.split("_")[-1], ())


def prior_body() -> bytes:
    return (EDGAR_FIXTURES_DIR / PRIOR).read_bytes()


def fixture(document: o.Document) -> str:
    if document == LAFAYETTE:
        return LAFAYETTE_WINDOW
    return f"settling_{document.stem}_{document.filing}_{document.name}"


def body_of(document: o.Document) -> bytes:
    return (EDGAR_FIXTURES_DIR / fixture(document)).read_bytes()


def read(
    document: o.Document, phrases: tuple[str, ...], body: bytes | None = None
) -> SettlingReading:
    return read_settling(
        body_of(document) if body is None else body,
        document.name,
        cik=Cik.parse(COMPANIES[document.stem].cik),
        accession=AccessionNumber.parse(document.filing),
        phrases=phrases,
    )


def found(reading: SettlingReading) -> set[str]:
    return {match.phrase for match in reading.matches}


@cache
def held(document: o.Document) -> tuple[frozenset[str], frozenset[str]]:
    """The phrases that count in the document's window, and in everything recorded of it."""
    body = body_of(document)
    every = (*PHRASES, *(phrase.phrase for phrase in o.DROPPED))
    near = found(read(document, every, body))
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(settling_words, "READ_BUDGET", len(body))
        return frozenset(near), frozenset(found(read(document, every, body)))


def test_the_oracles_name_every_recorded_main_document_once() -> None:
    recorded = {p.name for p in EDGAR_FIXTURES_DIR.glob("settling_*.htm")}
    assert recorded == {fixture(document) for document in o.DOCUMENTS} | {PRIOR}
    assert len(o.DOCUMENTS) == 18 and {d.stem for d in o.DOCUMENTS} == set(o.COMPANIES)


@pytest.mark.parametrize("document", o.DOCUMENTS, ids=lambda d: f"{d.stem}-{d.filing}")
def test_each_recorded_document_reads_as_its_oracle(document: o.Document) -> None:
    reading = read(document, PHRASES)
    assert reading.not_read is None
    assert [
        (m.phrase, m.match.char_start, m.match.anchor_text, m.quote.char_start, m.quote.anchor_text)
        for m in reading.matches
    ] == [(m.written.casefold(), m.start, m.written, m.quoted, m.quote) for m in document.matches]
    text = normalize(body_of(document).decode("utf-8"), xml=False).text
    for match in reading.matches:
        assert verify(text, match.match) and verify(text, match.quote)
        assert match.match.section_label == match.quote.section_label == "Settling phrase"
    assert (reading.text_rules, reading.reading_rules) == ("1", "1")


def status_of(phrase: o.Phrase) -> o.Status:
    """R3's rule: dropped when anything recorded of a company it would settle wrongly counts it;
    calibrated when a window of a company of its own route does too, and its reason's companies
    include one of each of the reason's routes; provisional otherwise. A phrase for a route
    outside its set is blocking when nothing recorded of the set's companies counts it and the
    window of a company of that route does (ruling 1)."""
    companies = {stem: ruled for stem, ruled in COMPANIES.items() if ruled.why == phrase.why}
    documents = [document for document in EVIDENCE if document.stem in companies]
    if phrase.route not in ROUTES[phrase.why]:
        anywhere = any(phrase.phrase in held(document)[1] for document in documents)
        prior = found(read(PRIOR_DOCUMENT, (phrase.phrase,), prior_body()))
        return "blocking" if not anywhere and phrase.phrase in prior else "dropped"
    past = {(c.phrase, c.stem) for c in o.COUNTERS}
    for document in documents:
        if companies[document.stem].route != phrase.route and (
            phrase.phrase in held(document)[1] or (phrase.phrase, document.stem) in past
        ):
            return "dropped"
    own = [d for d in documents if companies[d.stem].route == phrase.route]
    every_route = {ruled.route for ruled in companies.values()} >= set(ROUTES[phrase.why])
    if every_route and any(phrase.phrase in held(document)[0] for document in own):
        return "calibrated"
    return "provisional"


@pytest.mark.parametrize(
    "phrase", (*o.TABLE, *o.DROPPED), ids=lambda p: f"{p.why}-{p.phrase.replace(' ', '_')}"
)
def test_each_phrase_s_status_recomputes_from_the_recordings(phrase: o.Phrase) -> None:
    assert status_of(phrase) == phrase.status


def test_lafayette_s_window_is_the_only_evidence_for_its_phrase_and_reads_as_its_oracle() -> None:
    reading = read(LAFAYETTE, PHRASES)
    assert reading.not_read is None
    assert [
        (m.phrase, m.match.char_start, m.match.anchor_text, m.quote.char_start, m.quote.anchor_text)
        for m in reading.matches
    ] == [(m.written.casefold(), m.start, m.written, m.quoted, m.quote) for m in LAFAYETTE.matches]
    assert found(reading) == set(LAFAYETTE_RULED.settled_by) == {o.FIRM_IPO}
    assert not [d for d in o.DOCUMENTS if o.FIRM_IPO in held(d)[1]]
    # It decides as the others do: a phrase it holds could never settle a direct listing.
    direct = o.Phrase(o.OFFERING, Pathway.DIRECT_LISTING, o.FIRM_IPO, (), "dropped")
    assert status_of(direct) == direct.status


def test_no_window_of_a_direct_listing_holds_a_traditional_ipo_phrase() -> None:
    direct = [d for d in o.DOCUMENTS if o.COMPANIES[d.stem].route == Pathway.DIRECT_LISTING]
    phrases = {
        p.phrase for p in o.TABLE if p.why == o.OFFERING and p.route == Pathway.TRADITIONAL_IPO
    }
    assert len(direct) == 6 and len(phrases) == 5
    assert [held(document)[1] & phrases for document in direct] == [set()] * 6


def test_the_ten_uses_past_the_trim_are_listed_each_with_its_document_s_hash() -> None:
    assert Tally(counter.phrase for counter in o.COUNTERS) == {
        "best efforts": 2,
        "initial public offering price": 6,
        "registered shareholders": 2,
    }
    for counter in o.COUNTERS:
        (document,) = [d for d in o.DOCUMENTS if d.filing == counter.filing]
        entry = MANIFEST[fixture(document)]
        assert document.stem == counter.stem and entry["full_sha256"] == counter.full_sha256
        assert len(body_of(document)) < counter.position < 1_000_000  # recorded, then trimmed
        assert counter.phrase not in held(document)[1]
        # The sentence itself counts once under the reader's own rule.
        alone = read(document, (counter.phrase,), counter.sentence.encode())
        assert len(alone.matches) == 1
        assert alone.matches[0].match.char_start == counter.sentence.find(counter.phrase)
    assert len({(c.filing, c.position) for c in o.COUNTERS}) == 10


def settled_by(reading: SettlingReading, stem: str) -> dict[str, Pathway]:
    """The calibrated phrases of the company's own candidate set that count, with their routes."""
    return {
        phrase.phrase: phrase.route
        for phrase in o.TABLE
        if phrase.status == "calibrated"
        and phrase.why == o.COMPANIES[stem].why
        and phrase.phrase in found(reading)
    }


@pytest.mark.parametrize("stem", o.COMPANIES)
def test_each_company_settles_on_its_ruled_route_or_stays_unsettled(stem: str) -> None:
    ruled = o.COMPANIES[stem]
    readings = [read(document, PHRASES) for document in o.DOCUMENTS if document.stem == stem]
    phrases: dict[str, Pathway] = {}
    for reading in readings:
        phrases |= settled_by(reading, stem)
    assert set(phrases) == set(ruled.settled_by)
    assert set(phrases.values()) == ({ruled.route} if ruled.settled_by else set())
    if ruled.settled_by:  # each of its documents settles it alone, so one in registration settles
        assert all(settled_by(reading, stem) for reading in readings)


def test_trans_american_holds_none_of_the_phrases_in_anything_recorded() -> None:
    (document,) = [d for d in o.DOCUMENTS if d.stem == "trans_american"]
    assert held(document)[1] & set(PHRASES) == set()


def test_a_phrase_past_the_window_is_not_read_though_the_recording_holds_it() -> None:
    by_filing = {document.filing: document for document in o.DOCUMENTS}
    for filing, phrase in (
        ("0001628280-21-006850", "direct listing"),  # Coinbase's 424B4, at byte 143,737
        ("0001213900-23-017726", o.LESS_BOTH),  # Xiao-I's F-1/A, at byte 128,220
    ):
        window_only, recorded = held(by_filing[filing])
        assert phrase in recorded and phrase not in window_only


def test_a_spac_s_prospectus_holds_an_offering_s_calibrated_phrases() -> None:
    """Why a SPAC whose IPO header could not be fetched must never be settled as an offering:
    L Catterton's earlier statement, read by no tool, says on its cover what an IPO's does, and
    the blocking phrase too, which stops it settling (ruling 1)."""
    reading = read(PRIOR_DOCUMENT, PHRASES, prior_body())
    assert found(reading) == {o.AN_IPO, o.FIRM, o.TRUST, o.BLANK_CHECK}
    assert "read by no tool" in str(MANIFEST[PRIOR]["recorded_for"])
    first = next(m for m in reading.matches if m.phrase == o.BLANK_CHECK)
    block = o.PRIOR_BLOCKING
    assert (first.match.char_start, first.match.anchor_text) == (block.start, block.written)
    assert (first.quote.char_start, first.quote.anchor_text) == (block.quoted, block.quote)
    assert prior_body().find(b"blank check company") == 24_486
    # A filer saying it is not a blank check company does not block: the negation rule holds.
    denied = b"<p>We are not a blank check company.</p>"
    assert read(PRIOR_DOCUMENT, (o.BLANK_CHECK,), denied).matches == ()


def test_each_recording_is_its_document_s_window_at_the_trim() -> None:
    cut = [name for name in MANIFEST if name.startswith("settling") and name.endswith(".htm")]
    whole = "settling_lcaa_0001047469-21-000542_a2243025zs-1a.htm"  # shorter than the budget
    assert len(cut) == 19 and "trimmed" not in MANIFEST[whole]
    sizes = {name: (EDGAR_FIXTURES_DIR / name).stat().st_size for name in cut}
    assert sizes[whole] == 46_962 and sum(sizes.values()) == 3_024_283
    for name in set(cut) - {whole}:
        body, entry = (EDGAR_FIXTURES_DIR / name).read_bytes(), MANIFEST[name]
        assert entry["trimmed"] is True and int(entry["full_size"]) > len(body)
        assert READ_BUDGET < len(body) <= TRIM  # so the reader still sees a cut document (A1)
        assert window(body, TRIM, html=is_html(name)) == body and body.endswith(b">")
