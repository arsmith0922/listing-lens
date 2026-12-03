"""The sentences of a text (D84, reading rules version 1): a line is never crossed; a sentence
ends at a period, question mark or exclamation mark, with any closing quote or parenthesis, before
a space and a capital, a digit or an opening quote; never after an abbreviation or an initial."""

from __future__ import annotations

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
