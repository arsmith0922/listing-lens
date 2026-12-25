"""The search for a model's quote in its section (D98): any run of whitespace equals any other and
nothing else is forgiven, the words start and end at an edge, the first place is the one cited, and
the citation holds the document's own characters, which verify_passage finds again in its bytes."""

from __future__ import annotations

import pytest

from listinglens.domain.citation import PassageLocator
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.reader.quote_search import (
    Searchable,
    Source,
    find_quote,
    find_words,
    place_of,
    searchable,
)
from listinglens.reader.quotes import Where, passage_text, verify_passage

WHERE = Where(Cik.parse(1), AccessionNumber.parse("0001234567-26-000002"), "f1.htm")


def _section(*paragraphs: str) -> tuple[bytes, Searchable, Source]:
    body = "".join(f"<p>{each}</p>" for each in paragraphs).encode()
    text = passage_text(body, 0, len(body))
    assert text is not None
    return body, searchable(text), Source(WHERE, "Underwriting", (0, len(body)))


def _found(quote: str, *paragraphs: str) -> PassageLocator | str:
    body, held, source = _section(*paragraphs)
    found = find_quote(held, quote, source)
    if isinstance(found, PassageLocator):
        assert verify_passage(body, found)
    return found


@pytest.mark.parametrize(
    "quote",
    [
        "buy all of the shares",
        "buy  all\tof\nthe\u00a0shares",
        "  buy all of the shares\n",
    ],
)
def test_any_run_of_whitespace_equals_any_other(quote: str) -> None:
    found = _found(quote, "They must buy all of", "the shares now.")
    assert isinstance(found, PassageLocator)
    assert found.anchor_text == "buy all of\nthe shares"  # the document's own characters
    assert (found.document_name, found.section_label) == ("f1.htm", "Underwriting")


def test_a_section_with_no_words_holds_no_quote() -> None:
    assert searchable(" \n ").flat == ""
    assert find_words(searchable(""), "buy") is None
    assert find_words(searchable("buy all"), " ") is None


def test_every_word_is_found_at_its_own_place_in_the_text() -> None:
    text = " one  two\n\nthree\tfour "
    held = searchable(text)
    assert held.flat == "one two three four"
    for word in ("one", "two", "three", "four"):
        span = find_words(held, word)
        assert span is not None and text[slice(*span)] == word
    span = find_words(held, "two three four")
    assert span is not None and text[slice(*span)] == "two\n\nthree\tfour"


def test_the_first_of_two_places_is_the_one_cited() -> None:
    body, held, source = _section("We buy all of them.", "Then we buy all of them again.")
    found = find_quote(held, "buy all of them", source)
    assert isinstance(found, PassageLocator) and verify_passage(body, found)
    assert found.char_start == held.text.index("buy") < held.text.rindex("buy")


@pytest.mark.parametrize(
    "quote",
    [
        "They Must buy all of the \u201cshares\u201d",
        'They must buy all of the "shares"',
        "They must buy all of the shares",
        "They must buy all\u2014of the \u201cshares\u201d",
        "They must  buy all of these \u201cshares\u201d",
    ],
)
def test_nothing_but_whitespace_is_forgiven(quote: str) -> None:
    assert _found(quote, "They must buy all of the \u201cshares\u201d.") == "quote_not_found"


def test_one_dash_is_not_another() -> None:
    dashes = ("-", "\u2013", "\u2014")
    for written in dashes:
        for quoted in dashes:
            found = _found(f"a firm{quoted}commitment to buy", f"a firm{written}commitment to buy")
            assert (found == "quote_not_found") == (written != quoted)


@pytest.mark.parametrize(
    ("written", "quote"),
    [
        ("Such contracts have been terminated.", "contracts have been terminated"),
        ("audited by KPMG, a firm", "audited by KPMG"),
        ("the firm (Alder & Birch LLP) acts", "Alder & Birch LLP"),
        ("called \u201cthe VIE\u201d here", "the VIE"),
        ('called "the VIE" here', "the VIE"),
        ("the VIE\u2019s contracts", "the VIE"),
        ("Alder & Co. acts", "Alder & Co."),
        ("an Alder-based firm", "based firm"),
        ("(KPMG)", "(KPMG)"),
    ],
)
def test_an_edge_is_any_place_not_between_two_letters_or_digits(written: str, quote: str) -> None:
    span = find_words(searchable(written), quote)
    assert span is not None and written[slice(*span)] == quote


@pytest.mark.parametrize(
    ("written", "quote"),
    [
        ("unable to control it", "able to control"),
        ("able to controller", "able to control"),
        ("KPMG2", "KPMG"),
        ("2KPMG", "KPMG"),
        ("\u00e9KPMG", "KPMG"),
    ],
)
def test_words_never_start_or_end_inside_another_word(written: str, quote: str) -> None:
    assert find_words(searchable(written), quote) is None
    assert find_words(searchable(f"{written} and {quote}"), quote) == (
        len(written) + 5,
        len(written) + 5 + len(quote),
    )


def test_a_place_in_words_is_found_by_the_same_edges() -> None:
    assert place_of("KPMG", "KPMGs and KPMG, a firm") == 10
    assert place_of("KPMG", "KPMGs") is None
    assert place_of("", "KPMG") is None


def test_a_quote_has_at_most_300_characters_and_is_never_cut() -> None:
    long = " ".join(["word"] * 59)  # 294
    assert isinstance(_found(f"{long} abcde", f"{long} abcde"), PassageLocator)  # 300
    assert _found(f"{long} abcdef", f"{long} abcdef") == "quote_too_long"  # 301


def test_the_document_s_own_whitespace_can_take_a_quote_past_300() -> None:
    words = " ".join(["word"] * 60)  # 299 characters
    held = searchable(words.replace(" ", "  ", 2))  # the document's own is 301
    source = Source(WHERE, "Underwriting", (0, 400))
    assert find_quote(held, words, source) == "quote_too_long"
    assert isinstance(
        find_quote(searchable(words.replace(" ", "  ", 1)), words, source), PassageLocator
    )


def test_a_quote_has_at_least_four_words_unless_a_name_is_asked_for() -> None:
    _, held, source = _section("The underwriter is Alder Securities LLC of Oxford.")
    assert find_quote(held, "Alder Securities LLC", source) == "quote_too_short"
    assert isinstance(find_quote(held, "is Alder Securities LLC", source), PassageLocator)
    assert isinstance(
        find_quote(held, "Alder Securities LLC", source, least_words=1), PassageLocator
    )


@pytest.mark.parametrize("quote", [None, "", " \n"])
def test_no_quote_is_its_own_reason(quote: str | None) -> None:
    _, held, source = _section("The underwriter is Alder.")
    assert find_quote(held, quote, source) == "no_quote"
    assert find_quote(held, quote, source, least_words=1) == "no_quote"


def test_a_quote_across_a_page_break_is_not_found() -> None:
    page = ("They must buy all of", "57", "Table of Contents", "the shares now.")
    assert _found("They must buy all of the shares now.", *page) == "quote_not_found"
    assert isinstance(_found("They must buy all of", *page), PassageLocator)
