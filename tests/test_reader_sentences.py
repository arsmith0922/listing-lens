"""The sentences of a text (D84, reading rules version 1): a line is never crossed; a sentence
ends at a period, question mark or exclamation mark, with any closing quote or parenthesis, before
a space and a capital, a digit or an opening quote; never after an abbreviation or an initial."""

from __future__ import annotations

import pytest

from listinglens.reader.sentences import sentence_spans


def sentences(text: str) -> list[str]:
    return [text[start:end] for start, end in sentence_spans(text)]


def test_a_sentence_ends_before_a_capital_a_digit_or_an_opening_quote() -> None:
    text = 'One ends. Two ends? 3 starts! "Four" starts. \u201cFive\u201d too. (Six) here.'
    assert sentences(text) == [
        "One ends.",
        "Two ends?",
        "3 starts!",
        '"Four" starts.',
        "\u201cFive\u201d too.",
        "(Six) here.",
    ]


def test_a_period_before_a_lower_case_word_ends_nothing() -> None:
    assert sentences("It met the rule, i.e. the bid price. Then it ended.") == [
        "It met the rule, i.e. the bid price.",
        "Then it ended.",
    ]


def test_an_abbreviation_or_an_initial_never_ends_a_sentence() -> None:
    text = (
        "AGM Group Holdings Inc. received it. The U.S. Securities and Exchange Commission and "
        "Mr. Smith of No. 5 St. James wrote on Jan. 5 to John A. Smith. Done."
    )
    assert sentences(text) == [
        "AGM Group Holdings Inc. received it.",
        "The U.S. Securities and Exchange Commission and Mr. Smith of No. 5 St. James wrote on "
        "Jan. 5 to John A. Smith.",
        "Done.",
    ]


@pytest.mark.parametrize(
    "whole",
    [
        "Sold to (Inc. Group) at par.",
        'Sold to "Corp. Two" at par.',
        "Sold to \u201cCo. Three\u201d at par.",
        "Sold to ...Inc. Group at par.",  # the periods before its first letter are no part of it
        "Sold to .A. Smith at par.",
        "Sold to X.Y.Z. Smith at par.",  # its last part is one capital letter
        "Sold to 5Inc. Group at par.",
        "Sold to \u00e9Inc. Group at par.",  # a letter past Z is no part of it either
        "Sold to \u00c9A. Smith at par.",
        "Inc. Group sold it.",
        "A. Smith sold it.",
    ],
)
def test_the_word_before_a_period_starts_at_its_first_letter_from_a_to_z(whole: str) -> None:
    assert sentences(f"{whole} Then more.") == [whole, "Then more."]


@pytest.mark.parametrize(
    ("text", "found"),
    [
        (". Then more.", [".", "Then more."]),  # at the line's start, with no word before it
        ("... Then more.", ["...", "Then more."]),
        ("One\n. Then more.", ["One", ".", "Then more."]),
        ("Inc\n. Then more.", ["Inc", ".", "Then more."]),  # a word on the line before is not it
        ("It is 5. Then more.", ["It is 5.", "Then more."]),
        ("It is Inc . Then more.", ["It is Inc .", "Then more."]),
        ("It is Inc.. Then more.", ["It is Inc..", "Then more."]),
        ("It is Zinc. Then more.", ["It is Zinc.", "Then more."]),
        ("It is \u00c9. Then more.", ["It is \u00c9.", "Then more."]),  # no letter from A to Z
        ("It is x.y. Then more.", ["It is x.y.", "Then more."]),
        ("It is a.Inc. Then more.", ["It is a.Inc.", "Then more."]),  # the whole word is a.Inc
    ],
)
def test_a_period_after_any_other_word_or_none_ends_a_sentence(text: str, found: list[str]) -> None:
    assert sentences(text) == found


def test_a_closing_quote_or_parenthesis_stays_with_its_sentence() -> None:
    text = (
        "The Panel granted it (the \u201cException.\u201d) Next one. "
        "It said \u201cdone.\u201d Last."
    )
    assert sentences(text) == [
        "The Panel granted it (the \u201cException.\u201d)",
        "Next one.",
        "It said \u201cdone.\u201d",
        "Last.",
    ]


def test_a_line_is_never_crossed_and_a_heading_is_its_own_sentence() -> None:
    text = "Nasdaq Notice Received\nThe Company received a notice\nfrom Nasdaq. It acts."
    assert sentences(text) == [
        "Nasdaq Notice Received",
        "The Company received a notice",
        "from Nasdaq.",
        "It acts.",
    ]


def test_spans_are_in_order_with_no_whitespace_at_either_end() -> None:
    text = "  First one.   Second one.  \n\n   \nThird  "
    spans = sentence_spans(text)
    assert [text[s:e] for s, e in spans] == ["First one.", "Second one.", "Third"]
    assert spans == sorted(spans)
    assert sentence_spans("") == []
