from __future__ import annotations

import time
from pathlib import Path

import pytest

from listinglens.domain.citation import TextLocator
from listinglens.domain.removal import ClassFound, ProvisionFound, RemovalReading
from listinglens.reader.classes import SECTION as CLASS_SECTION
from listinglens.reader.form25 import read_form25
from listinglens.reader.form25_fields import SECTION as BOX_SECTION
from listinglens.reader.normalize import TEXT_RULES, Normalized, elements_at, normalize
from listinglens.reader.quotes import verify
from tests.form25_oracles import LENGTHS, ORACLES, Oracle

# The six recorded Form 25s (D81), each read whole and compared with the reading written by hand
# in D81's oracle addendum. Every quote is found exactly once in the document's text, and its
# offset is taken from that one occurrence, never from the reader.
EDGAR = Path(__file__).resolve().parent / "fixtures" / "edgar"
XML_NAMES = ("notificationofremoval", "descriptionclasssecurity", "ruleprovision")


def _bytes(oracle: Oracle) -> bytes:
    return (EDGAR / oracle.fixture).read_bytes()


def _text(oracle: Oracle) -> Normalized:
    markup = _bytes(oracle).decode("utf-8")
    return normalize(markup, xml=oracle.document.endswith(".xml"))


def _quote(oracle: Oracle, text: str, anchor: str, section: str) -> TextLocator:
    assert text.count(anchor) == 1, anchor
    start = text.index(anchor)
    return TextLocator(
        cik=oracle.cik,
        accession_no=oracle.accession,
        document_name=oracle.document,
        section_label=section,
        anchor_text=anchor,
        char_start=start,
        char_end=start + len(anchor),
    )


def _expected(oracle: Oracle) -> RemovalReading:
    text = _text(oracle).text
    provision, box = oracle.provision
    return RemovalReading(
        accession_no=oracle.accession,
        document_name=oracle.document,
        text_rules="1",
        effect=oracle.effect,
        classes=tuple(
            ClassFound(kind=kind, quote=_quote(oracle, text, anchor, CLASS_SECTION))
            for kind, anchor in oracle.classes
        ),
        not_read=None,
        unread=(),  # no recorded Form 25 names a class not read (D83)
        provision=ProvisionFound(provision=provision, quote=_quote(oracle, text, box, BOX_SECTION)),
    )


@pytest.mark.parametrize("stem", list(ORACLES))
def test_each_recorded_form_25_reads_as_written_by_hand(stem: str) -> None:
    oracle = ORACLES[stem]
    reading = read_form25(_bytes(oracle), oracle.document, oracle.cik, oracle.accession)
    assert reading == _expected(oracle)


@pytest.mark.parametrize("stem", list(ORACLES))
def test_every_quote_is_the_text_at_its_span(stem: str) -> None:
    oracle = ORACLES[stem]
    reading = read_form25(_bytes(oracle), oracle.document, oracle.cik, oracle.accession)
    quotes = [found.quote for found in reading.classes]
    quotes += [] if reading.provision is None else [reading.provision.quote]
    text = _text(oracle).text
    assert quotes and all(verify(text, quote) for quote in quotes)
    for quote in quotes:
        assert len(quote.anchor_text) == quote.char_end - quote.char_start <= 300
        assert LENGTHS.get(quote.anchor_text, len(quote.anchor_text)) == len(quote.anchor_text)


def test_the_quote_lengths_are_the_addendum_s() -> None:
    anchors = [a for o in ORACLES.values() for _, a in (*o.classes, o.provision)]
    assert {a: len(a) for a in anchors if a in LENGTHS} == LENGTHS
    assert TEXT_RULES == "1"


@pytest.mark.parametrize("stem", [s for s, o in ORACLES.items() if o.document.endswith(".xml")])
def test_each_xml_form_holds_its_three_elements_once_by_their_lowercased_names(stem: str) -> None:
    found = _text(ORACLES[stem])
    root, *fields = XML_NAMES
    assert len(elements_at(found, (root,))) == 1
    assert all(len(elements_at(found, (root, name))) == 1 for name in fields)
    assert not any(tag != tag.lower() for tag, _ in found.elements)


def test_lucid_s_cover_keeps_its_sgml_wrapper_and_drops_the_served_script() -> None:
    oracle = ORACLES["lucid_25"]
    text = _text(oracle).text
    assert text.splitlines()[0].startswith("25 1 tm2120294d7_25.htm 25")
    assert b"<script" in _bytes(oracle) and "lmTB1nKlC" not in text  # added by the SEC's servers
    lines = text.splitlines()
    box_lines = [line for line in lines if "17 CFR 240.12d2-2(" in line and line[1:2] == " "]
    assert [line[0] for line in box_lines] == [chr(0xA8)] * 5 + ["x"]


def test_lucid_s_second_class_line_is_one_line_of_356_characters() -> None:
    lines = _text(ORACLES["lucid_25"]).text.splitlines()
    joined = [line for line in lines if line.startswith("Warrants, each exercisable")]
    assert len(joined) == 1 and len(joined[0]) == 356 and " per share Units, " in joined[0]


def test_the_largest_recorded_form_25_reads_quickly() -> None:
    oracle = ORACLES["lucid_25"]  # 13,341 bytes
    body = _bytes(oracle)
    started = time.perf_counter()
    for _ in range(20):
        read_form25(body, oracle.document, oracle.cik, oracle.accession)
    assert (time.perf_counter() - started) / 20 < 0.5  # seconds a read, far above what it takes
