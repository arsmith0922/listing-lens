"""Which registrations are searched for an SEC order declaring them abandoned, what the search
asks, and what a hit shows (D96), on hand-built records and hits and on Jingrui Wang Pu's recorded
record. A registration is searched only when it neither took effect nor was withdrawn and an SEC
STAFF ACTION filing follows its latest statement by the cutoff, newest first and at most three. A
hit counts only as one of those filings. Every expected value is written by hand from the rows."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from listinglens.core.errors import InputValidationError
from listinglens.domain.abandonment import Abandonment, AbandonmentStatus
from listinglens.domain.company import CompanyRef, ResolvedCompany
from listinglens.domain.filing import FilingRef
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.search import FullTextHit
from listinglens.ingestion.endpoints import full_text_search_url
from listinglens.routes.abandonment import (
    AbandonmentCheck,
    AbandonmentPlan,
    abandonment_found,
    abandonment_query,
    abandonment_to_check,
)
from tests.conftest import RepositoryFactory
from tests.issuer_support import RECORDED, record_of
from tests.reading_stack import record_routes
from tests.routes_records import D, hand, row
from tests.routes_support import HAND

SEC = "SEC STAFF ACTION"
LATE = "2026-12-19"
NO_CHECK = AbandonmentPlan((), ())
JINGRUI = Cik.parse(1998284)
ORDER = "9999999997-26-001188"
F1 = row(1, "F-1", "2025-03-18", "333-1")
F1A = row(2, "F-1/A", "2025-08-15", "333-1")
EFFECT = "F-1,,2025-09-01 16:00:00"


def checked(*filings: FilingRef, cutoff: str = LATE) -> list[tuple[str, int, list[int]]]:
    """Each registration to search: its number, its latest statement and its window's rows, each
    row by the n it was built with."""
    plan = abandonment_to_check(hand(*filings), D(cutoff))
    assert plan.limit_reached == ()
    return [(c.file_number, _n(c.latest), [_n(r) for r in c.staff_actions]) for c in plan.to_search]


def _n(ref: FilingRef) -> int:
    return int(ref.accession_no.dashed[-6:])


def hit(accession: str, name: str = "filename1.pdf") -> FullTextHit:
    """A hit as EFTS gives an order's: its own document, typed ORDER and with no description."""
    return FullTextHit(
        accession=AccessionNumber.parse(accession),
        document_name=name,
        ciks=(HAND,),
        form=SEC,
        file_date=D("2026-07-10"),
        file_type="ORDER",
        file_description=None,
    )


def test_a_company_with_no_staff_action_is_never_searched() -> None:
    record = hand(F1, F1A, row(3, "CORRESP", "2026-07-10"), row(4, "F-1", "2026-09-08", "333-2"))
    assert abandonment_to_check(record, D(LATE)) == NO_CHECK


@pytest.mark.parametrize(
    "filings",
    [
        pytest.param((F1, row(3, SEC, "2025-06-01"), F1A), id="before the latest statement"),
        pytest.param((F1, F1A, row(3, SEC, "2025-08-15")), id="on the latest statement's day"),
        pytest.param((F1, F1A, row(3, SEC, "2026-12-20")), id="after the cutoff"),
        pytest.param(
            (F1, F1A, row(3, "EFFECT", "2025-09-02", "333-1", EFFECT), row(4, SEC, "2026-07-10")),
            id="effective",
        ),
        pytest.param(
            (F1, F1A, row(3, "RW", "2025-10-01", "333-1"), row(4, SEC, "2026-07-10")),
            id="withdrawn",
        ),
        pytest.param((row(3, SEC, "2026-07-10"),), id="no registration"),
    ],
)
def test_a_registration_with_nothing_to_find_is_not_searched(
    filings: tuple[FilingRef, ...],
) -> None:
    assert abandonment_to_check(hand(*filings), D(LATE)) == NO_CHECK


def test_a_staff_action_after_the_latest_statement_makes_the_search_needed() -> None:
    """From the day after the statement to the cutoff's own day, oldest first, with the statement
    that opens the window. A merger registration is searched as an offering is, and another
    registration's RW withdraws only its own."""
    assert checked(F1, F1A, row(3, SEC, "2025-08-16")) == [("333-1", 2, [3])]
    assert checked(F1, F1A, row(3, SEC, LATE)) == [("333-1", 2, [3])]
    two = (row(5, SEC, "2026-07-10"), row(4, SEC, "2026-01-05"))
    assert checked(F1, F1A, row(3, SEC, "2025-05-01"), *two) == [("333-1", 2, [4, 5])]
    merger = (row(1, "F-4", "2025-01-02", "333-7"), row(2, "RW", "2025-02-02", "333-8"))
    assert checked(*merger, row(3, SEC, "2026-07-10")) == [("333-7", 1, [3])]


