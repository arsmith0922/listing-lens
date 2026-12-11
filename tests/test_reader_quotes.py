from __future__ import annotations

import pytest

from listinglens.core.errors import InputValidationError
from listinglens.domain.citation import TextLocator
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.reader.quotes import MAX_QUOTE, Where, locate, quote_span, verify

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


WORDS = "ab " * 200  # 600 characters, a word of two letters every three


@pytest.mark.parametrize(
    ("end", "at", "span"),
    [
        (299, 30, (0, 299)),  # the sentence fits
        (300, 270, (0, 300)),
        (599, 30, (0, 299)),  # from its start, to the last whole word within 300
        (599, 297, (0, 299)),  # the phrase ends within the first 300
        (599, 300, (300, 599)),  # else to its end, from the first whole word within 300
        (599, 450, (300, 599)),
        (900, 450, (153, 452)),  # in neither end's 300: ending at the phrase's end
    ],
    ids=["fits", "fits_at_300", "start", "start_edge", "end_edge", "end", "middle"],
)
def test_the_quote_around_a_phrase_is_whole_words_of_its_sentence(
    end: int, at: int, span: tuple[int, int]
) -> None:
    """R10's rule, used by the 6-K notices (D84) and the settling phrases (D86)."""
    text = WORDS + WORDS
    assert quote_span(text, 0, end, at, at + 2) == span
    assert text[span[0] : span[1]].split() == ["ab"] * ((span[1] - span[0] + 1) // 3)


def test_a_phrase_with_no_space_around_it_is_quoted_from_or_to_its_own_edge() -> None:
    text = "x" * 400 + "phrase" + "y" * 400
    assert quote_span(text, 0, 806, 400, 406) == (400, 406)
    assert quote_span(text, 390, 806, 400, 406) == (390, 406)
