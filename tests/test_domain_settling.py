"""The settling reading as data (D86): a match whose anchor is its phrase, case ignored; a quote in
the same document that holds the match at its place; every match in this document and in the text's
order; and no match for a document that was not read."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from listinglens.core.errors import InputValidationError
from listinglens.domain.citation import TextLocator
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.settling import PhraseMatch, SettlingReading, SettlingUnread

CIK, OTHER_CIK = Cik.parse(1705402), Cik.parse(1679788)
FILING = AccessionNumber.parse("0001213900-18-002113")
OTHER = AccessionNumber.parse("0001213900-17-012457")
NAME = "f424b4022018_agmgroup.htm"
PHRASE = "this is an initial public offering"
WRITTEN = "This is an initial public offering"
SENTENCE = "This is an initial public offering of Class A Ordinary Shares."
REFUSED = (InputValidationError, ValidationError)


def locator(
    anchor: str,
    start: int,
    cik: Cik = CIK,
    accession: AccessionNumber = FILING,
    document: str = NAME,
) -> TextLocator:
    return TextLocator(
        cik=cik,
        accession_no=accession,
        document_name=document,
        section_label="Settling phrase",
        anchor_text=anchor,
        char_start=start,
        char_end=start + len(anchor),
    )


def found(start: int = 245, accession: AccessionNumber = FILING) -> PhraseMatch:
    at = locator(WRITTEN, start, accession=accession)
    return PhraseMatch(phrase=PHRASE, match=at, quote=locator(SENTENCE, start, accession=accession))


def reading(*matches: PhraseMatch, not_read: SettlingUnread | None = None) -> SettlingReading:
    return SettlingReading(
        cik=CIK,
        accession_no=FILING,
        document_name=NAME,
        text_rules="1",
        reading_rules="1",
        matches=matches,
        not_read=not_read,
    )


def test_a_document_read_has_its_matches_or_none_and_one_unread_has_its_reason() -> None:
    assert reading(found()).matches == (found(),)
    assert reading().matches == () and reading().not_read is None
    assert reading(not_read="no_text").not_read == "no_text"


def test_a_document_that_was_not_read_has_no_match() -> None:
    with pytest.raises(REFUSED):
        reading(found(), not_read="not_utf8")


@pytest.mark.parametrize("written", ["This is an initial public offer", "this is an ipo"])
def test_a_match_that_is_not_its_phrase_is_refused(written: str) -> None:
    sentence = f"{written} of Class A Ordinary Shares."
    with pytest.raises(REFUSED):
        PhraseMatch(phrase=PHRASE, match=locator(written, 9), quote=locator(sentence, 9))


@pytest.mark.parametrize(
    "quote",
    [
        locator(SENTENCE, 246),
        locator(SENTENCE, 244),
        locator(SENTENCE, 900),
        locator("of Class A Ordinary Shares.", 280),
        locator(WRITTEN[:-1], 245),
        locator(SENTENCE, 245, accession=OTHER),
        locator(SENTENCE, 245, document="ex1-1.htm"),
        locator(SENTENCE, 245, cik=OTHER_CIK),
    ],
    ids=["after", "before", "far", "beside", "short", "filing", "document", "company"],
)
def test_a_quote_that_does_not_hold_the_match_at_its_place_is_refused(quote: TextLocator) -> None:
    with pytest.raises(REFUSED):
        PhraseMatch(phrase=PHRASE, match=locator(WRITTEN, 245), quote=quote)


def test_a_match_in_another_document_or_out_of_order_is_refused() -> None:
    with pytest.raises(REFUSED):
        reading(found(accession=OTHER))
    assert len(reading(found(245), found(900)).matches) == 2
    with pytest.raises(REFUSED):
        reading(found(900), found(245))
