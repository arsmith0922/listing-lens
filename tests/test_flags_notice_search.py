"""Which 6-Ks are read for exchange notices (D84): the query, typed here a second time; whether a
company is searched at all; one document per filing, a press release before the cover; and the
plan, newest first up to the limit, every other hit never read. AGM Group's 22 matched filings are
written by hand from the live search of 2026-12-01 and checked against its recorded record."""

from __future__ import annotations

import json
from datetime import date
from urllib.parse import urlencode

import pytest

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.search import FullTextHit
from listinglens.flags.notice_search import (
    NOTICE_LIMIT,
    NOTICE_WINDOW,
    announces,
    chosen_document,
    notice_plan,
    notice_query,
    search_needed,
)
from listinglens.ingestion.endpoints import full_text_search_url
from listinglens.ingestion.payloads.search import SearchResponse
from listinglens.ingestion.search_hits import project_hits
from tests.conftest import EDGAR_FIXTURES_DIR, RepositoryFactory
from tests.issuer_support import record_of
from tests.routes_records import hand, row
from tests.routes_support import HAND

PHRASES = (
    "minimum bid price", "Listing Qualifications", "Market Value of Publicly Held Shares",
    "Staff Determination", "delisting determination", "Hearings Panel",
    "continued listing requirement", "continued listing standard", "continued listing standards",
    "regained compliance", "Section 802.01B", "Section 802.01C", "Section 802.01E", "Section 1003",
    "Section 1007", "Section 1009",
)  # fmt: skip
AGM = Cik.parse(1705402)


def found(
    accession: str, name: str, file_type: str, cik: Cik = HAND, filed: str = "2025-01-01"
) -> FullTextHit:
    return FullTextHit(
        accession=AccessionNumber.parse(accession),
        document_name=name,
        ciks=(cik,),
        form="6-K",
        file_date=date.fromisoformat(filed),
        file_type=file_type,
        file_description=None,
    )


def test_the_query_asks_for_the_sixteen_phrases_in_the_company_s_6_ks() -> None:
    query = notice_query(AGM)
    assert query.query == " OR ".join(f'"{phrase}"' for phrase in PHRASES)
    assert (query.forms, query.ciks, query.window) == (frozenset({"6-K"}), (AGM,), 300)
    assert (NOTICE_WINDOW, NOTICE_LIMIT) == (300, 20)


def test_the_url_the_query_makes_is_pinned_with_no_date_and_no_size() -> None:
    query = notice_query(AGM)
    url = full_text_search_url(query.query, forms=query.forms, ciks=query.ciks)
    wanted = {"q": " OR ".join(f'"{p}"' for p in PHRASES), "forms": "6-K", "ciks": "0001705402"}
    assert url == f"https://efts.sec.gov/LATEST/search-index?{urlencode(wanted)}"
    assert "dateRange" not in url and "size" not in url


@pytest.mark.parametrize(
    ("forms", "wanted"),
    [
        (("20-F", "6-K"), True),
        (("10-K", "8-K", "10-Q"), False),  # a domestic filer is never searched
        (("20-F", "6-K/A"), False),  # an amendment is not a 6-K
    ],
)
def test_only_a_record_holding_a_6_k_by_the_cutoff_is_searched(
    forms: tuple[str, ...], wanted: bool
) -> None:
    record = hand(*(row(n, form, "2025-01-0" + str(n)) for n, form in enumerate(forms, 1)))
    assert search_needed(record, date(2025, 6, 30)) is wanted
    assert search_needed(hand(row(1, "6-K", "2025-07-01")), date(2025, 6, 30)) is False
    assert search_needed(hand(row(1, "6-K", "2025-06-30")), date(2025, 6, 30)) is True


A = "0001234567-25-000001"


@pytest.mark.parametrize(
    ("types", "chosen"),
    [
        (("6-K", "EX-99.1"), "EX-99.1"),  # Lotus's shape: its cover only lists the exhibit
        (("EX-99.2", "6-K", "EX-99.1"), "EX-99.1"),
        (("EX-99.1", "EX-99"), "EX-99"),
        (("EX-10.1", "6-K"), "6-K"),
        (("EX-10.2",), "EX-10.2"),
        (("EX-99.1A", "EX-10.1"), "EX-99.1A"),  # any EX-99 exhibit is a press release
        (("EX-99.10", "EX-99.2"), "EX-99.2"),  # numbers compared as integers, part by part
        (("EX-10.1", "EX-4.1"), "EX-4.1"),
    ],
)
def test_one_document_per_filing_a_press_release_then_the_cover_then_another(
    types: tuple[str, ...], chosen: str
) -> None:
    hits = [found(A, f"d{n}.htm", kind) for n, kind in enumerate(types)]
    assert chosen_document(hits).file_type == chosen
    assert chosen_document(hits[::-1]).file_type == chosen  # never the search's order


