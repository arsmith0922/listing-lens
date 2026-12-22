"""How often a whole main document holds the words D97's next commits rest on, for the statements
recorder's lines. Pure: bytes in, five counts out, always from the whole document and never from a
window. They are measurements for the plan pass. They decide nothing and refuse nothing.

A use is the words in the raw bytes, case ignored, with whitespace, a no-break space or tags
between them, as reader/passage_words.py allows between an anchor's words. A word split inside by
a tag is not found."""

from __future__ import annotations

import re
from typing import Final, NamedTuple

from listinglens.reader.normalize import normalize
from listinglens.reader.passage_words import _GAP

_HYPHEN: Final = rb"(?:%s)?(?:-|&#8209;|&#x2011;|\xe2\x80\x91)(?:%s)?" % (_GAP, _GAP)
# A cut goes from the last ">" at least NEAR bytes before a use to the first "<" at least NEAR
# after it, and never past FAR, so a sentence whose words stand in tags of their own is still seen.
NEAR: Final = 2_000
FAR: Final = 6_000
_MARK: Final = "\ue000\ue001"  # private-use characters put on both sides of the use in its cut
_ALONE: Final = re.compile(r"risk[ \t]factors", re.IGNORECASE)
# Punctuation, and at most one page number: 12, F-12 or S-12.
_BESIDE: Final = re.compile(r"[\W_]*(?:(?:[A-Z]-)?[0-9]{1,4}[\W_]*)?")


def _words(phrase: str) -> re.Pattern[bytes]:
    parts = (re.escape(word.encode("ascii")) for word in phrase.split())
    return re.compile(_GAP.join(parts), re.IGNORECASE)


RISK_FACTORS: Final = _words("risk factors")
THIS_IS_FIRM: Final = _words("this is a firm commitment initial public offering")
FIRM: Final = _words("firm commitment initial public offering")
EXHIBIT_ONLY: Final = re.compile(rb"exhibit" + _HYPHEN + rb"only", re.IGNORECASE)


class Counts(NamedTuple):
    risk_factors: int
    alone: int  # of those, the uses that stand alone on a line of the text
    this_is_firm: int
    firm: int  # the longer wording's uses are among these
    exhibit_only: int


def _cut(body: bytes, start: int, end: int) -> tuple[int, int]:
    """The part of the document around a use, from a tag boundary before it to one after it."""
    low, high = max(0, start - FAR), min(len(body), end + FAR)
    before = body.rfind(b">", low, max(low, start - NEAR))
    after = body.find(b"<", min(high, end + NEAR), high)
    return (low if before < 0 else before + 1), (high if after < 0 else after)


def _alone(body: bytes, start: int, end: int) -> bool:
    """Whether this use is a line of its cut's text by itself, with nothing beside it but
    punctuation or a page number. A use that is in no text (a tag, a comment) is not."""
    first, last = _cut(body, start, end)
    parts = (body[first:start], body[start:end], body[end:last])
    marked = _MARK.join(part.decode("utf-8", "replace") for part in parts)
    held = normalize(marked, xml=False).text.split(_MARK)
    if len(held) != 3:
        return False
    before, words, after = held
    beside = (before.rpartition("\n")[2], after.partition("\n")[0])
    return _ALONE.fullmatch(words) is not None and all(map(_BESIDE.fullmatch, beside))


def counts(body: bytes) -> Counts:
    """The five counts of a whole document."""
    uses = [use.span() for use in RISK_FACTORS.finditer(body)]
    return Counts(
        risk_factors=len(uses),
        alone=sum(_alone(body, start, end) for start, end in uses),
        this_is_firm=sum(1 for _ in THIS_IS_FIRM.finditer(body)),
        firm=sum(1 for _ in FIRM.finditer(body)),
        exhibit_only=sum(1 for _ in EXHIBIT_ONLY.finditer(body)),
    )


def counts_line(path: str, found: Counts) -> str:
    return (
        f'{path}: "risk factors" {found.risk_factors}, alone on a line {found.alone}, '
        f'"this is a firm commitment initial public offering" {found.this_is_firm}, '
        f'"firm commitment initial public offering" {found.firm}, '
        f'"exhibit-only" {found.exhibit_only}'
    )