def test_a_filing_after_the_cutoff_never_opens_or_moves_a_window() -> None:
    """The record is cut at the cutoff first: before an amendment, an EFFECT or an RW is filed,
    the search is needed as if it did not exist, and from its day it is not."""
    order = row(3, SEC, "2026-07-10")
    for later in (
        row(4, "F-1/A", "2026-08-01", "333-1"),
        row(4, "EFFECT", "2026-08-01", "333-1", EFFECT),
        row(4, "RW", "2026-08-01", "333-1"),
    ):
        assert checked(F1, F1A, order, later, cutoff="2026-07-09") == []
        assert checked(F1, F1A, order, later, cutoff="2026-07-10") == [("333-1", 2, [3])]
        assert checked(F1, F1A, order, later, cutoff="2026-07-31") == [("333-1", 2, [3])]
        assert checked(F1, F1A, order, later, cutoff="2026-08-01") == [], later.form_type


def test_the_newest_three_are_searched_and_the_fourth_is_past_the_limit() -> None:
    """Newest by first statement, so 333-1 stays the oldest though its amendment is the latest
    statement of all."""
    four = [row(n, "F-1", f"2025-0{n}-10", f"333-{n}") for n in (1, 2, 3, 4)]
    amended = row(5, "F-1/A", "2025-06-10", "333-1")
    plan = abandonment_to_check(hand(*four, amended, row(6, SEC, "2026-07-10")), D(LATE))
    assert [c.file_number for c in plan.to_search] == ["333-4", "333-3", "333-2"]
    assert [c.file_number for c in plan.limit_reached] == ["333-1"]
    assert [_n(c.latest) for c in (*plan.to_search, *plan.limit_reached)] == [4, 3, 2, 5]
    three = abandonment_to_check(hand(*four[1:], row(6, SEC, "2026-07-10")), D(LATE))
    assert [c.file_number for c in three.to_search] == ["333-4", "333-3", "333-2"]
    assert three.limit_reached == ()


@pytest.mark.parametrize(
    ("file_number", "text"),
    [
        ("333-285871", '"declared abandoned" "333-285871"'),
        ("333-298785", '"declared abandoned" "333-298785"'),
        ("333-276319", '"declared abandoned" "333-276319"'),
    ],
)
def test_the_query_is_both_phrases_over_the_company_s_staff_actions(
    file_number: str, text: str
) -> None:
    query = abandonment_query(JINGRUI, file_number)
    assert query.query == text
    assert (query.forms, query.ciks, query.window) == (frozenset({SEC}), (JINGRUI,), 100)


def test_the_request_the_query_makes() -> None:
    query = abandonment_query(JINGRUI, "333-285871")
    assert full_text_search_url(query.query, forms=query.forms, ciks=query.ciks) == (
        "https://efts.sec.gov/LATEST/search-index?q=%22declared+abandoned%22+%22333-285871%22"
        "&forms=SEC+STAFF+ACTION&ciks=0001998284"
    )


# 333-1's window holds two staff actions, 4 and 5. Row 3 is before its latest statement.
WINDOW = AbandonmentCheck("333-1", F1A, (row(4, SEC, "2026-01-05"), row(5, SEC, "2026-07-10")))


def test_the_order_is_the_earliest_of_the_window_s_rows_a_hit_names() -> None:
    first, second = WINDOW.staff_actions
    one = abandonment_found(WINDOW, [hit("0001234567-26-000005", "order2.pdf")])
    assert (one.file_number, one.status, one.order, one.document) == (
        "333-1",
        "abandoned",
        second,
        "order2.pdf",
    )
    # Both matched, in EFTS's own order, and the earliest order in two documents.
    hits = [
        hit("0001234567-26-000005", "a.pdf"),
        hit("0001234567-26-000004", "z.pdf"),
        hit("0001234567-26-000004", "filename1.pdf"),
        hit("0009999999-26-000001", "0.pdf"),
    ]
    for given in (hits, hits[::-1]):
        both = abandonment_found(WINDOW, given)
        assert (both.status, both.order, both.document) == ("abandoned", first, "filename1.pdf")