def test_a_tie_of_type_is_broken_by_the_document_name() -> None:
    hits = [found(A, "b.htm", "EX-99.1"), found(A, "a.htm", "EX-99.1")]
    assert chosen_document(hits).document_name == chosen_document(hits[::-1]).document_name
    assert chosen_document(hits).document_name == "a.htm"


def test_only_a_press_release_or_the_cover_can_announce() -> None:
    kinds = ("EX-99", "EX-99.1", "EX-99.1A", "6-K")
    assert all(announces(found(A, "d.htm", kind)) for kind in kinds)
    for kind in ("EX-10.2", "EX-4.1", "EX-1", "EX-990"):
        assert announces(found(A, "d.htm", kind)) is False, kind


def test_the_recorded_agm_search_chooses_the_ex_4_1_whatever_the_order() -> None:
    """AGM Group's 2025-09-23 filing matched two contracts, EX-4.1 and EX-10.1, in that order in
    the recorded search of 2026-12-02; EX-4.1 is chosen in either order and never announces."""
    raw = json.loads((EDGAR_FIXTURES_DIR / "efts_notices_agmh.json").read_bytes())
    hits = project_hits(SearchResponse.parse(raw, "https://x/efts").hits.hits, "https://x/efts")
    tied = [h for h in hits if h.accession.dashed == "0001185185-25-001265"]
    assert sorted((h.file_type, h.document_name) for h in tied) == [
        ("EX-10.1", "agmhex10-1.htm"),
        ("EX-4.1", "agmhex4-1.htm"),
    ]
    assert chosen_document(tied).document_name == "agmhex4-1.htm"
    assert chosen_document(tied[::-1]).document_name == "agmhex4-1.htm"
    assert not announces(chosen_document(tied))


def test_the_plan_reads_record_rows_newest_first_up_to_the_limit() -> None:
    record = hand(
        row(1, "6-K", "2025-01-10"),
        row(2, "6-K", "2025-03-10", "2025-03-10T09:00:00+00:00"),
        row(3, "6-K", "2025-03-10", "2025-03-10T21:00:00+00:00"),
        row(4, "6-K/A", "2025-04-10"),
        row(5, "6-K", "2025-09-10"),  # after the cutoff
    )
    hits = [
        found("0001234567-25-000001", "c1.htm", "6-K"),
        found("0001234567-25-000002", "x2.htm", "EX-99.1"),
        found("0001234567-25-000003", "c3.htm", "6-K"),
        found("0001234567-25-000003", "x3.htm", "EX-99.1"),
        found("0001234567-25-000004", "a4.htm", "6-K/A"),  # held, never read: dropped
        found("0009999999-25-000001", "other.htm", "6-K", filed="2025-06-30"),  # not held
        found("0009999999-25-000002", "late.htm", "6-K", filed="2025-07-01"),  # not held, later
        found("0001234567-25-000005", "c5.htm", "6-K", filed="2025-09-10"),  # held, later
    ]
    plan = notice_plan(record, hits, date(2025, 6, 30), limit=2)
    assert [(r.filing.accession_no.dashed, r.document.document_name) for r in plan.to_read] == [
        ("0001234567-25-000003", "x3.htm"),
        ("0001234567-25-000002", "x2.htm"),
    ]
    assert [ref.accession_no.dashed for ref in plan.limit_reached] == ["0001234567-25-000001"]
    assert [a.dashed for a in plan.not_in_record] == ["0009999999-25-000001"]


