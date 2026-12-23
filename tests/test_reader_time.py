"""The time and the memory of the readers on hostile pages (D97): each reader reads each page within
one bound, and the memory of many open elements stays under another. The pages are the ones whose
cost once grew with the square of their size: elements that never close, a long line of sentences,
one phrase used many times in a sentence, a date, a decisive phrase or a stem many times in a
sentence that names an event, many reports and doubts, and many hits with no tag between them. Where
a page of this size does not show such a cost well, the part that had it is called by itself on
more. Every page is really read: its reader finds in it what was put there. The bounds are far
above what the readers take and far below what they took."""

from __future__ import annotations

import time
import tracemalloc
from collections.abc import Callable
from datetime import date
from typing import Final

import pytest

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.reader.auditor import read_auditor_change
from listinglens.reader.exhibit_only import exhibit_note
from listinglens.reader.form25 import read_form25
from listinglens.reader.form25_fields import ADDRESS_LABEL, CLASS_LABEL
from listinglens.reader.going_concern import read_going_concern
from listinglens.reader.going_concern_reports import Report, report_of, reports
from listinglens.reader.notices import Found, Kind, counted, decide, read_notice
from listinglens.reader.passage_text import Passage
from listinglens.reader.passage_words import RECORD_AFTER, RECORD_BEFORE
from listinglens.reader.passages import passages
from listinglens.reader.sections import read_sections
from listinglens.reader.settling import read_settling
from listinglens.reader.settling_words import READ_BUDGET

CIK, FILING = Cik.parse(1705402), AccessionNumber.parse("0001213900-18-002113")
FILED = date(2026, 1, 2)
SECONDS: Final = 1.0  # the bound on one read
OPEN: Final = 40_000  # the bytes of a page of open elements
LINE: Final = 100_000  # and of any other, the most the settling reader reads
TIMES: Final = 20_000  # how many reports, sentences or phrases
BODY: Final = 4_000_000  # the bytes of a body with no tag, and a hit at every 32nd
AROUND: Final = 1_000  # what is kept of a page's bytes for what stands before and after it
MIB: Final = 2**20

PHRASE, SEARCHED = "firm commitment basis", "minimum bid price"
# One sentence with a word that each reader looks for, so that none gives up before the page.
MARK = (
    f"The amendment and the exhibit say that the auditor has substantial doubt, on a {PHRASE}, "
    f"about the {SEARCHED}. "
)
MANY = f"{PHRASE}, an auditor dismissed, substantial doubt, {SEARCHED}, "
DATE = "May 1, 2025 "
OPINION = "In our opinion it presents fairly."
TENURE = "We served as the Company's auditor."
DOUBT = "Substantial doubt about our ability to continue as a going concern exists."


