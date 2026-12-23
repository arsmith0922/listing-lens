"""Passages (D87): the byte anchors and their bound, the cut after a ">" at each end, the merge,
what a recording keeps, the rebuilt body, and the property the recordings rest on: a body rebuilt
from its pieces holds the same hits and, at any margins up to the record's, the same passages
with the same bytes, checked on every recorded 6-K and prospectus start and on built edge cases."""

from __future__ import annotations

import re
import time
from pathlib import Path

import pytest

from listinglens.core.errors import InputValidationError
from listinglens.reader import passage_words as w
from listinglens.reader.passages import anchor_hits, passages, pieces, rebuild, sparse
from tests.conftest import EDGAR_FIXTURES_DIR

TAG = b"<span style='font-family:Times New Roman'>"
MARGINS = ((w.RECORD_BEFORE, w.RECORD_AFTER), (8_000, 4_000), (0, 0), (1, 1), (12_000, 0))
RECORDED = sorted(
    [*EDGAR_FIXTURES_DIR.glob("notice_*"), *EDGAR_FIXTURES_DIR.glob("settling_*.htm")]
)


@pytest.mark.parametrize(
    "text",
    [
        b"substantial doubt",
        b"Substantial&#160;Doubt",
        b"SUBSTANTIAL&nbsp;DOUBT",
        b"substantial&#xA0;doubt",
        b"substantial\xc2\xa0doubt",
        b"substantial\r\n   doubt",
        b"substantial</span>" + TAG + b"doubt",
        b"substantial" + b"<i>" * 8 + b"doubt",
    ],
)
def test_the_doubt_anchor_reads_through_spaces_entities_and_tags(text: bytes) -> None:
    assert anchor_hits(b"<p>x " + text + b"</p>", w.GOING_CONCERN_ANCHORS) == (5,)


@pytest.mark.parametrize(
    "text",
    [
        b"substantial risks about our ability",  # Trans American's S-1 wording
        b"substantially doubtful",
        b"substantial" + b"<i>" * 9 + b"doubt",  # more runs than allowed
        b"substantial<" + b"x" * 701 + b">doubt",  # a tag longer than allowed
        b"substantial" + b" " * (w.MAX_RUNS * w.MAX_SPACE + 1) + b"doubt",  # too many runs
        b"substantial-doubt",
    ],
)
def test_the_doubt_anchor_does_not_read_other_words_or_long_gaps(text: bytes) -> None:
    assert anchor_hits(text, w.GOING_CONCERN_ANCHORS) == ()


def test_the_opinion_and_auditor_anchors() -> None:
    body = b"present</span> " + TAG + b"fairly; Auditors; an accountant; Accounting&#160;Firm"
    assert anchor_hits(body, (w.OPINION,)) == (0,)
    assert anchor_hits(b"x present fairly", w.GOING_CONCERN_ANCHORS) == (2,)  # the opinion too
    assert [body[at : at + 4] for at in anchor_hits(body, w.AUDITOR_ANCHORS)] == [
        b"Audi",
        b"acco",
        b"Acco",
    ]
    assert anchor_hits(b"accounting policies; present value", (*w.AUDITOR_ANCHORS, w.OPINION)) == ()


@pytest.mark.parametrize(
    "text",
    [
        b"presents fairly",  # L Catterton's 2021 10-K
        b"Presents</span>" + TAG + b"fairly",
        b"presents&#160;fairly",
        b"PRESENTS\xc2\xa0FAIRLY",
        b"present fairly",  # still read
        b"present&nbsp;fairly",
    ],
)
def test_the_opinion_anchor_reads_present_or_presents_fairly(text: bytes) -> None:
    assert anchor_hits(b"<p>x " + text + b"</p>", (w.OPINION,)) == (5,)
    assert anchor_hits(b"<p>x presentsfairly presented fairly</p>", (w.OPINION,)) == ()


def test_a_long_run_of_spaces_is_read_in_linear_time() -> None:
    body = (b"substantial" + b" " * 50_000 + b"x") * 20
    started = time.perf_counter()
    assert anchor_hits(body, (*w.GOING_CONCERN_ANCHORS, *w.AUDITOR_ANCHORS)) == ()
    assert time.perf_counter() - started < 2  # each run atomic: never split every way
    assert anchor_hits(b"substantial" + b" " * 1_600 + b"doubt", (w.DOUBT,)) == (0,)  # 8 runs