# AGM Group's 22 filings the 16 phrases match, newest first (live, 2026-12-01): the accession,
# its filing date, and its matched documents with their types. The EX-4.1 of 2025-09-23 is from
# the recorded search of 2026-12-02, which matched it beside the EX-10.1.
AGM_MATCHES = (
    ("0001185185-26-004716", "2026-10-13",
     (("agmhex99-1.htm", "EX-99.1"), ("agmh6k101226.htm", "6-K"))),
    ("0001185185-26-003430", "2026-08-12",
     (("agmhex99-1.htm", "EX-99.1"), ("agmh6k081126.htm", "6-K"))),
    ("0001185185-26-002113", "2026-05-26", (("agmh6k052626.htm", "6-K"),)),
    ("0001185185-25-001432", "2025-10-14",
     (("agmhex99-1.htm", "EX-99.1"), ("agmh6k101325.htm", "6-K"))),
    ("0001185185-25-001265", "2025-09-23",
     (("agmhex4-1.htm", "EX-4.1"), ("agmhex10-1.htm", "EX-10.1"))),
    ("0001213900-25-056256", "2025-06-20", (("ea024633801ex99-1_agmgroup.htm", "EX-99.1"),)),
    ("0001213900-25-052376", "2025-06-09", (("ea024509101ex99-1_agmgroup.htm", "EX-99.1"),)),
    ("0001213900-25-043600", "2025-05-15", (("ea024214101ex99-1_agmgroup.htm", "EX-99.1"),)),
    ("0001213900-25-029052", "2025-04-04", (("ea0236848-6k_agmgroup.htm", "6-K"),)),
    ("0001213900-25-025133", "2025-03-19", (("ea023494201ex99-1_agmgroup.htm", "EX-99.1"),)),
    ("0001213900-24-079913", "2024-09-18", (("ea021488901-6k_agmgroup.htm", "6-K"),)),
    ("0001213900-24-063028", "2024-07-19", (("ea0209727-6k_agmgroup.htm", "6-K"),)),
    ("0001213900-24-054798", "2024-06-21", (("ea020822201-6k_agmgroup.htm", "6-K"),)),
    ("0001213900-24-046674", "2024-05-24", (("ea0206717-6k_agmgroup.htm", "6-K"),)),
    ("0001213900-23-087003", "2023-11-14", (("ea188275-f6k_agmgroup.htm", "6-K"),)),
    ("0001213900-23-064579", "2023-08-08", (("ea183059-6k_agmgrouphold.htm", "6-K"),)),
    ("0001213900-23-041607", "2023-05-19", (("ea178950-6k_agmgrouphold.htm", "6-K"),)),
    ("0001213900-21-064960", "2021-12-13", (("ea152136ex10-2_agmgrouphold.htm", "EX-10.2"),)),
    ("0001213900-20-018669", "2020-07-27", (("ea124368ex99-1_agmgroup.htm", "EX-99.1"),)),
    ("0001213900-20-008272", "2020-04-01", (("ea120210-6k_agmgroup.htm", "6-K"),)),
    ("0001213900-20-002696", "2020-02-05", (("f6k020520_agmgroup.htm", "6-K"),)),
    ("0001213900-18-016043", "2018-11-16", (("f6k111618ex99-1_agmgroup.htm", "EX-99.1"),)),
)  # fmt: skip


def _agm_hits() -> list[FullTextHit]:
    """Every matched document, in a relevance order the plan must not keep: oldest first."""
    return [
        found(accession, name, kind, AGM, filed)
        for accession, filed, documents in reversed(AGM_MATCHES)
        for name, kind in documents
    ]


@pytest.mark.parametrize("cutoff", [date(2026, 11, 25), date(2026, 10, 31)])
def test_agm_group_reads_its_twenty_newest_filings_and_two_are_limit_reached(
    repository_factory: RepositoryFactory, cutoff: date
) -> None:
    plan = notice_plan(record_of(repository_factory, "agmh"), _agm_hits(), cutoff)
    newest = [(a, date.fromisoformat(d), docs[0][0]) for a, d, docs in AGM_MATCHES]
    shown = [
        (r.filing.accession_no.dashed, r.filing.filed_date, r.document.document_name)
        for r in plan.to_read
    ]
    assert shown == newest[:20]
    assert [(ref.accession_no.dashed, ref.filed_date) for ref in plan.limit_reached] == [
        (a, d) for a, d, _ in newest[20:]
    ]
    assert plan.not_in_record == ()
    contracts = [r.filing.accession_no.dashed for r in plan.to_read if not r.announces]
    assert contracts == ["0001185185-25-001265", "0001213900-21-064960"]


def test_agm_group_at_a_cutoff_in_2020_reads_only_what_its_record_showed_then(
    repository_factory: RepositoryFactory,
) -> None:
    plan = notice_plan(record_of(repository_factory, "agmh"), _agm_hits(), date(2020, 6, 30))
    assert [r.filing.accession_no.dashed for r in plan.to_read] == [
        "0001213900-20-008272",
        "0001213900-20-002696",
        "0001213900-18-016043",
    ]
    assert (plan.limit_reached, plan.not_in_record) == ((), ())  # nothing later is shown


def test_a_hit_the_record_does_not_hold_is_listed_only_up_to_the_cutoff() -> None:
    record = hand(row(1, "6-K", "2025-01-10"))
    hits = [
        found("0009999999-25-000001", "x.htm", "6-K", filed="2025-06-30"),
        found("0009999999-25-000002", "y.htm", "6-K", filed="2025-07-01"),
    ]
    plan = notice_plan(record, hits, date(2025, 6, 30))
    assert [a.dashed for a in plan.not_in_record] == ["0009999999-25-000001"]
    assert notice_plan(record, hits, date(2025, 7, 1)).not_in_record == tuple(
        h.accession for h in hits
    )


def test_a_6_k_filed_on_the_cutoff_day_is_read(repository_factory: RepositoryFactory) -> None:
    """The cutoff is inclusive: AGM Group's 6-K of 2020-04-01 is read as of that day."""
    plan = notice_plan(record_of(repository_factory, "agmh"), _agm_hits(), date(2020, 4, 1))
    assert [r.filing.accession_no.dashed for r in plan.to_read] == [
        "0001213900-20-008272",
        "0001213900-20-002696",
        "0001213900-18-016043",
    ]
