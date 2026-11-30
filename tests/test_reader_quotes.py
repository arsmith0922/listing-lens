from __future__ import annotations

import pytest

from listinglens.core.errors import InputValidationError
from listinglens.domain.citation import TextLocator
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.reader.quotes import MAX_QUOTE, Where, locate, verify

# A quote is the text at its span (D53, D81): at most 300 characters, with no whitespace at
# either end.
WHERE = Where(Cik.parse(1053092), AccessionNumber.parse("0001143362-23-000495"), "primary_doc.xml")
TEXT = "X0203\nCredit Suisse S&P MLP Index Exchange Traded Notes\n17 CFR 240.12d2-2(a)(1)"


def test_a_quote_is_the_text_at_its_span() -> None:
    start = TEXT.index("Credit")
    end = start + len("Credit Suisse S&P MLP Index Exchange Traded Notes")
    quote = locate(TEXT, start, end, WHERE, "Description of class of securities")
    assert quote is not None
    assert (quote.anchor_text, quote.char_start, quote.char_end) == (TEXT[start:end], start, end)
    assert (quote.cik, quote.accession_no, quote.document_name) == WHERE
    assert verify(TEXT, quote)


@pytest.mark.parametrize(
    ("start", "end"),
    [(3, 3), (5, 7), (0, 6), (-1, 4), (70, 200), (4, 2)],
    ids=["empty", "a_line_end", "whitespace_at_the_end", "before", "beyond", "reversed"],
)
def test_a_span_that_is_empty_outside_or_has_whitespace_at_an_end_is_no_quote(
    start: int, end: int
) -> None:
    assert locate(TEXT, start, end, WHERE, "section") is None


def test_a_quote_is_at_most_300_characters() -> None:
    text = "a" * (MAX_QUOTE + 1)
    assert MAX_QUOTE == 300
    assert locate(text, 0, MAX_QUOTE, WHERE, "section") is not None
    assert locate(text, 0, MAX_QUOTE + 1, WHERE, "section") is None


def test_a_quote_moved_off_its_span_or_past_the_text_does_not_verify() -> None:
    quote = locate(TEXT, 0, 5, WHERE, "section")
    assert quote is not None and verify(TEXT, quote)
    assert not verify("Y" + TEXT, quote)
    assert not verify(TEXT[:4], quote)


@pytest.mark.parametrize("char_end", [24, 26], ids=["shorter", "longer"])
def test_a_text_locator_refuses_an_anchor_that_is_not_its_span_s_length(char_end: int) -> None:
    """D53's check, added with its first producer (D81): the anchor is 15 characters, from 10."""
    with pytest.raises(InputValidationError) as excinfo:
        TextLocator(
            cik=WHERE.cik,
            accession_no=WHERE.accession,
            document_name=WHERE.document,
            section_label="section",
            anchor_text="Exchange Traded",
            char_start=10,
            char_end=char_end,
        )
    assert excinfo.value.field == "anchor_text"
