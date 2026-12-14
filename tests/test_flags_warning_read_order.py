"""The documents list_red_flags reads for auditor changes and going-concern doubt (D87 commit 3,
ruling 1), pure: every matched filing on or before the cutoff, newest first, with its documents in
the order they are read, each limit's group, and the EX-16 letter shown and never read. The
auditor search reads the cover and the press releases, and another exhibit only when it ranks
first; the going-concern search reads every matched document. The recorder's plans are pinned in
tests/test_flags_warning_search.py and are unchanged."""

from __future__ import annotations

from datetime import date

import pytest

from listinglens.flags.warning_search import (
    ANNUAL_LIMIT,
    AUDITOR_LIMIT,
    AUDITOR_LIMITS,
    GOING_CONCERN_LIMITS,
    SIX_K_LIMIT,
    Role,
    WarningDocument,
    auditor_filings,
    going_concern_filings,
)
from tests.routes_records import hand, row
from tests.test_flags_warning_search import found

CUTOFF = date(2025, 6, 30)


def test_each_limit_counts_documents_in_its_own_group() -> None:
    assert AUDITOR_LIMITS == {"6-K": AUDITOR_LIMIT} and AUDITOR_LIMIT == 10
    assert GOING_CONCERN_LIMITS == {"6-K": SIX_K_LIMIT, "annual": ANNUAL_LIMIT}
    assert (SIX_K_LIMIT, ANNUAL_LIMIT) == (6, 3)


@pytest.mark.parametrize(
    ("types", "read"),
    [
        (("EX-99.1", "6-K"), (("6-K", "cover"), ("EX-99.1", "release"))),  # the cover first
        (("EX-99.2", "EX-99.1"), (("EX-99.1", "release"), ("EX-99.2", "release"))),
        (("EX-99.10", "EX-99.2"), (("EX-99.2", "release"), ("EX-99.10", "release"))),
        (("EX-10.4", "EX-99.1"), (("EX-99.1", "release"),)),  # never read on to another exhibit
        (("EX-10.4", "6-K", "EX-99.1"), (("6-K", "cover"), ("EX-99.1", "release"))),
        (("EX-10.4",), (("EX-10.4", "other"),)),  # read alone, first-ranked, and never decides
        (("EX-10.4", "EX-10.1"), (("EX-10.1", "other"),)),
    ],
)
def test_the_auditor_search_reads_the_cover_then_each_press_release(
    types: tuple[str, ...], read: tuple[tuple[str, Role], ...]
) -> None:
    record = hand(row(1, "6-K", "2025-01-01", doc="cover.htm"))
    hits = [found(1, file_type, file_type) for file_type in types]
    filings, outside = auditor_filings(record, hits, CUTOFF)
    assert outside == () and len(filings) == 1
    assert filings[0].documents == tuple(WarningDocument(name, role) for name, role in read)
    assert (filings[0].group, filings[0].letter) == ("6-K", None)


def test_the_letter_is_shown_and_never_read() -> None:
    record = hand(row(1, "6-K", "2025-01-01", doc="cover.htm"))
    hits = [
        found(1, "b-ex16.htm", "EX-16.1"),
        found(1, "a-ex16.htm", "EX-16"),
        found(1, "c", "6-K"),
    ]
    (filing,), _ = auditor_filings(record, hits, CUTOFF)
    assert filing.documents == (WarningDocument("c", "cover"),)
    assert filing.letter == "a-ex16.htm"  # the first by name, whatever EFTS's order


def test_a_filing_only_its_letter_matched_reads_its_cover_or_nothing() -> None:
    record = hand(row(1, "6-K", "2025-01-01", doc="cover.htm"), row(2, "6-K", "2025-01-02"))
    hits = [found(1, "ex16.htm", "EX-16.1"), found(2, "ex16b.htm", "EX-16.1")]
    second, first = auditor_filings(record, hits, CUTOFF)[0]
    assert first.documents == (WarningDocument("cover.htm", "cover"),)
    assert second.documents == () and second.letter == "ex16b.htm"  # no cover named: none read


@pytest.mark.parametrize(
    ("form", "types", "read"),
    [
        ("6-K", ("6-K", "EX-99.1"), (("EX-99.1", "release"), ("6-K", "cover"))),
        ("6-K", ("EX-99.2", "EX-99.1"), (("EX-99.1", "release"), ("EX-99.2", "release"))),
        ("6-K", ("EX-10.4", "6-K"), (("6-K", "cover"), ("EX-10.4", "other"))),  # any may decide
        ("20-F", ("EX-15.1", "20-F"), (("20-F", "cover"), ("EX-15.1", "other"))),
        ("10-K", ("EX-99.1", "10-K"), (("10-K", "cover"), ("EX-99.1", "release"))),
    ],
)
def test_the_going_concern_search_reads_every_matched_document_in_rank_order(
    form: str, types: tuple[str, ...], read: tuple[tuple[str, Role], ...]
) -> None:
    record = hand(row(1, form, "2025-01-01"))
    hits = [found(1, file_type, file_type) for file_type in types]
    (filing,), _ = going_concern_filings(record, hits, CUTOFF)
    assert filing.documents == tuple(WarningDocument(name, role) for name, role in read)
    assert filing.group == ("6-K" if form == "6-K" else "annual") and filing.letter is None


def test_every_annual_form_shares_one_group_apart_from_the_6_ks() -> None:
    forms = ("20-F", "10-K", "10-K405", "10KSB", "6-K")
    record = hand(*(row(n, form, f"2025-01-0{n}") for n, form in enumerate(forms, 1)))
    hits = [found(n, f"d{n}.htm", form) for n, form in enumerate(forms, 1)]
    filings, _ = going_concern_filings(record, hits, CUTOFF)
    assert [f.group for f in filings] == ["6-K", "annual", "annual", "annual", "annual"]


def test_filings_are_newest_first_and_the_cutoff_and_the_record_decide_which() -> None:
    record = hand(
        row(1, "6-K", "2025-01-01"),
        row(2, "6-K", "2025-03-01"),
        row(3, "6-K", "2025-07-01"),  # after the cutoff: dropped unlisted
        row(4, "6-K/A", "2025-02-01"),  # another form: dropped unlisted
    )
    hits = [found(n, f"d{n}.htm", "6-K") for n in (1, 3, 2, 4)]
    hits += [found(901, "x.htm", "6-K", "2025-02-01"), found(902, "y.htm", "6-K", "2025-07-02")]
    for search in (auditor_filings, going_concern_filings):
        filings, outside = search(record, hits, CUTOFF)
        assert [f.filing.accession_no.dashed[-1] for f in filings] == ["2", "1"]
        assert [a.dashed for a in outside] == ["0009999999-25-000901"]  # one after the cutoff


def test_two_hits_on_one_document_read_it_once() -> None:
    record = hand(row(1, "6-K", "2025-01-01"))
    hits = [found(1, "a.htm", "EX-99.1"), found(1, "a.htm", "EX-99.1")]
    (filing,), _ = going_concern_filings(record, hits, CUTOFF)
    assert len(filing.documents) == len(set(filing.documents))
