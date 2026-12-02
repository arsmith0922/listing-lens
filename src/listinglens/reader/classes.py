from __future__ import annotations

import re
from typing import Final

from listinglens.domain.removal import (
    ClassFound,
    ClassReason,
    Effect,
    NotRead,
    SecurityClass,
    UnreadClass,
)
from listinglens.reader.normalize import Normalized, Span, runs, strip
from listinglens.reader.quotes import MAX_QUOTE, Where, locate

# Which classes a Form 25 removes (D81), strict and deterministic, with no model. A class is
# decided by its head, the words before its first comma, parenthesis or semicolon or before one
# of the words that start its terms; the head must name exactly one kind, matched on whole words,
# singular or plural, ignoring case. Plain depositary shares, which can represent preferred
# shares, name no kind; a head naming two kinds, such as common stock purchase warrants, is
# ambiguous. A class whose text names no kind anywhere but states a maturity is debt, read as
# notes (D83). Anything not read is never a guess.
_I: Final = re.IGNORECASE
KINDS: Final[tuple[tuple[SecurityClass, re.Pattern[str]], ...]] = (
    (
        "common_equity",
        re.compile(
            r"\b(?:common\s+stock|common\s+shares?|ordinary\s+shares?|"
            r"american\s+depositary\s+(?:shares?|receipts?)|adss?|adrs?)\b",
            _I,
        ),
    ),
    ("warrants", re.compile(r"\bwarrants?\b", _I)),
    ("units", re.compile(r"\bunits?\b", _I)),
    ("rights", re.compile(r"\brights?\b", _I)),
    ("notes", re.compile(r"\b(?:notes?|debentures?|etns?)\b", _I)),
    ("preferred", re.compile(r"\b(?:preferred\s+(?:stock|shares?)|preference\s+shares?)\b", _I)),
)
_HEAD_ENDS: Final = re.compile(
    r"[,(;]|\b(?:each|to\s+purchase|exercisable|representing|consisting|entitling|underlying)\b",
    _I,
)
# Units that may be the company's own equity (ruling 9): a partnership's, an LLC's or a trust's
# equity is often listed as units, and reading it as a class removal would hide a delisting. Such
# units are not read: their head says common units or trust units, or their text names a limited
# partner, a limited partnership, a limited liability company, a partnership interest or a
# beneficial interest.
_EQUITY_UNITS_HEAD: Final = re.compile(r"\b(?:common|trust)\s+units?\b", _I)
_EQUITY_UNITS_TEXT: Final = re.compile(
    r"\b(?:limited\s+partners?|limited\s+partnerships?|limited\s+liability\s+compan(?:y|ies)|"
    r"partnership\s+interests?|beneficial\s+interests?)\b",
    _I,
)
# A maturity (D83): the whole word maturing or matures, or due, optionally followed by on, then a
# month's name with a number or a four-digit year. "due to" and a month with no number are no date.
_MONTH: Final = (
    "(?:january|february|march|april|may|june|july|august|september|october|november|december)"
)
MATURITY: Final = re.compile(
    rf"\b(?:maturing|matures)\b|\bdue\s+(?:on\s+)?(?:{_MONTH}\s+\d|\d{{4}}\b)", _I
)
SECTION: Final = "Description of class of securities"


def head(text: str) -> str:
    """The words before the class's first comma, parenthesis or semicolon, or before the first
    word that starts its terms."""
    found = _HEAD_ENDS.search(text)
    return text if found is None else text[: found.start()]


def kinds(text: str) -> set[SecurityClass]:
    """The kinds the class's head names."""
    named = head(text)
    return {kind for kind, pattern in KINDS if pattern.search(named)}


def kind_of(text: str) -> tuple[SecurityClass | None, ClassReason | None]:
    """The class's kind, or why it cannot be read."""
    if len(text) > MAX_QUOTE:
        return None, "too_long"
    named = kinds(text)
    if named == {"units"} and (
        _EQUITY_UNITS_HEAD.search(head(text)) or _EQUITY_UNITS_TEXT.search(text)
    ):
        return None, "ambiguous_class"  # units that may be the company's equity
    if len(named) == 1:
        return next(iter(named)), None
    if named:
        return None, "ambiguous_class"
    if not any(pattern.search(text) for _, pattern in KINDS) and MATURITY.search(text):
        return "notes", None  # no kind anywhere, and a maturity: debt (D83)
    return None, "unknown_class"


def _split(text: str, span: Span, marks: str) -> list[Span]:
    parts: list[Span] = []
    start = span[0]
    for at in [*(i for i in range(span[0], span[1]) if text[i] in marks), span[1]]:
        stripped = strip(text, start, at)
        if stripped is not None:
            parts.append(stripped)
        start = at + 1
    return parts


def _each_names_one(text: str, piece: Span, parts: list[Span]) -> list[Span]:
    """The parts, when there are two or more and each one's head names exactly one kind; else the
    piece whole."""
    if len(parts) > 1 and all(len(kinds(text[s:e])) == 1 for s, e in parts):
        return parts
    return [piece]


def pieces(normalized: Normalized, region: Span) -> list[Span]:
    """The classes a description lists, in its order. It splits at semicolons and line ends;
    then a piece splits at the boundaries of its elements' text, and then at its commas, each
    only when every part's head names exactly one kind."""
    text = normalized.text
    found: list[Span] = []
    for piece in _split(text, region, ";\n"):
        for part in _each_names_one(text, piece, runs(normalized, *piece)):
            found += _each_names_one(text, part, _split(text, part, ","))
    return found


def read_classes(
    normalized: Normalized, region: Span, where: Where
) -> tuple[list[ClassFound], list[UnreadClass]]:
    """Each class read, with its quote, and each class that could not be, with its reason and its
    quote; a quote is missing only past 300 characters, so only for too_long."""
    read: list[ClassFound] = []
    unread: list[UnreadClass] = []
    for start, end in pieces(normalized, region):
        kind, why = kind_of(normalized.text[start:end])
        quote = locate(normalized.text, start, end, where, SECTION)
        if kind is None or quote is None:  # a piece is stripped and at most 300 characters here
            unread.append(UnreadClass(reason=why or "too_long", quote=quote))
            continue
        read.append(ClassFound(kind=kind, quote=quote))
    return read, unread


def effect_of(read: list[ClassFound], unread: list[UnreadClass]) -> tuple[Effect, NotRead | None]:
    """Common equity, alone or among other classes, makes it the company's delisting, and the
    first class not read beside it is still named; otherwise a class not read makes it not_read;
    otherwise it is a class removal."""
    first = unread[0].reason if unread else None
    if any(found.kind == "common_equity" for found in read):
        return "delisting", first
    if first is not None:
        return "not_read", first
    if read:
        return "class_removal", None
    return "not_read", "no_class_field"
