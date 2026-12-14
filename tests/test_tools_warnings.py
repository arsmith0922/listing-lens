"""list_red_flags' auditor-change and going-concern part through the tool (D87 commit 3), on the
recorded stack at 2026-10-31 and 2026-11-25: for each recorded company, both searches' counts,
mentions and lookups; each new flag's date, detail, period, letter and quote, each quote commit
2's oracle for the document read and verified at its span of the rebuilt body; the alleviation
context; the note; and the requests in order, within the bound. Every value is written by hand
in tests/warning_tool_oracles.py."""

from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from listinglens.domain.citation import PassageLocator
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.reader.quotes import verify_passage
from listinglens.tools.args import ListRedFlagsArgs
from listinglens.tools.models_flags import FlagView, ListRedFlagsResult
from listinglens.tools.models_warnings import PassageQuoteView, WarningMentionView
from tests import warning_read_support as rs
from tests.auditor_oracles import ORACLES as AUDITOR
from tests.going_concern_oracles import ORACLES as CONCERN
from tests.tools_stack import recorded_service
from tests.warning_record_support import STEMS
from tests.warning_tool_oracles import (
    DAY,
    EARLIER,
    EXPECTED,
    Counts,
    Expected,
    Shown,
    at_earlier,
    oracle,
    warning_requests,
)

DAYS = pytest.mark.parametrize("day", [EARLIER, DAY], ids=["2026-10-31", "2026-11-25"])
CALLS: dict[tuple[str, date], tuple[ListRedFlagsResult, list[str]]] = {}
BOUND = 53  # D84's 28, then each new search's three pages and its documents: 10, then 6 and 3


def call(tmp: Path, stem: str, day: date) -> tuple[ListRedFlagsResult, list[str]]:
    """The tool's result and every request it made, once per company and day."""
    if (stem, day) not in CALLS:
        start = datetime(day.year, day.month, day.day, 12, tzinfo=UTC)
        cik = str(STEMS[stem])
        with recorded_service(tmp, start=start) as (service, routed, _):
            result = service.list_red_flags(ListRedFlagsArgs(cik=cik))
        CALLS[(stem, day)] = (result, list(routed.requested))
    return CALLS[(stem, day)]


def expected_at(stem: str, day: date) -> Expected:
    return EXPECTED[stem] if day == DAY else at_earlier(stem)


def passage(number: int) -> PassageQuoteView:
    """Commit 2's oracle quote, as the tool shows it."""
    stem, filing, document = oracle(number)
    if number <= len(AUDITOR):
        found = AUDITOR[number - 1]
        spans = (found.byte_start, found.byte_end, found.start, found.end, found.anchor)
        section = "Auditor change"
    else:
        found_c = CONCERN[number - len(AUDITOR) - 1]
        spans = (found_c.byte_start, found_c.byte_end, found_c.start, found_c.end, found_c.anchor)
        section = "Going concern"
    return PassageQuoteView(
        kind="passage",
        cik=Cik.parse(STEMS[stem]).padded,
        accession_no=filing,
        document_name=document,
        section_label=section,
        anchor_text=spans[4],
        byte_start=spans[0],
        byte_end=spans[1],
        char_start=spans[2],
        char_end=spans[3],
    )


def verified(quote: PassageQuoteView, stem: str) -> bool:
    """Whether the quote is the text at its span of the recorded body, rebuilt."""
    locator = PassageLocator(
        cik=Cik.parse(quote.cik),
        accession_no=AccessionNumber.parse(quote.accession_no),
        document_name=quote.document_name,
        section_label=quote.section_label,
        anchor_text=quote.anchor_text,
        byte_start=quote.byte_start,
        byte_end=quote.byte_end,
        char_start=quote.char_start,
        char_end=quote.char_end,
    )
    body = rs.body(stem, quote.accession_no, quote.document_name)
    return verify_passage(body, locator)


def counts_of(result: ListRedFlagsResult, search: str) -> Counts:
    view = result.auditor_search if search == "auditor" else result.going_concern_search
    beside = getattr(view, "alleviations_beside", 0)
    return Counts(
        view.status, view.matched, view.read, view.after_decision, view.limit_reached,
        view.not_in_record, view.readings, view.mentions_omitted, beside,
    )  # fmt: skip


def flag_of(view: FlagView) -> tuple[int, date, str | None]:
    """The flag as an oracle: its quote's oracle number, its date and its letter."""
    assert view.quote is not None and view.quote.kind == "passage"
    numbers = [n for n in range(1, 63) if oracle(n)[1:] == (view.quote.accession_no,
               view.quote.document_name) and passage(n) == view.quote]  # fmt: skip
    assert len(numbers) == 1, view
    return numbers[0], view.on, view.auditor_letter


