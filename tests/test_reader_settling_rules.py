"""The settling reading's rules, version 1 (D86), on documents written here: what counts as a use
of a phrase, what negates one, what the window leaves out, and why a document is not read. The
negated sentences are from AGM Group's and ATA's recorded prospectuses, past the window."""

from __future__ import annotations

import pytest

from listinglens.core.errors import InputValidationError
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.settling import SettlingReading
from listinglens.reader import settling_words
from listinglens.reader.settling import read_settling

CIK, FILING = Cik.parse(1705402), AccessionNumber.parse("0001213900-18-002113")
FIRM = "firm commitment basis"
LESS = "less the underwriting discount"
BANK = "not being underwritten by any investment bank"
CURLY = chr(0x2019)  # a curly apostrophe


def read(body: bytes, *phrases: str, name: str = "main.htm") -> SettlingReading:
    return read_settling(body, name, cik=CIK, accession=FILING, phrases=phrases)


def count(sentence: str, phrase: str = FIRM) -> int:
    reading = read(f"<html><body><p>{sentence}</p></body></html>".encode(), phrase)
    assert reading.not_read is None
    return len(reading.matches)


def test_the_words_and_bounds_are_the_approved_ones() -> None:
    assert settling_words.READ_BUDGET == 100_000
    assert settling_words.NEGATED_WITHIN == 4
    negators = ("no", "not", "nor", "without", "other than", "unlike", "none", "neither")
    assert negators == settling_words.NEGATORS


@pytest.mark.parametrize("negator", settling_words.NEGATORS)
def test_each_negator_within_the_four_words_before_stops_the_count(negator: str) -> None:
    assert count(f"They sell them {negator} on a firm commitment basis.") == 0
    assert count(f"They sell them {negator.upper()} on a Firm Commitment Basis.") == 0
    assert count("They sell them all on a firm commitment basis.") == 1


def test_the_fourth_word_before_negates_and_the_fifth_does_not() -> None:
    assert count("There is no sale made on firm commitment basis.") == 0
    assert count("There is no sale made on a firm commitment basis.") == 1
    assert count("Anything other than on a firm commitment basis.") == 0
    assert (
        count("Anything other than sales on a firm commitment basis.") == 1
    )  # only "than" is near


def test_fewer_than_four_words_before_are_all_looked_at() -> None:
    assert count("Firm commitment basis.") == 1
    assert count("No firm commitment basis.") == 0
    assert count("On a firm commitment basis.") == 1
    assert count("Not on a firm commitment basis.") == 0


@pytest.mark.parametrize("long", [1, 20, 21, 63, 64, 65, 200, 5_000])
def test_the_four_words_are_the_same_however_long_they_are(long: int) -> None:
    three = " ".join(["x" * long] * 3)
    assert count(f"It is not {three} {FIRM}.") == 0  # the fourth
    assert count(f"It is not x {three} {FIRM}.") == 1  # the fifth
    assert count(f"It cannot {three} {FIRM}.") == 1  # the fourth, and only its end is a negator
    assert count(f"It is not {'; ' * long}{FIRM}.") == 0  # what is between them is no word


def test_no_word_is_cut_wherever_the_walk_back_stops() -> None:
    for space in range(1, 140):
        spaced = f"a b{'.' * space}c"
        assert count(f"It cannot {spaced} {FIRM}.") == 1, space
        assert count(f"It is not {spaced} {FIRM}.") == 0, space


def test_a_word_keeps_its_apostrophes_and_hyphens() -> None:
    for mark in ("'", CURLY):
        assert count(f"No buyer{mark}s first-time well-known offer, firm commitment basis.") == 1
        assert count(f"No buyer{mark}s first-time offer, firm commitment basis.") == 0
    assert count("A no-load, notable firm commitment basis.") == 1  # neither word is a negator
    assert count("It is not-firm commitment basis.") == 1  # the word right before it is "not-"
    assert count("It is not - firm commitment basis.") == 0  # and here a hyphen is a word alone


def test_a_negator_in_the_sentence_before_or_after_the_phrase_does_not_negate_it() -> None:
    assert count("The issuer has none. Firm commitment basis applies.") == 1
    assert count("It has none. On a firm commitment basis.") == 1
    assert count("It has none.</p><p>On a firm commitment basis.") == 1
    assert count("It is on a firm commitment basis, not otherwise.") == 1


def test_the_recorded_negated_sentences_do_not_count() -> None:
    agm = "We have no firm commitment from anyone to purchase all or any of the shares offered."
    assert count(agm, "firm commitment") == 0
    ata = (
        "the new investors purchasing common shares at the initial public offering price of $9.50 "
        "per ADS and without giving effect to underwriting discounts and estimated offering "
        "expenses payable by us."
    )
    assert count(ata, "underwriting discounts") == 0


def test_a_phrase_that_holds_a_negator_is_not_negated_by_it() -> None:
    assert count("The resale is not being underwritten by any investment bank.", BANK) == 1
    assert count("Nor is it not being underwritten by any investment bank.", BANK) == 0
    assert count("The resale is being underwritten by any investment bank.", BANK) == 0


def test_a_phrase_counts_as_whole_words_with_its_case_ignored() -> None:
    assert count("A price less the underwriting discounts.", LESS) == 0
    assert count("On a confirm commitment basis.") == 0
    assert count("On a firm commitment basis2 or a _firm commitment basis.") == 0
    for written in (
        "(firm commitment basis)",
        "FIRM COMMITMENT BASIS(1)",
        "Firm commitment basis,",
    ):
        assert count(f"Sold on a {written} today.") == 1


