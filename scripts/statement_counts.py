"""How often a whole main document holds the words D97's next commits rest on, for the statements
recorder's lines. Pure: bytes in, five counts out, always from the whole document and never from a
window. They are measurements for the plan pass. They decide nothing and refuse nothing.

A use is the words in the raw bytes, case ignored, with whitespace, a no-break space or tags
between them, as reader/passage_words.py allows between an anchor's words. A word split inside by
a tag is not found. The lines that are only "Risk Factors" are counted by the reader's own rule, in
reader/exhibit_only.py, on the whole document's text, where such a word is whole again."""

from __future__ import annotations

import re
from typing import Final, NamedTuple

from listinglens.reader.exhibit_only import lone_lines
from listinglens.reader.normalize import normalize
from listinglens.reader.passage_words import _GAP

_HYPHEN: Final = rb"(?:%s)?(?:-|&#8209;|&#x2011;|\xe2\x80\x91)(?:%s)?" % (_GAP, _GAP)


def _words(phrase: str) -> re.Pattern[bytes]:
    parts = (re.escape(word.encode("ascii")) for word in phrase.split())
    return re.compile(_GAP.join(parts), re.IGNORECASE)


RISK_FACTORS: Final = _words("risk factors")
THIS_IS_FIRM: Final = _words("this is a firm commitment initial public offering")
FIRM: Final = _words("firm commitment initial public offering")
EXHIBIT_ONLY: Final = re.compile(rb"exhibit" + _HYPHEN + rb"only", re.IGNORECASE)


class Counts(NamedTuple):
    risk_factors: int
    alone: int  # the lines of the text that are only "Risk Factors"
    this_is_firm: int
    firm: int  # the longer wording's uses are among these
    exhibit_only: int


def counts(body: bytes) -> Counts:
    """The five counts of a whole document."""
    return Counts(
        risk_factors=sum(1 for _ in RISK_FACTORS.finditer(body)),
        alone=lone_lines(normalize(body.decode("utf-8", "replace"), xml=False).text),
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