@pytest.mark.parametrize(
    "hits",
    [
        pytest.param([], id="no hit"),
        pytest.param([hit("0009999999-26-000001")], id="another accession"),
        pytest.param([hit("0001234567-25-000003")], id="a staff action before the window"),
        pytest.param([hit("0001234567-26-000006")], id="a staff action after the cutoff"),
        pytest.param([hit("0001234567-25-000002")], id="the statement itself"),
    ],
)
def test_a_hit_that_is_not_one_of_the_window_s_rows_never_counts(hits: list[FullTextHit]) -> None:
    before, after = row(3, SEC, "2025-05-01"), row(6, SEC, "2026-12-20")
    record = hand(F1, before, F1A, *WINDOW.staff_actions, after)
    (check,) = abandonment_to_check(record, D(LATE)).to_search
    assert check == WINDOW
    found = abandonment_found(check, hits)
    assert (found.file_number, found.status) == ("333-1", "not_found")
    assert (found.order, found.document) == (None, None)


@pytest.mark.parametrize("status", ["not_found", "unavailable", "limit_reached"])
def test_only_an_abandoned_registration_has_an_order_and_a_document(
    status: AbandonmentStatus,
) -> None:
    order = WINDOW.staff_actions[0]
    bare = Abandonment(file_number="333-1", status=status, order=None, document=None)
    assert bare.status == status
    for given, name in ((order, None), (None, "filename1.pdf"), (order, "filename1.pdf")):
        with pytest.raises(InputValidationError):
            Abandonment(file_number="333-1", status=status, order=given, document=name)


def test_an_abandoned_registration_needs_both_and_the_finding_is_closed() -> None:
    order = WINDOW.staff_actions[0]
    whole = {"file_number": "333-1", "status": "abandoned", "order": order, "document": "a.pdf"}
    assert Abandonment.model_validate(whole).order == order
    for missing in ({"order": None}, {"document": None}, {"order": None, "document": None}):
        with pytest.raises(InputValidationError):
            Abandonment.model_validate(whole | missing)
    for refused in ({"status": "withdrawn"}, {"why": "Rule 479"}):
        with pytest.raises(ValidationError):
            Abandonment.model_validate(whole | refused)


@pytest.mark.parametrize(
    ("cutoff", "searched"),
    [
        ("2026-07-09", []),  # the day before the order
        ("2026-07-10", [("333-285871", "0001104659-25-079174", [ORDER])]),
        # Its second registration, 333-298785 (F-1 2026-09-08, F-1/A 2026-11-12), has no staff
        # action after it, so only the first is searched.
        ("2026-12-19", [("333-285871", "0001104659-25-079174", [ORDER])]),
    ],
)
def test_jingrui_wang_pu_s_first_registration_is_searched_from_the_order_s_day(
    repository_factory: RepositoryFactory,
    cutoff: str,
    searched: list[tuple[str, str, list[str]]],
) -> None:
    repository, _ = repository_factory(record_routes())
    company = ResolvedCompany(cik=JINGRUI, issuer_name="recorded", ref=CompanyRef(cik=JINGRUI))
    plan = abandonment_to_check(repository.issuer_record(company), D(cutoff))
    assert [
        (
            c.file_number,
            c.latest.accession_no.dashed,
            [r.accession_no.dashed for r in c.staff_actions],
        )
        for c in plan.to_search
    ] == searched
    assert plan.limit_reached == ()
    for check in plan.to_search:
        found = abandonment_found(check, [hit(ORDER)])
        assert found.order is not None and str(found.order.filed_date) == "2026-07-10"
        assert (found.status, found.document) == ("abandoned", "filename1.pdf")


@pytest.mark.parametrize("stem", sorted(RECORDED))
def test_no_other_recorded_company_is_searched(
    repository_factory: RepositoryFactory, stem: str
) -> None:
    """Luckin's record holds an SEC STAFF ACTION too (2022-01-28), and both of its registrations
    took effect."""
    record = record_of(repository_factory, stem)
    held = [r.accession_no.dashed for r in record.filings if r.form_type == SEC]
    assert held == (["9999999997-22-000270"] if stem == "luckin" else [])
    assert abandonment_to_check(record, D(LATE)) == NO_CHECK