@pytest.mark.parametrize("anchor", [w.DOUBT, w.OPINION, w.AUDITOR])
def test_no_match_is_longer_than_max_match_which_is_under_the_record_after_margin(
    anchor: re.Pattern[bytes],
) -> None:
    widest = b"<" + b"x" * w.MAX_TAG + b">"
    pairs = {w.DOUBT: (b"substantial", b"doubt"), w.OPINION: (b"present", b"fairly")}
    first, last = pairs.get(anchor, (b"accounting", b"firm"))
    found = anchor.search(first + widest * w.MAX_RUNS + last)
    assert found is not None and len(found.group()) <= w.MAX_MATCH < w.RECORD_AFTER
    assert w.MAX_MATCH == 11 + 5 + 8 * 702
    assert (w.RECORD_BEFORE, w.RECORD_AFTER) == (12_000, 8_000)


def test_a_passage_runs_from_just_after_a_cut_before_to_just_after_a_cut_after() -> None:
    body = b"<a>0123456789<b>0123456789<c>0123456789"
    # "<a>" is 0 to 2, "<b>" 13 to 15, "<c>" 26 to 28. 16 less 3 is 13: the last ">" at or
    # before it ends "<a>"; 16 plus 3 is 19: the first ">" at or after it ends "<c>".
    assert passages(body, [16], 3, 3) == ((3, 29),)
    assert passages(body, [16], 0, 0) == ((16, 29),)  # a ">" at the hit itself is the cut
    assert passages(body, [5], 100, 100) == ((0, len(body)),)  # none before, none after
    assert passages(b"no cut points", [3], 1, 1) == ((0, 13),)
    assert passages(body, [], 5, 5) == ()


def test_passages_that_overlap_or_touch_merge_and_the_order_of_hits_does_not_matter() -> None:
    body = b"<a>xxxx<b>xxxx<c>xxxx<d>xxxx"  # each tag's ">" at 2, 9, 16 and 23
    assert passages(body, [4, 18], 0, 0) == ((3, 10), (17, 24))
    assert passages(body, [4, 11], 0, 0) == ((3, 17),)  # the second starts where the first ends
    assert passages(body, [18, 4, 11], 0, 0) == ((3, 24),)  # and so does the third


def test_each_end_is_carried_on_to_the_next_hit_until_a_nearer_one_is_there() -> None:
    body = b"aaaa>bbbb>cccc>dddd"  # a ">" at 4, 9 and 14, and 19 bytes
    assert passages(body, [1, 2], 0, 0) == ((0, 5),)  # both before the first
    assert passages(body, [6, 8], 0, 0) == ((5, 10),)  # two hits in one passage
    assert passages(body, [1, 12], 0, 0) == ((0, 5), (10, 15))  # the second has nearer ones
    assert passages(body, [4, 5], 0, 0) == ((5, 10),) == passages(body, [5], 0, 0)
    assert passages(body, [9, 9], 0, 0) == ((10, 10),)  # a cut at the hit is both its ends
    assert passages(body, [16, 18], 0, 0) == ((15, 19),)  # none after them: the body's end
    assert passages(body, [6, 12], 2, 2) == ((5, 15),)  # looked for from 4 and 8, from 10 and 14
    assert passages(body, [6, 12], 3, 1) == ((0, 15),)  # and from 3 and 9


@pytest.mark.parametrize(
    ("body", "found"),
    [
        (b"x" * 20, ((0, 20),)),  # none at all
        (b">" + b"x" * 19, ((1, 20),)),  # one before every hit
        (b"x" * 19 + b">", ((0, 20),)),  # one after every hit
        (b"xx>" + b"x" * 14 + b">xx", ((3, 18),)),  # and both
    ],
)
def test_hits_with_no_cut_between_them_share_one_passage(
    body: bytes, found: tuple[tuple[int, int], ...]
) -> None:
    for before, after in ((0, 0), (1, 1), (2, 0), (0, 5)):
        assert passages(body, [5, 9, 12], before, after) == found


def test_negative_margins_are_refused() -> None:
    with pytest.raises(InputValidationError):
        passages(b"<a>", [0], -1, 0)
    with pytest.raises(InputValidationError):
        passages(b"<a>", [0], 0, -1)