def _fill(unit: str, size: int) -> str:
    return unit * (size // len(unit))


def _tags(unit: str, size: int) -> str:
    """The tag over and over, with the sentence at least every 5,000 bytes, because a passage is
    only the bytes near a word."""
    parts = size // 5_000 + 1
    return (_fill(unit, size // parts - len(MARK)) + MARK) * parts


def _event(unit: str, size: int) -> str:
    """One sentence that names an event, with the unit over and over and one phrase that counts."""
    return f"Nasdaq notified us of our auditor dismissed {_fill(unit, size)} not in compliance."


PAGES: Final[dict[str, tuple[int, Callable[[int], str]]]] = {
    "elements_never_closed": (OPEN, lambda size: _tags("<b>", size)),
    "elements_never_closed_with_text": (OPEN, lambda size: _tags("<b>x", size)),
    "end_tags_for_nothing_open": (
        OPEN,
        lambda size: _tags("<b>", size // 2) + _tags("</i>", size // 2),
    ),
    "short_sentences_on_one_line": (LINE, lambda size: _fill("It is so. ", size)),
    "one_long_word": (
        LINE,
        lambda size: f"{'a' * (size // 2)}. Then {'a' * (size // 2)} 5. The end.",
    ),
    "one_phrase_many_times": (LINE, lambda size: _fill(f"{PHRASE} ", size)),
    "every_phrase_many_times": (LINE, lambda size: _fill(MANY, size)),
    "many_initials": (LINE, lambda size: _fill("A. ", size)),
    "one_date_many_times": (LINE, lambda size: _event(DATE, size)),
    "one_deficiency_many_times": (LINE, lambda size: _event("not in compliance ", size)),
    "one_panel_decision_many_times": (LINE, lambda size: _event("Panel granted ", size)),
    "withdr_in_one_long_word": (LINE, lambda size: _event("withdr", size)),
    "commence_in_one_long_word": (LINE, lambda size: _event("commence", size)),
    "grant_in_one_long_word": (LINE, lambda size: _event("grant", size)),
    "many_opinions_and_doubts": (LINE, lambda size: _fill(f"{OPINION} {DOUBT} ", size)),
    "many_hits_with_no_tag": (LINE, lambda size: _fill("our auditor in substantial doubt ", size)),
}


def _main(page: str) -> bytes:
    """A main document. The page stands in one long link, so that the sections' reader makes its
    text too."""
    return f'<p>{MARK}</p><p><a href="#x">{MARK}{page}</p>'.encode()


def _cover(page: str) -> bytes:
    """An issuer's Form 25, with the page among its classes."""
    return f"<p>{ADDRESS_LABEL}</p><p>Common Stock</p><p>{page}</p><p>{CLASS_LABEL}</p>".encode()


def _form(page: str) -> bytes:
    """An exchange's Form 25, with the page after its class."""
    named = "<descriptionClassSecurity>Common Stock</descriptionClassSecurity>"
    return f"<notificationOfRemoval>{named}<x>{page}</notificationOfRemoval>".encode()


def _settling(page: str) -> bool:
    body = _main(page)
    found = read_settling(body, "x.htm", cik=CIK, accession=FILING, phrases=(PHRASE,))
    return len(found.matches) > 1


def _exhibit(page: str) -> bool:
    return exhibit_note(_main(page), "x.htm", cik=CIK, accession=FILING) is not None


def _sections(page: str) -> bool:
    found = read_sections(_main(page), "x.htm", cik=CIK, accession=FILING)
    return found.not_read == "contents_not_linked"


def _notice(page: str) -> bool:
    found = read_notice(
        _main(page),
        "x.htm",
        cik=CIK,
        accession=FILING,
        filed=FILED,
        phrases=(SEARCHED,),
        announces=True,
    )
    return found.outcome is not None


def _form25_html(page: str) -> bool:
    return read_form25(_cover(page), "x.htm", CIK, FILING).effect == "delisting"


def _form25_xml(page: str) -> bool:
    return read_form25(_form(page), "x.xml", CIK, FILING).effect == "delisting"


def _auditor(page: str) -> bool:
    found = read_auditor_change(
        _main(page), "x.htm", cik=CIK, accession=FILING, filed=FILED, role="cover"
    )
    return found.outcome is not None


def _going_concern(page: str) -> bool:
    found = read_going_concern(_main(page), "x.htm", cik=CIK, accession=FILING, own_period=FILED)
    return found.outcome is not None


READERS: Final[dict[str, Callable[[str], bool]]] = {
    "read_settling": _settling,
    "exhibit_note": _exhibit,
    "read_sections": _sections,
    "read_notice": _notice,
    "read_form25_html": _form25_html,
    "read_form25_xml": _form25_xml,
    "read_auditor_change": _auditor,
    "read_going_concern": _going_concern,
}


@pytest.mark.parametrize("page", list(PAGES))
@pytest.mark.parametrize("reader", list(READERS))
def test_each_reader_reads_each_hostile_page_within_the_bound(reader: str, page: str) -> None:
    size, make = PAGES[page]
    made = make(size - AROUND)
    started = time.perf_counter()
    read = READERS[reader](made)
    spent = time.perf_counter() - started
    assert read  # it found what was put there
    assert spent < SECONDS


def _counts(unit: str) -> bool:
    text = _event(unit, 2 * LINE)
    return len(counted(text, [(0, len(text))], FILED)) == 1


def _decides(kind: Kind, outcome: str) -> bool:
    """A sentence with many phrases of one kind, in a document that finds compliance too."""
    text = _event(DATE, 2 * LINE)
    found = [Found(kind, 0, len(text), at, at + 1) for at in range(TIMES)]
    decided = decide(text, [*found, Found("regained", 0, len(text), 0, 1)])
    return decided is not None and decided[0] == outcome


def _report_for_each_doubt() -> bool:
    found = tuple(Report(at, at + 5, None) for at in range(0, 10 * TIMES, 10))
    return all(report_of(found, report.start + 1) == report for report in found)


def _tenure_for_each_opinion() -> bool:
    text = f"{TENURE}\n" * TIMES + f"{OPINION}\n" * TIMES
    long, first = len(TENURE) + 1, (len(TENURE) + 1) * TIMES
    spans = [(at, at + long - 1) for at in range(0, first, long)]
    spans += [(at, at + len(OPINION)) for at in range(first, len(text), len(OPINION) + 1)]
    return len(reports(Passage(0, len(text), text, tuple(spans)))) == TIMES


def _ends_for_each_hit() -> bool:
    found = passages(b"x" * BODY, range(0, BODY, 32), RECORD_BEFORE, RECORD_AFTER)
    return found == ((0, BODY),)


PARTS: Final[dict[str, Callable[[], bool]]] = {
    "the_event_date_of_a_notice": lambda: _counts(DATE),
    "the_event_date_of_an_auditor_change": lambda: _auditor(_event(DATE, 2 * LINE)),
    "withdr": lambda: _counts("withdr"),
    "commence": lambda: _counts("commence"),
    "initiate": lambda: _counts("initiate"),
    "grant": lambda: _counts("grant"),
    "the_condition_of_a_panel_decision": lambda: _decides("panel", "regained"),
    "how_a_sentence_ends": lambda: _decides("deficiency", "deficiency"),
    "the_report_of_each_doubt": _report_for_each_doubt,
    "the_tenure_of_each_opinion": _tenure_for_each_opinion,
    "the_ends_of_each_passage": _ends_for_each_hit,
}


@pytest.mark.parametrize("part", list(PARTS))
def test_each_part_that_once_took_the_square_of_its_input_is_within_the_bound(part: str) -> None:
    started = time.perf_counter()
    read = PARTS[part]()
    spent = time.perf_counter() - started
    assert read  # it found what was put there
    assert spent < SECONDS


@pytest.mark.parametrize(
    ("stem", "after"),
    [
        ("withdr", "its request for a hearing"),
        ("commence", "delisting proceedings"),
        ("initiate", "delisting procedures"),
        ("grant", "an extension"),
    ],
)
def test_at_most_twenty_letters_follow_a_stem(stem: str, after: str) -> None:
    for letters, found in ((0, 1), (20, 1), (21, 0)):
        text = f"Nasdaq notified us: {stem}{'e' * letters} {after}."
        assert len(counted(text, [(0, len(text))], FILED)) == found, letters


def test_each_page_is_as_long_as_it_says_and_none_is_past_what_is_read() -> None:
    for name, (size, make) in PAGES.items():
        assert size - AROUND < len(_main(make(size - AROUND))) <= size <= READ_BUDGET, name


def test_the_memory_of_many_open_elements_grows_with_the_page_and_not_its_square() -> None:
    page = _tags("<b>", 20_000)
    assert page.count("<b>") > 6_000
    tracemalloc.start()
    try:
        assert _settling(page)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert peak < 20 * MIB
