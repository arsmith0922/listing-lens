"""A company's registrations other than its entry (D96), on the route layer alone: each with its own
statements, drafts, effectiveness, withdrawal and order, oldest first, the latest five, and how
many older ones are left out. Hand-built records, and the recorded companies that have more than
one registration, their rows read by hand from the records."""

from __future__ import annotations

import pytest

from listinglens.core.errors import InputValidationError
from listinglens.domain.abandonment import Abandonment
from listinglens.domain.issuer import IssuerRecord
from listinglens.routes.history import OTHER_LIMIT, History, other_registrations
from listinglens.routes.models_registration import CitedFiling, OtherRegistration
from tests.abandonment_stack import STAFF
from tests.conftest import RepositoryFactory
from tests.issuer_support import RECORDED, record_of
from tests.routes_records import D, hand, row, run_as_served
from tests.routes_support import cited

LATE, TODAY = D("2026-12-19"), "2026-10-31"


def numbers(history: History) -> list[str]:
    return [reg.file_number for reg in history.registrations]


def test_the_latest_five_are_kept_oldest_first_and_the_rest_are_counted() -> None:
    """Seven registrations, the last the entry: six others, so the oldest is left out."""
    rows = [row(n, "F-1", f"201{n}-03-01", f"333-{n}") for n in range(1, 8)]
    history = other_registrations(hand(*rows), LATE, None, "333-7")
    assert OTHER_LIMIT == 5
    assert (numbers(history), history.omitted) == (["333-2", "333-3", "333-4", "333-5", "333-6"], 1)
    whole = other_registrations(hand(*rows), LATE, None, None)  # a route that rests on none
    assert (numbers(whole), whole.omitted) == (["333-3", "333-4", "333-5", "333-6", "333-7"], 2)
    one = other_registrations(hand(rows[0]), LATE, None, "333-1")
    assert one == History((), 0)


def _record() -> IssuerRecord:
    """An effective merger registration with a draft of its own, a withdrawn offering, one the SEC
    declared abandoned, and the entry with a draft of its own. A shelf and an S-8 stand between."""
    return hand(
        row(1, "DRS", "2019-01-10", "377-1"),
        row(2, "F-4", "2019-03-01", "333-1"),
        row(3, "F-4/A", "2019-04-01", "333-1"),
        row(4, "EFFECT", "2019-05-01", "333-1", items="F-4,,2019-05-01 16:00:00"),
        row(5, "POS AM", "2019-09-01", "333-1"),
        row(6, "S-3", "2019-10-01", "333-90"),
        row(7, "S-8", "2019-11-01", "333-91"),
        row(8, "F-1", "2020-03-01", "333-2"),
        row(9, "RW", "2020-06-01", "333-2"),
        row(10, "F-1", "2021-03-01", "333-3"),
        row(11, "F-1/A", "2021-04-01", "333-3"),
        row(12, STAFF, "2022-03-01"),
        row(13, "DRS", "2023-01-10", "377-2"),
        row(14, "F-1", "2023-03-01", "333-4"),
    )


def _other(
    number: str, began: str, latest: str, statements: int, **ends: CitedFiling
) -> OtherRegistration:
    first = D("2019-01-10") if number == "333-1" else None
    return OtherRegistration(
        file_number=number,
        kind="merger" if number == "333-1" else "offering",
        began_on=D(began),
        latest_on=D(latest),
        statements=statements,
        drafts=0 if first is None else 1,
        first_draft=first,
        effective=ends.get("effective"),
        withdrawn=ends.get("withdrawn"),
        abandonment="abandoned" if "order" in ends else "not_needed",
        abandoned_by=ends.get("order"),
    )


def test_each_other_registration_shows_its_own_filings_and_how_it_stands() -> None:
    order = row(12, STAFF, "2022-03-01")
    found = Abandonment(
        file_number="333-3", status="abandoned", order=order, document="filename1.pdf"
    )
    effect = cited(4, "EFFECT", "2019-05-01")
    history = other_registrations(_record(), LATE, (found,), "333-4")
    assert history == History(
        (
            # The POS AM came after its effectiveness, so its latest statement is the F-4/A.
            _other("333-1", "2019-03-01", "2019-04-01", 2, effective=effect),
            _other("333-2", "2020-03-01", "2020-03-01", 1, withdrawn=cited(9, "RW", "2020-06-01")),
            _other("333-3", "2021-03-01", "2021-04-01", 2, order=cited(12, STAFF, "2022-03-01")),
        ),
        0,
    )


def test_only_filings_by_the_cutoff_count_and_findings_must_be_the_plans_own() -> None:
    history = other_registrations(_record(), D("2021-03-15"), None, "333-3")
    assert numbers(history) == ["333-1", "333-2"]
    early = other_registrations(_record(), D("2020-05-31"), None, "333-1")
    assert early.registrations == (_other("333-2", "2020-03-01", "2020-03-01", 1),)
    with pytest.raises(InputValidationError):  # the plan names 333-3, so an empty tuple is refused
        other_registrations(_record(), LATE, (), "333-4")


# By hand from the records' rows on 2026-10-31: the entry, then each other registration's number,
# first and latest statement, statements, drafts, EFFECT and RW. No recorded company here has an RW.
Told = tuple[str, str, str, int, int, str | None]
OTHERS: dict[str, tuple[str | None, list[Told]]] = {
    "agmh": (
        "333-218020",
        [
            ("333-282420", "2024-09-30", "2025-02-21", 5, 0, "2025-02-28"),
            ("333-290977", "2025-10-20", "2025-12-16", 3, 0, "2025-12-17"),
            ("333-293029", "2026-01-29", "2026-01-29", 1, 0, "2026-02-13"),
        ],
    ),
    "lotus": (
        "333-275001",
        [
            ("333-279108", "2024-05-03", "2024-05-03", 1, 1, "2024-05-23"),
            ("333-282217", "2024-09-19", "2024-09-19", 1, 0, "2024-09-30"),
        ],
    ),
    "lucid": (
        "333-239856",
        [
            ("333-254543", "2021-03-22", "2021-06-14", 3, 0, "2021-06-24"),
            ("333-258348", "2021-08-02", "2021-08-20", 2, 0, "2021-08-24"),
        ],
    ),
    "puda": (  # a reverse merger rests on no registration, so every one is listed
        None,
        [
            ("333-85306", "2002-04-01", "2003-04-01", 7, 0, None),
            ("333-130380", "2005-12-16", "2008-03-14", 11, 0, "2008-03-31"),
        ],
    ),
    "luckin": (
        "333-230977",
        [("333-235836", "2020-01-07", "2020-01-07", 1, 1, "2020-01-09")],
    ),
}


@pytest.mark.parametrize("stem", sorted(RECORDED))
def test_the_recorded_companies_other_registrations(
    repository_factory: RepositoryFactory, stem: str
) -> None:
    entry, expected = OTHERS.get(stem, (None, []))
    found = run_as_served(repository_factory, stem, TODAY).registration
    number = None if found is None else found.file_number
    assert stem not in OTHERS or number == entry
    history = other_registrations(record_of(repository_factory, stem), D(TODAY), (), number)
    told = [
        (
            reg.file_number,
            reg.began_on.isoformat(),
            reg.latest_on.isoformat(),
            reg.statements,
            reg.drafts,
            None if reg.effective is None else reg.effective.filed_date.isoformat(),
        )
        for reg in history.registrations
    ]
    assert (told, history.omitted) == (expected, 0)
    assert all(reg.withdrawn is None for reg in history.registrations)
    assert {reg.abandonment for reg in history.registrations} <= {"not_needed"}