def test_a_recording_keeps_each_passage_from_the_cut_before_it() -> None:
    body = b"<a>" + b"x" * 20_000 + b"<p>substantial doubt</p>" + b"y" * 20_000 + b"<q>z"
    assert anchor_hits(body, w.GOING_CONCERN_ANCHORS) == (20_006,)
    # 20,006 less 12,000 is 8,006: the last ">" at or before it ends "<a>", at 2; 20,006 plus
    # 8,000 is 28,006: the first ">" at or after it ends "<q>", at 40,029.
    assert passages(body, [20_006], w.RECORD_BEFORE, w.RECORD_AFTER) == ((3, 40_030),)
    assert pieces(body, w.GOING_CONCERN_ANCHORS) == ((2, 40_030),)  # with the ">" cut after
    assert pieces(body[3:], w.GOING_CONCERN_ANCHORS) == ((0, 40_027),)  # no cut before: 0
    # Cuts 12,000 and 11,500 bytes before the hit: the record's before-margin takes the first.
    body = b"x" * 1_000 + b">" + b"x" * 499 + b">" + b"x" * 11_499 + b"substantial doubt<z>"
    assert anchor_hits(body, w.GOING_CONCERN_ANCHORS) == (13_000,)
    assert pieces(body, w.GOING_CONCERN_ANCHORS) == ((1_000, len(body)),)


def test_rebuild_sets_the_pieces_in_spaces_and_refuses_what_does_not_fit() -> None:
    assert rebuild(8, [(1, 3), (5, 6)], b"abc") == b" ab  c  "
    assert rebuild(3, [], b"") == b"   "
    for spans, kept in (
        ([(3, 5), (1, 2)], b"abc"),  # out of order
        ([(1, 3), (2, 4)], b"abcd"),  # overlapping
        ([(6, 9)], b"abc"),  # past the body
        ([(1, 3)], b"abc"),  # kept is not as long as the spans
        ([(2, 2)], b""),  # an empty span
    ):
        with pytest.raises(InputValidationError):
            rebuild(8, spans, kept)


def _same(body: bytes, anchors: tuple[re.Pattern[bytes], ...]) -> bool:
    spans = pieces(body, anchors)
    rebuilt = rebuild(len(body), spans, sparse(body, spans))
    hits = anchor_hits(body, anchors)
    if anchor_hits(rebuilt, anchors) != hits:
        return False
    for before, after in MARGINS:
        found = passages(body, hits, before, after)
        if passages(rebuilt, hits, before, after) != found:
            return False
        if any(body[start:end] != rebuilt[start:end] for start, end in found):
            return False
    return True


@pytest.mark.parametrize("path", RECORDED, ids=lambda path: path.name)
def test_every_recorded_document_rebuilds_to_the_same_hits_and_passages(path: Path) -> None:
    body = path.read_bytes()
    assert _same(body, w.AUDITOR_ANCHORS) and _same(body, w.GOING_CONCERN_ANCHORS)


def test_the_recorded_documents_hold_hits_and_their_pieces_decode_when_the_body_does() -> None:
    held = 0
    for path in RECORDED:
        body = path.read_bytes()
        for anchors in (w.AUDITOR_ANCHORS, w.GOING_CONCERN_ANCHORS):
            spans = pieces(body, anchors)
            held += len(spans)
            for start, end in spans:
                body[start:end].decode("utf-8")  # a cut at ">" never splits a character
    assert (held, len(RECORDED)) == (26, 77)


def _filler(n: int) -> bytes:
    return (b"<td style='x'>word</td>" * (n // 23 + 1))[:n]


@pytest.mark.parametrize(
    "body",
    [
        b"substantial doubt" + _filler(30_000),  # a hit at the very start
        _filler(30_000) + b"substantial doubt",  # at the very end, with no cut after it
        _filler(9_000) + b"substantial" + b"<i>" * 8 + b"doubt" + _filler(9_000),
        b"x" * 20_000 + b"substantial doubt" + b"x" * 20_000,  # no cut point at all
        (_filler(13_000) + b"substantial doubt") * 3 + _filler(13_000),  # pieces apart
        (_filler(6_000) + b"present fairly") * 4,  # pieces merged
        _filler(15_000) + b"substantial" + b" " * 1_500 + b">doubt" + _filler(15_000),
        _filler(8_000) + b"Accounting<b>Firm>" + b"auditor" * 3 + _filler(25_000),
    ],
    ids=[
        "at_start",
        "at_end",
        "eight_runs",
        "no_cut_point",
        "apart",
        "merged",
        "a_cut_after_spaces",
        "auditor_words",
    ],
)
def test_built_bodies_rebuild_to_the_same_hits_and_passages(body: bytes) -> None:
    assert _same(body, w.GOING_CONCERN_ANCHORS) and _same(body, w.AUDITOR_ANCHORS)
