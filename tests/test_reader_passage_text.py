"""The text of a large document's passages (D87), shared by both readers: the passages around the
anchors at the record margins, their text and the sentences read. A sentence on a cut first or
last line is never read; a document with no hit has no phrase, one with more than 100 passages
is too_many_passages and one not UTF-8 in a passage is not_utf8. A heading is a sentence with no
lower-case word of six letters or more, and a quote starts at its sentence's first letter, digit
or opening bracket (ruling 8), else it is the phrase alone."""

from __future__ import annotations

import pytest

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.reader import passage_words as pw
from listinglens.reader.passage_text import Passage, is_heading, passage_quote, read_passages
from listinglens.reader.quotes import Where

ANCHORS = pw.AUDITOR_ANCHORS
SENTENCE = "The Company dismissed its auditor."
WHERE = Where(Cik.parse(1808110), AccessionNumber.parse("0001213900-24-085560"), "x6k.htm")


def _sentences(body: bytes) -> list[str]:
    read = read_passages(body, ANCHORS)
    assert not isinstance(read, str)
    return [p.text[a:z] for p in read for a, z in p.sentences]


def test_a_short_document_is_one_passage_read_whole() -> None:
    body = f"<p>Head line.</p><p>{SENTENCE}</p><p>Tail line.</p>".encode()
    read = read_passages(body, ANCHORS)
    assert isinstance(read, tuple) and len(read) == 1
    assert (read[0].byte_start, read[0].byte_end) == (0, len(body))
    assert _sentences(body) == ["Head line.", SENTENCE, "Tail line."]


def test_a_sentence_on_a_cut_first_line_is_never_read() -> None:
    """The passage starts after the first ">" more than the before-margin back, inside the line."""
    body = ("<p>" + "a " * 6500 + SENTENCE + "</p><p>Tail line.</p>").encode()
    read = read_passages(body, ANCHORS)
    assert isinstance(read, tuple) and read[0].byte_start == 3
    assert _sentences(body) == ["Tail line."]
    assert _sentences(("<p>" + "a " * 10 + SENTENCE + "</p>").encode()) == ["a " * 10 + SENTENCE]


def test_a_sentence_on_a_cut_last_line_is_never_read() -> None:
    body = (f"<p>Head line.</p><p>{SENTENCE} " + "b " * 4500 + "</p><p>c</p>").encode()
    read = read_passages(body, ANCHORS)
    assert isinstance(read, tuple) and read[0].byte_end < len(body)
    assert _sentences(body) == ["Head line."]


def test_a_document_with_no_hit_too_many_passages_or_bad_bytes_is_unread() -> None:
    assert read_passages(b"<p>Nothing to read.</p>", ANCHORS) == "no_phrase"
    gap = (b"<i></i>" + b" " * 993) * 21  # a ">" every 1,000 bytes, 21,000 bytes to the next hit
    apart = b"<p>auditor</p>" + gap
    assert pw.MAX_PASSAGES == 100
    assert isinstance(read_passages(apart * pw.MAX_PASSAGES, ANCHORS), tuple)
    assert read_passages(apart * (pw.MAX_PASSAGES + 1), ANCHORS) == "too_many_passages"
    assert read_passages(b"<p>caf\xe9 auditor</p>", ANCHORS) == "not_utf8"


@pytest.mark.parametrize(
    ("sentence", "heading"),
    [
        ("Dismissal of Independent Registered Public Accounting Firm", True),
        ("(a) Dismissal of Previous Independent Registered Public Accounting Firm.", True),
        ("Substantial Doubt about the Company's Ability to Continue as a Going Concern", True),
        ("RATIFICATION OF SELECTION OF INDEPENDENT REGISTERED PUBLIC ACCOUNTING FIRM", True),
        ("On June 26, 2023, we were dismissed.", False),
        ("See Substantial Doubt about the Company's Ability section of this report.", False),
    ],
    ids=["title", "lettered", "doubt_heading", "capitals", "dismissed", "a_reference"],
)
def test_a_heading_has_no_lower_case_word_of_six_letters(sentence: str, heading: bool) -> None:
    assert is_heading(sentence, (0, len(sentence))) is heading


def _passage(text: str) -> Passage:
    return Passage(0, len(text.encode()), text, ((0, len(text)),))


@pytest.mark.parametrize(
    ("text", "quoted"),
    [
        ("\u25cf\tThere is substantial doubt.", "There is substantial doubt."),
        ("(i)\tOn May 10, 2024, HTL resigned.", "(i)\tOn May 10, 2024, HTL resigned."),
        ("- 2024: the auditor resigned.", "2024: the auditor resigned."),
        ("\u201cThe auditor resigned.", "The auditor resigned."),
    ],
    ids=["bullet_and_tab", "bracket_kept", "dash", "opening_quote"],
)
def test_a_quote_starts_at_its_sentence_s_first_letter_digit_or_bracket(
    text: str, quoted: str
) -> None:
    at = text.index("re")
    quote = passage_quote(_passage(text), (0, len(text)), (at, at + 2), WHERE, "Section")
    assert quote is not None and quote.anchor_text == quoted
    assert text.endswith(quote.anchor_text) and quote.char_end == len(text)


def test_a_sentence_with_no_whole_words_to_quote_is_quoted_as_its_phrase() -> None:
    text = "x" * 400 + "dismissed" + "y" * 400
    quote = passage_quote(_passage(text), (0, len(text)), (400, 409), WHERE, "Section")
    assert quote is not None and quote.anchor_text == "dismissed"
