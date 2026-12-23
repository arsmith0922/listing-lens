"""The time and the memory of the readers on hostile pages (D97): each reader reads each page within
one bound, and the memory of many open elements stays under another. The pages are the ones whose
cost once grew with the square of their size: elements that never close, a long line of sentences,
and one phrase used many times in a sentence. Every page is really read: its reader finds in it
what was put there. The bounds are far above what the readers take and far below what they took.
Not yet linear, so not among the pages: a date, or for read_notice a decisive phrase, many times
in one sentence that names an event."""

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
from listinglens.reader.notices import read_notice
from listinglens.reader.sections import read_sections
from listinglens.reader.settling import read_settling
from listinglens.reader.settling_words import READ_BUDGET

CIK, FILING = Cik.parse(1705402), AccessionNumber.parse("0001213900-18-002113")
FILED = date(2026, 1, 2)
SECONDS: Final = 1.0  # the bound on one read
OPEN: Final = 40_000  # the bytes of a page of open elements
LINE: Final = 100_000  # and of any other, the most the settling reader reads
AROUND: Final = 1_000  # what is kept of a page's bytes for what stands before and after it
MIB: Final = 2**20

PHRASE, SEARCHED = "firm commitment basis", "minimum bid price"
# One sentence with a word that each reader looks for, so that none gives up before the page.
MARK = (
    f"The amendment and the exhibit say that the auditor has substantial doubt, on a {PHRASE}, "
    f"about the {SEARCHED}. "
)
MANY = f"{PHRASE}, an auditor dismissed, substantial doubt, {SEARCHED}, "


def _fill(unit: str, size: int) -> str:
    return unit * (size // len(unit))


def _tags(unit: str, size: int) -> str:
    """The tag over and over, with the sentence at least every 5,000 bytes, because a passage is
    only the bytes near a word."""
    parts = size // 5_000 + 1
    return (_fill(unit, size // parts - len(MARK)) + MARK) * parts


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
