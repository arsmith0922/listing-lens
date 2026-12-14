"""Which documents are read for auditor changes and going-concern doubt (D87): the two queries,
typed here a second time and checked against the architect's count of 2026-12-13; whether each
search runs; one document per filing, by a fixed rank and never the search's order; the auditor
letter shown and never read; and the plans, newest first, the 6-Ks and the annual reports limited
apart, every annual form sharing one limit, and nothing after the cutoff."""

from __future__ import annotations

from datetime import date
from urllib.parse import urlencode

import pytest

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.search import FullTextHit
from listinglens.flags import notice_search
from listinglens.flags.warning_search import (
    ANNUAL_LIMIT,
    AUDITOR_LIMIT,
    SIX_K_LIMIT,
    WARNING_WINDOW,
    auditor_plan,
    auditor_query,
    auditor_search_needed,
    going_concern_plan,
    going_concern_query,
    going_concern_search_needed,
)
from listinglens.ingestion.endpoints import full_text_search_url
from tests.routes_records import hand, row
from tests.routes_support import HAND

AUDITOR_PHRASES = (
    "accounting principles or practices", "reportable event", "reportable events",
    "change of auditor", "change of auditors", "change in auditor", "change in auditors",
    "change in certifying accountant", "certifying accountant",
    "change of independent registered public accounting firm",
    "change in independent registered public accounting firm",
    "new independent registered public accounting firm", "declined to stand", "decline to stand",
    "we agree with the statements",
)  # fmt: skip
AUDITOR_QUERY = " OR ".join(f'"{phrase}"' for phrase in AUDITOR_PHRASES)
CONCERN_QUERY = '"substantial doubt" "going concern"'
CONCERN_FORMS = frozenset({"6-K", "10-K", "10-K405", "10KSB", "20-F"})
AGM = Cik.parse(1705402)
CUTOFF = date(2025, 6, 30)


def found(n: int, name: str, file_type: str, filed: str = "2025-01-01") -> FullTextHit:
    """A hit on the hand-built row n of 2025, or of another company when n is over 900."""
    prefix = "0009999999" if n > 900 else "0001234567"
    return FullTextHit(
        accession=AccessionNumber.parse(f"{prefix}-25-{n:06d}"),
        document_name=name,
        ciks=(HAND,),
        form="6-K",
        file_date=date.fromisoformat(filed),
        file_type=file_type,
        file_description=None,
    )


def test_the_auditor_query_asks_for_the_fifteen_phrases_in_the_company_s_6_ks() -> None:
    query = auditor_query(AGM)
    assert query.query == AUDITOR_QUERY and len(AUDITOR_QUERY) == 495  # the architect's count
    assert (query.forms, query.ciks, query.window) == (frozenset({"6-K"}), (AGM,), 300)
    assert (WARNING_WINDOW, AUDITOR_LIMIT, SIX_K_LIMIT, ANNUAL_LIMIT) == (300, 10, 6, 3)


def test_the_going_concern_query_asks_for_both_phrases_in_6_ks_and_annual_reports() -> None:
    query = going_concern_query(AGM)
    assert query.query == CONCERN_QUERY  # a space between the phrases: EFTS reads it as AND
    assert (query.forms, query.ciks, query.window) == (CONCERN_FORMS, (AGM,), 300)


@pytest.mark.parametrize(
    ("query", "wanted"),
    [
        (auditor_query(AGM), {"q": AUDITOR_QUERY, "forms": "6-K", "ciks": "0001705402"}),
        (
            going_concern_query(AGM),
            {"q": CONCERN_QUERY, "forms": "10-K,10-K405,10KSB,20-F,6-K", "ciks": "0001705402"},
        ),
    ],
)
def test_each_url_is_pinned_with_no_date_and_no_size(
    query: notice_search.NoticeQuery, wanted: dict[str, str]
) -> None:
    url = full_text_search_url(query.query, forms=query.forms, ciks=query.ciks)
    assert url == f"https://efts.sec.gov/LATEST/search-index?{urlencode(wanted)}"
    assert "dateRange" not in url and "size" not in url


def test_the_notice_search_is_untouched() -> None:
    query = notice_search.notice_query(AGM)
    assert (query.forms, query.window, notice_search.NOTICE_LIMIT) == (frozenset({"6-K"}), 300, 20)
    assert "auditor" not in query.query and "going concern" not in query.query


@pytest.mark.parametrize(
    ("forms", "auditor", "concern"),
    [
        (("20-F", "6-K"), True, True),
        (("10-K", "8-K"), False, True),  # a domestic filer: its 10-Ks only
        (("8-K", "10-Q"), False, False),
        (("20-F/A", "6-K/A", "10-K/A"), False, False),  # an amendment is never read
        (("40-F",), False, False),
        (("10KSB",), False, True),
        (("10-K405",), False, True),
    ],
)
def test_which_searches_a_record_needs_by_the_cutoff(
    forms: tuple[str, ...], auditor: bool, concern: bool
) -> None:
    record = hand(*(row(n, form, f"2025-01-0{n}") for n, form in enumerate(forms, 1)))
    assert auditor_search_needed(record, CUTOFF) is auditor
    assert going_concern_search_needed(record, CUTOFF) is concern
    late = hand(row(1, "6-K", "2025-07-01"), row(2, "20-F", "2025-07-01"))
    assert not auditor_search_needed(late, CUTOFF) and not going_concern_search_needed(late, CUTOFF)
    on_the_day = hand(row(1, "6-K", "2025-06-30"))
    assert auditor_search_needed(on_the_day, CUTOFF) and going_concern_search_needed(
        on_the_day, CUTOFF
    )


