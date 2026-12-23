from __future__ import annotations

import re
from collections.abc import Sequence

from listinglens.core.errors import InputValidationError
from listinglens.reader import passage_words as w
from listinglens.reader.normalize import Span

# Passages (D87): the parts of a large document that are read, found in its raw bytes. Bytes in,
# spans out, pure. A passage runs from just after the last ">" at or before a hit's start less the
# before-margin, or the body's start when there is none, to just after the first ">" at or after
# the hit's start plus the after-margin, or the body's end when there is none. A ">" is one byte
# UTF-8 never uses inside a character, so no character is cut. Passages that overlap or touch
# merge. A recording keeps each passage at the record margins with the ">" its start was cut after,
# and sets those pieces at their offsets in a body of spaces: every match is shorter than the
# after-margin and starts with a letter, and a space neither starts a match nor ends a tag, so the
# rebuilt body holds the same hits and, at any margins up to the record's, the same passages.


def _refuse(field: str, value: str) -> InputValidationError:
    return InputValidationError(field=field, value=value)


def anchor_hits(body: bytes, anchors: Sequence[re.Pattern[bytes]]) -> tuple[int, ...]:
    """Where each match of every anchor starts, in order, once each."""
    return tuple(sorted({found.start() for anchor in anchors for found in anchor.finditer(body)}))


def passages(body: bytes, hits: Sequence[int], before: int, after: int) -> tuple[Span, ...]:
    """The passages around the hits, merged, in order. The hits are read in order and each start and
    end is carried on to the next hit, so no byte is looked at twice for either."""
    if before < 0 or after < 0:
        raise _refuse("margin", f"{before} {after}")
    spans: list[Span] = []
    start = end = 0
    seen = 0  # how many of the body's first bytes have been looked at for a start
    for hit in sorted(hits):
        if hit - before >= seen:  # the last ">" up to here, else the one before it, else 0
            start = body.rfind(b">", seen, hit - before + 1) + 1 or start
            seen = hit - before + 1
        if hit + after >= end:  # past the last end: the next ">" from here, else the body's end
            end = body.find(b">", hit + after) + 1 or len(body)
        if spans and start <= spans[-1][1]:
            spans[-1] = (spans[-1][0], max(spans[-1][1], end))
        else:
            spans.append((start, end))
    return tuple(spans)


def pieces(body: bytes, anchors: Sequence[re.Pattern[bytes]]) -> tuple[Span, ...]:
    """What a recording keeps of a body: each passage at the record margins, from the ">" its start
    was cut after."""
    found = passages(body, anchor_hits(body, anchors), w.RECORD_BEFORE, w.RECORD_AFTER)
    return tuple((max(start - 1, 0), end) for start, end in found)


def sparse(body: bytes, spans: Sequence[Span]) -> bytes:
    """The spans' bytes, joined in order."""
    return b"".join(body[start:end] for start, end in spans)


def rebuild(size: int, spans: Sequence[Span], kept: bytes) -> bytes:
    """A body of size bytes, spaces but for the spans, which hold kept's bytes in order. The spans
    must be in order, apart, inside the body, and exactly as long as kept."""
    needed = sum(end - start for start, end in spans)
    if needed != len(kept):
        raise _refuse("pieces", f"{needed} != {len(kept)}")
    out = bytearray(b" " * size)
    at = 0
    last = 0
    for start, end in spans:
        if not last <= start < end <= size:
            raise _refuse("pieces", f"{start}..{end}")
        out[start:end] = kept[at : at + end - start]
        at += end - start
        last = end
    return bytes(out)