def test_a_phrase_s_words_stand_one_space_apart_in_one_line_and_one_cell() -> None:
    assert count("On a firm <b>commit</b>ment&nbsp;\r\n  basis.") == 1  # the text rules join these
    for split in (
        "<table><tr><td>firm commitment</td><td>basis</td></tr></table>",
        "<p>firm commitment</p><p>basis</p>",
        "<p>firm commitment<br>basis</p>",
        "<p>firm-commitment basis</p>",
    ):
        assert read(split.encode(), FIRM).matches == ()


def test_every_use_is_returned_in_the_text_s_order_whatever_the_phrases_order() -> None:
    body = (
        b"<p>Less the underwriting discount.</p><p>On a firm commitment basis, less the "
        b"underwriting discount, on a firm commitment basis.</p>"
    )
    expected = [(LESS, 0), (FIRM, 37), (LESS, 60), (FIRM, 97)]
    for phrases in ((LESS, FIRM), (FIRM, LESS)):
        found = read(body, *phrases).matches
        assert [(m.phrase, m.match.char_start) for m in found] == expected
    assert read(body).matches == () and read(body).not_read is None


@pytest.mark.parametrize("before", [0, 5, 150, 279, 280, 281, 400])
@pytest.mark.parametrize("after", [0, 5, 150, 279, 280, 400])
@pytest.mark.parametrize("filler", ["x", "x "])
def test_a_quote_always_holds_its_match_within_300_characters(
    before: int, after: int, filler: str
) -> None:
    sentence = f"{(filler * before)[:before]}({FIRM}){(filler * after)[:after]}"
    (match,) = read(f"<p>{sentence}</p>".encode(), FIRM).matches
    assert FIRM in match.quote.anchor_text and len(match.quote.anchor_text) <= 300
    if len(sentence.strip()) <= 300:
        assert match.quote.anchor_text == sentence.strip()


def test_the_last_line_is_dropped_only_when_the_window_cut_the_document(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Cut after the "<i>", the last line would read as a phrase the document does not hold."""
    body = b"<p>On a firm commitment basis.</p><p>Less the underwriting discount<i>s</i></p>"
    monkeypatch.setattr(settling_words, "READ_BUDGET", body.index(b"s</i>"))
    assert [m.phrase for m in read(body, FIRM, LESS).matches] == [FIRM]
    whole = b"<p>Less the underwriting discount</p>"
    for budget, counted in ((len(whole), 1), (len(whole) - 1, 0)):
        monkeypatch.setattr(settling_words, "READ_BUDGET", budget)
        assert len(read(whole, LESS).matches) == counted


FIRST = b"<p>On a firm commitment basis.</p>"
LONG = FIRST + b"<p>filler</p>" * 10_000  # 130,034 bytes, past the budget


def test_a_phrase_past_the_budget_is_not_read() -> None:
    assert len(LONG) > settling_words.READ_BUDGET
    assert len(read(LONG + FIRST, FIRM).matches) == 1
    assert len(read(FIRST + FIRST, FIRM).matches) == 2


def test_utf_8_is_checked_in_the_window_and_not_past_it() -> None:
    bad = bytes([0xFF])
    assert read(LONG + bad, FIRM).not_read is None
    assert len(read(LONG + bad, FIRM).matches) == 1
    unread = read(FIRST + bad, FIRM)
    assert (unread.not_read, unread.matches) == ("not_utf8", ())


@pytest.mark.parametrize("name", ["main.pdf", "main.xml", "main", "main.htm.gz"])
def test_a_document_that_is_not_html_or_text_is_not_read(name: str) -> None:
    assert read(FIRST, FIRM, name=name).not_read == "not_text"


@pytest.mark.parametrize("name", ["main.htm", "MAIN.HTML", "main.txt"])
def test_html_and_text_documents_are_read_by_their_names(name: str) -> None:
    assert len(read(FIRST, FIRM, name=name).matches) == 1


@pytest.mark.parametrize(
    ("body", "name"),
    [
        (b"", "main.htm"),
        (b"<html><body><img src='a.jpg'></body></html>", "main.htm"),
        (b"<" + b"a" * 100_001 + b">firm commitment basis", "main.htm"),  # no cut point
        (b"<b>on a firm commitment basis</b> " * 5_000, "main.htm"),  # one line, so dropped
        (b"on a firm commitment basis.\n" * 5_000, "main.txt"),  # one line under the text rules
    ],
    ids=["empty", "only_an_image", "an_empty_window", "one_unbroken_line", "a_long_text_document"],
)
def test_a_document_that_leaves_no_text_is_not_read(body: bytes, name: str) -> None:
    reading = read(body, FIRM, name=name)
    assert (reading.not_read, reading.matches) == ("no_text", ())


def test_a_text_document_within_the_budget_is_read_whole() -> None:
    assert len(read(b"on a firm commitment\nbasis.\n" * 3, FIRM, name="main.txt").matches) == 3


def test_a_byte_order_mark_is_not_part_of_the_text() -> None:
    (match,) = read(chr(0xFEFF).encode() + b"Firm commitment basis.", FIRM).matches
    assert match.match.char_start == 0


@pytest.mark.parametrize(
    "phrase", ["", " ", " firm", "firm ", "firm  basis", "firm\tbasis", "x" * 301]
)
def test_a_phrase_that_could_never_be_quoted_is_refused(phrase: str) -> None:
    with pytest.raises(InputValidationError):
        read(FIRST, phrase)
