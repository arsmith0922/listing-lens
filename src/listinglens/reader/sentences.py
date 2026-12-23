from __future__ import annotations

from string import ascii_letters
from typing import Final

from listinglens.reader import notice_words as w
from listinglens.reader.normalize import Span

# The sentences of a text under the text rules (D84, reading rules version 1). A line of the text
# is never crossed, so a heading or a table cell is its own sentence. Within a line a sentence
# ends at ., ? or !, with any closing quote or parenthesis, before a space and a capital letter, a
# digit or an opening quote or parenthesis, unless the period ends one of the abbreviations or a
# single capital letter (an initial, or the S of U.S.). A text document is one line, so the word
# before a period is found by walking back from it, never by a search from the line's start.
_IN_WORD: Final = frozenset(f"{ascii_letters}.")


def _word_before(line: str, at: int) -> str:
    """The longest run of the letters A to Z, in either case, and periods that ends at the place,
    from its first letter on, or nothing."""
    start = at
    while start > 0 and line[start - 1] in _IN_WORD:
        start -= 1
    return line[start:at].lstrip(".")


def _abbreviated(line: str, at: int) -> bool:
    word = _word_before(line, at)
    return word in w.ABBREVIATIONS or w.INITIAL.fullmatch(word.split(".")[-1]) is not None


def sentence_spans(text: str) -> list[Span]:
    """Each sentence's span in the text, in order, with no whitespace at either end."""
    spans: list[Span] = []
    at = 0
    for line in text.split("\n"):
        start = len(line) - len(line.lstrip())
        for end in w.SENTENCE_END.finditer(line):
            if line[end.start()] == "." and _abbreviated(line, end.start()):
                continue
            spans.append((at + start, at + end.end()))
            start = end.end()
            while start < len(line) and line[start].isspace():
                start += 1
        if line[start:].strip():
            spans.append((at + start, at + len(line.rstrip())))
        at += len(line) + 1
    return [(s, e) for s, e in spans if s < e]