@pytest.mark.parametrize(
    ("types", "chosen", "decides"),
    [
        (("EX-99.1", "6-K"), "6-K", True),  # the cover first
        (("EX-99.2", "EX-99.1"), "EX-99.1", True),
        (("EX-99.10", "EX-99.2"), "EX-99.2", True),  # numbers compared as integers
        (("EX-10.4", "EX-99.1"), "EX-99.1", True),
        (("EX-10.4",), "EX-10.4", False),  # a contract is read and never decides
        (("EX-16.1", "6-K"), "6-K", True),  # the letter is never read
    ],
)
def test_one_auditor_document_per_filing_the_cover_then_a_press_release(
    types: tuple[str, ...], chosen: str, decides: bool
) -> None:
    record = hand(row(1, "6-K", "2025-01-01", doc="cover.htm"))
    hits = [found(1, f"d{n}.htm", kind) for n, kind in enumerate(types)]
    for order in (hits, hits[::-1]):  # never the search's order
        (read,) = auditor_plan(record, order, CUTOFF).to_read
        assert (read.file_type, read.decides) == (chosen, decides)


def test_the_auditor_letter_is_shown_and_a_filing_only_it_matched_reads_its_cover() -> None:
    record = hand(row(1, "6-K", "2025-01-01", doc="cover.htm"), row(2, "6-K", "2025-02-01"))
    hits = [
        found(1, "b.htm", "EX-16.1"),
        found(1, "a.htm", "EX-16.2"),
        found(2, "x.htm", "EX-99.1"),
        found(2, "letter.htm", "EX-16"),
    ]
    second, first = auditor_plan(record, hits, CUTOFF).to_read
    assert (first.document, first.file_type, first.decides, first.letter) == (
        "cover.htm",
        "6-K",
        True,
        "a.htm",
    )
    assert (second.document, second.letter) == ("x.htm", "letter.htm")
    record = hand(row(1, "6-K", "2025-01-01"))  # a row naming no document
    (read,) = auditor_plan(record, hits[:1], CUTOFF).to_read
    assert (read.document, read.letter) == (None, "b.htm")


@pytest.mark.parametrize(
    ("form", "types", "chosen"),
    [
        ("6-K", ("6-K", "EX-99.2"), "EX-99.2"),  # a 6-K's financial statements before its cover
        ("6-K", ("EX-10.1", "6-K"), "6-K"),
        ("20-F", ("EX-99.1", "20-F"), "20-F"),  # an annual report's main document first
        ("10-K", ("EX-13", "EX-99.1"), "EX-99.1"),
        ("10KSB", ("10KSB", "EX-99"), "10KSB"),
    ],
)
def test_one_going_concern_document_per_filing_and_every_one_may_decide(
    form: str, types: tuple[str, ...], chosen: str
) -> None:
    record = hand(row(1, form, "2025-01-01"))
    hits = [found(1, f"d{n}.htm", kind) for n, kind in enumerate(types)]
    for order in (hits, hits[::-1]):
        (read,) = going_concern_plan(record, order, CUTOFF).to_read
        assert (read.file_type, read.decides, read.letter) == (chosen, True, None)


def test_the_auditor_plan_reads_record_rows_newest_first_up_to_the_limit() -> None:
    record = hand(
        row(1, "6-K", "2025-01-10"),
        row(2, "6-K", "2025-03-10", accepted="2025-03-10T09:00:00+00:00"),
        row(3, "6-K", "2025-03-10", accepted="2025-03-10T21:00:00+00:00"),
        row(4, "6-K/A", "2025-04-10"),
        row(5, "6-K", "2025-09-10"),  # after the cutoff
    )
    hits = [found(n, f"c{n}.htm", "6-K") for n in range(1, 6)]
    hits += [found(901, "x.htm", "6-K", "2025-06-30"), found(902, "y.htm", "6-K", "2025-07-01")]
    plan = auditor_plan(record, hits, CUTOFF, limit=2)
    assert [read.filing.accession_no.dashed[-1] for read in plan.to_read] == ["3", "2"]
    assert [ref.accession_no.dashed[-1] for ref in plan.limit_reached] == ["1"]
    assert [a.dashed for a in plan.not_in_record] == ["0009999999-25-000901"]
    assert len(auditor_plan(record, hits, CUTOFF).to_read) == 3  # 6-K/A and the late one dropped


def test_the_going_concern_plan_limits_6_ks_and_annual_reports_apart() -> None:
    sixes = [row(n, "6-K", f"2025-01-{n:02d}") for n in range(1, 9)]
    annuals = [
        row(20 + n, form, f"2025-02-0{n}")
        for n, form in enumerate(("20-F", "10-K", "20-F", "10KSB", "10-K405"), 1)
    ]
    record = hand(*sixes, *annuals, row(40, "20-F/A", "2025-03-01"))
    hits = [
        found(int(ref.accession_no.dashed[-6:]), "d.htm", ref.form_type) for ref in record.filings
    ]
    plan = going_concern_plan(record, hits, CUTOFF)
    read = [(r.filing.form_type, r.filing.filed_date.isoformat()) for r in plan.to_read]
    assert read == [  # newest first together: three annual reports of any form, then six 6-Ks
        ("10-K405", "2025-02-05"), ("10KSB", "2025-02-04"), ("20-F", "2025-02-03"),
        *(("6-K", f"2025-01-{n:02d}") for n in range(8, 2, -1)),
    ]  # fmt: skip
    past = [(ref.form_type, ref.filed_date.day) for ref in plan.limit_reached]
    assert past == [("10-K", 2), ("20-F", 1), ("6-K", 2), ("6-K", 1)]
    plan = going_concern_plan(record, hits, CUTOFF, six_k_limit=0, annual_limit=1)
    assert [r.filing.form_type for r in plan.to_read] == ["10-K405"]
