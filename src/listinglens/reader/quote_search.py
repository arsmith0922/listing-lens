from __future__ import annotations

import re
from bisect import bisect_left, bisect_right
from typing import Final, NamedTuple

from listinglens.domain.citation import PassageLocator
from listinglens.domain.reading import Unproven
from listinglens.reader.normalize import Span
from listinglens.reader.quotes import MAX_QUOTE, Where, locate_passage

# Where a model's quote stands in the section it was copied from (D98). Any run of whitespace equals
# any other, and nothing else is forgiven: not case, not quotation marks, not dashes. The words must
# start and end at an edge, which is any place where the characters on its two sides are not both
# letters or digits, so a quote may stop before the filing's full stop, comma or closing mark, and
# "able to control" is not found in "unable to control". The first place is the one cited, and what
# is cited is the document's own characters there. The search takes time that grows with the text.
SEARCH_RULES: Final = "1"
MIN_WORDS: Final = 4  # fewer say too little to rest an answer on, but for a name in a table
_WORD: Final = re.compile(r"\S+")
_LETTER: Final = re.compile(r"[^\W\d_]")


class Searchable(NamedTuple):
    """A section's text, the same words with one space between them, where each word starts in the
    one and in the other, and where each line starts among those words."""

    text: str
    flat: str
    in_flat: tuple[int, ...]
    in_text: tuple[int, ...]
    lines: tuple[int, ...]


class Source(NamedTuple):
    """What a citation needs beside its span: the document, the section's label and its bytes."""

    where: Where
    label: str
    passage: Span


def one_space(text: str) -> str:
    """The words of the text with one space between them."""
    return " ".join(text.split())


def searchable(text: str) -> Searchable:
    """The section made ready once, for every quote that is looked for in it."""
    in_flat: list[int] = []
    in_text: list[int] = []
    lines: list[int] = []
    words: list[str] = []
    at = end = 0
    for word in _WORD.finditer(text):
        if not words or "\n" in text[end : word.start()]:
            lines.append(at)
        end = word.end()
        in_flat.append(at)
        in_text.append(word.start())
        words.append(word.group())
        at += len(word.group()) + 1
    return Searchable(text, " ".join(words), tuple(in_flat), tuple(in_text), tuple(lines))


def _at_edges(words: str) -> re.Pattern[str]:
    """The words, where neither end of them stands between two letters or digits. The pattern starts
    with the words themselves, and looks back over them for the first edge, because the search is
    then linear in a text that almost holds them at every place."""
    after = r"(?![^\W_])" if words[-1].isalnum() else ""
    before = rf"(?<![^\W_](?s:.{{{len(words)}}}))" if words[0].isalnum() else ""
    return re.compile(f"{re.escape(words)}{after}{before}")


def _edge(text: str, at: int) -> bool:
    """Whether a word may end at the place."""
    return at >= len(text) or not (text[at - 1].isalnum() and text[at].isalnum())


def place_of(words: str, flat: str) -> int | None:
    """The first place where the words stand in the text from edge to edge, both with one space
    between their words already, or None when they stand nowhere."""
    if not words or words not in flat:
        return None
    found = _at_edges(words).search(flat)
    return None if found is None else found.start()


def _in_text(held: Searchable, at: int) -> int:
    """The place in the section's own text of a character of its words."""
    word = bisect_right(held.in_flat, at) - 1
    return held.in_text[word] + at - held.in_flat[word]


def find_words(held: Searchable, words: str) -> Span | None:
    """The first place in the section's own text where the words stand from edge to edge, any run of
    whitespace equal to any other, or None when they stand nowhere."""
    wanted = one_space(words)
    at = place_of(wanted, held.flat)
    if at is None:
        return None
    return _in_text(held, at), _in_text(held, at + len(wanted) - 1) + 1


def has_row(held: Searchable, name: str) -> bool:
    """Whether a table row is the name's own: the name starts a line, and no other letter stands on
    the line it ends on. A name can run over two lines, as ATA's lead underwriter does."""
    for start in held.lines:
        if held.flat.startswith(name, start):
            end = start + len(name)
            line = bisect_left(held.lines, end)
            stop = held.lines[line] if line < len(held.lines) else len(held.flat)
            if _edge(held.flat, end) and _LETTER.search(held.flat, end, stop) is None:
                return True
    return False


def find_quote(
    held: Searchable, quote: str | None, source: Source, *, least_words: int = MIN_WORDS
) -> PassageLocator | Unproven:
    """The quote's citation, holding the document's own characters, or why there is none. A quote
    over 300 characters is never cut to fit."""
    words = one_space(quote or "")
    if not words:
        return "no_quote"
    if len(words) > MAX_QUOTE:
        return "quote_too_long"
    if words.count(" ") + 1 < least_words:
        return "quote_too_short"
    span = find_words(held, words)
    if span is None:
        return "quote_not_found"
    return locate_passage(held.text, span, source.passage, source.where, source.label) or (
        "quote_too_long"  # the document's own whitespace takes it past 300
    )
