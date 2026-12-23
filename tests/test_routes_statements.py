"""The statements an entry filed before its latest, and the one rule for a filing's typed file
(D97). The rows are written by hand but for Fitness Fanatics', whose record holds two registrations.
"""

from __future__ import annotations

import pytest

from listinglens.domain.filing import FilingRef, ListedDocument
from listinglens.issuer.build import build_issuer_structure
from listinglens.routes.classify import classify_route
from listinglens.routes.document import typed_file
from listinglens.routes.statements import earlier_statements
from tests.conftest import RepositoryFactory
from tests.routes_records import D, classify, hand, row
from tests.routes_support import cited
from tests.statement_stack import FITNESS, statement_routes

Told = list[tuple[str, str, str | None]]  # each statement's accession, form and named file


def earlier(cutoff: str, *rows: FilingRef) -> Told:
    record = hand(*rows)
    found = earlier_statements(record, classify(record, cutoff))
    assert all(statement.role == "registration_statement" for statement in found)
    return [(s.filing.accession_no.dashed, s.filing.form_type, s.primary_document) for s in found]


ROWS = (
    row(1, "F-1", "2026-01-05", "333-1", doc="s1.htm"),
    row(2, "F-1/A", "2026-02-05", "333-1", doc="s2.htm"),
    row(3, "F-1/A", "2026-03-05", "333-1"),
    row(4, "F-1/A", "2026-04-06", "333-1", doc="s4.htm"),
    row(5, "F-1/A", "2026-05-05", "333-1", doc="s5.htm"),
)
FIRST = ("0001234567-26-000001", "F-1", "s1.htm")
SECOND = ("0001234567-26-000002", "F-1/A", "s2.htm")
THIRD = ("0001234567-26-000003", "F-1/A", None)
FOURTH = ("0001234567-26-000004", "F-1/A", "s4.htm")


@pytest.mark.parametrize(
    ("cutoff", "expected"),
    [
        ("2026-01-31", []),
        ("2026-04-05", [SECOND, FIRST]),
        ("2026-05-05", [FOURTH, THIRD, SECOND]),
    ],
    ids=["the_first_has_none", "newest_first_by_the_cutoff", "at_most_three"],
)
def test_an_entry_s_earlier_statements_are_newest_first_and_at_most_three(
    cutoff: str, expected: Told
) -> None:
    assert earlier(cutoff, *ROWS) == expected


def test_once_effective_only_the_statements_up_to_that_day_are_there() -> None:
    effect = row(6, "EFFECT", "2026-03-10", "333-1", items="F-1,,2026-03-10 16:00:00")
    late = row(7, "POS AM", "2026-03-20", "333-1", doc="pos.htm")
    assert earlier("2026-06-30", *ROWS, effect, late) == [SECOND, FIRST]


def test_another_registration_s_statements_are_never_there() -> None:
    old = (
        row(8, "F-1", "2025-01-06", "333-9", doc="o1.htm"),
        row(9, "F-1/A", "2025-02-06", "333-9", doc="o2.htm"),
        row(10, "RW", "2025-03-06", "333-9"),
    )
    assert earlier("2026-02-28", *old, *ROWS) == [FIRST]


def test_no_entry_has_none() -> None:
    assert earlier("2026-06-30", row(1, "10-K", "2016-03-30")) == []


def test_a_merger_registration_has_none() -> None:
    rows = (
        row(1, "F-4", "2026-01-05", "333-1", doc="f4.htm"),
        row(2, "F-4/A", "2026-02-05", "333-1", doc="f4a.htm"),
    )
    found = classify(hand(*rows), "2026-06-30")
    assert found.candidates is not None and found.candidates.why == "merger_partner_unknown"
    assert earlier("2026-06-30", *rows) == []


def test_fitness_fanatics_goes_back_through_its_second_registration_only(
    repository_factory: RepositoryFactory,
) -> None:
    repository, _ = repository_factory(statement_routes())
    record, day = repository.issuer_record(FITNESS), D("2026-12-19")
    result = classify_route(record, build_issuer_structure(record, day), day)
    assert result.candidates is not None and result.registration is not None
    assert result.registration.file_number == "333-298340"
    (latest,) = result.candidates.documents
    assert latest.filing.accession_no.dashed == "0001493152-26-053883"
    assert [s.filing.accession_no.dashed for s in earlier_statements(record, result)] == [
        "0001493152-26-049736",
        "0001493152-26-043668",
        "0001493152-26-038172",
    ]


F1 = cited(1, "F-1", "2026-01-05")


def listed(*kinds: str) -> list[ListedDocument]:
    return [
        ListedDocument(sequence=n, document_type=kind, filename=f"d{n}.htm", description=kind)
        for n, kind in enumerate(kinds, 1)
    ]


def test_the_typed_file_is_the_one_of_the_filing_s_own_form_wherever_it_stands() -> None:
    found = typed_file(F1, listed("EX-FILING FEES", "F-1", "EX-5.1"))
    assert isinstance(found, ListedDocument) and found.filename == "d2.htm"


def test_no_file_typed_as_the_form_is_no_main_document() -> None:
    assert typed_file(F1, listed("F-1/A", "EX-5.1")) == "no_main_document"


def test_two_files_typed_as_the_form_are_ambiguous_and_neither_is_taken() -> None:
    assert typed_file(F1, listed("F-1", "F-1")) == "main_document_ambiguous"