@pytest.mark.parametrize("stem", sorted(EXPECTED))
@DAYS
def test_each_search_s_counts(tmp_path: Path, stem: str, day: date) -> None:
    result, _ = call(tmp_path, stem, day)
    expected = expected_at(stem, day)
    assert counts_of(result, "auditor") == expected.auditor
    assert counts_of(result, "concern") == expected.concern
    for view in (result.auditor_search, result.going_concern_search):
        assert view.error is None and not view.truncated
        assert (view.text_rules, view.reading_rules) == (
            (None, None) if not view.read else ("1", "1")
        )


@pytest.mark.parametrize("stem", sorted(EXPECTED))
@DAYS
def test_each_flag_s_date_detail_period_letter_and_quote(
    tmp_path: Path, stem: str, day: date
) -> None:
    result, _ = call(tmp_path, stem, day)
    expected = expected_at(stem, day)
    first = result.window.first_day
    for kind, wanted in (
        ("reported_auditor_change", expected.changes),
        ("going_concern_doubt", expected.doubts),
    ):
        count = next(c for c in result.flag_counts if c.kind == kind)
        window = [s for s in wanted if s.on >= first]
        assert (count.in_window, count.before_window, count.looked_for) == (
            len(window), len(wanted) - len(window), True,
        )  # fmt: skip
        shown = [f for f in (*result.flags, *result.history) if f.kind == kind]
        assert [flag_of(f) for f in shown if f.on >= first] == [tuple(s) for s in window]
        before = [tuple(s) for s in wanted if s.on < first]
        assert [flag_of(f) for f in shown if f.on < first] == before[: len(shown) - len(window)]
        for view in shown:
            number = flag_of(view)[0]
            found = AUDITOR[number - 1] if number <= len(AUDITOR) else None
            detail = found.ended_by if found else CONCERN[number - len(AUDITOR) - 1].said_by
            period = None if found else rs.own_period(stem, oracle(number)[1])
            assert (view.detail, view.period, view.severity) == (
                detail, period, "medium" if found else "high",
            )  # fmt: skip
            assert isinstance(view.quote, PassageQuoteView) and verified(view.quote, stem)


def mentioned(mention: WarningMentionView) -> Shown:
    numbers = [n for n in range(1, 63) if passage(n) == mention.quote]
    assert len(numbers) == 1 and mention.filing.filed_date is not None
    return Shown(numbers[0], mention.filing.filed_date, mention.auditor_letter)


@pytest.mark.parametrize("stem", sorted(EXPECTED))
@DAYS
def test_each_search_s_mentions_and_their_reasons(tmp_path: Path, stem: str, day: date) -> None:
    result, _ = call(tmp_path, stem, day)
    expected = expected_at(stem, day)
    for view, wanted in (
        (result.auditor_search, expected.auditor_mentions),
        (result.going_concern_search, expected.concern_mentions),
    ):
        assert tuple(mentioned(m) for m in view.mentions) == wanted
        for mention in view.mentions:
            number = mentioned(mention).oracle
            found = AUDITOR[number - 1] if number <= len(AUDITOR) else None
            reason = found.outcome if found else CONCERN[number - len(AUDITOR) - 1].outcome
            assert mention.reason == reason and verified(mention.quote, stem)


@pytest.mark.parametrize("stem", sorted(EXPECTED))
@DAYS
def test_the_alleviation_context_and_the_note(tmp_path: Path, stem: str, day: date) -> None:
    result, _ = call(tmp_path, stem, day)
    expected = expected_at(stem, day)
    (context,) = [k for k in result.context if k.kind == "going_concern_alleviated"]
    numbers = [n for n in expected.alleviated]
    dates = [rs.filed(stem, oracle(n)[1]) for n in numbers]
    inside = [d for d in dates if d >= result.window.first_day]
    assert (context.in_window, context.before_window) == (len(inside), len(dates) - len(inside))
    note = result.auditor_note
    if not expected.covers:
        assert note is None
        return
    assert note is not None and note.covers == expected.covers
    assert tuple((f.fact, f.value) for f in note.facts) == expected.facts


@pytest.mark.parametrize("stem", sorted(EXPECTED))
@DAYS
def test_the_requests_in_order_and_within_the_bound(tmp_path: Path, stem: str, day: date) -> None:
    _, requested = call(tmp_path, stem, day)
    pages = [url for url in warning_requests(stem, day) if "search-index" in url]
    start = requested.index(pages[0]) if pages else len(requested)
    wanted = warning_requests(stem, day, fetched=requested[:start])
    assert len(requested) == len(set(requested)) <= BOUND
    if not wanted:
        assert not any("search-index" in url and "auditor" in url for url in requested)
        return
    assert requested[start:] == wanted  # DDC's notice step fetched one of them first
