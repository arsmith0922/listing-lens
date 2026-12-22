"""The route with abandonment findings (D96), on the route layer alone. The entry passes over a
registration the SEC declared abandoned as over a withdrawn one, and its stage is abandoned. When
the entry's own search did not read, a stage of in_registration is withheld and nothing else
changes. Findings are the plan's own or refused, and none given is a caller that made no search.
The reader never reads an abandoned entry. Hand-built records, and the two recorded companies with
the finding their recorded search page gives. Every expected value is written by hand."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final, get_args

import pytest

from listinglens.core.errors import InputValidationError
from listinglens.domain.abandonment import Abandonment, AbandonmentStatus
from listinglens.domain.company import CompanyRef, ResolvedCompany
from listinglens.domain.filing import FilingRef
from listinglens.domain.identifiers import Cik
from listinglens.domain.issuer import IssuerRecord
from listinglens.issuer.build import build_issuer_structure
from listinglens.routes.abandonment import abandonment_to_check
from listinglens.routes.classify import classify_route
from listinglens.routes.document import NotRead, NotReadReason, document_to_read
from listinglens.routes.models import RouteResult
from listinglens.routes.spac import ipo_header_to_check
from tests.abandonment_stack import JINGRUI, LAFAYETTE, STAFF, lafayette_routes
from tests.conftest import RepositoryFactory
from tests.reading_stack import record_routes
from tests.routes_records import D, hand, row

LATE = "2026-12-19"
A, B = row(1, "F-1", "2023-01-10", "333-1"), row(2, "F-1", "2024-01-10", "333-2")
ORDER = row(3, STAFF, "2025-01-10")
Statuses = dict[str, AbandonmentStatus]
READ_REASONS = (
    "no_entry", "entry_withdrawn", "entry_abandoned", "not_settled", "route_not_read",
    "no_main_document", "main_document_ambiguous",
)  # fmt: skip
REG: Final = "in_registration"
GONE: Final = "abandoned"


def finding(number: str, status: AbandonmentStatus, order: FilingRef | None) -> Abandonment:
    held = order if status == "abandoned" else None
    name = None if held is None else "filename1.pdf"
    return Abandonment(file_number=number, status=status, order=held, document=name)


def findings(record: IssuerRecord, cutoff: str, statuses: Statuses) -> tuple[Abandonment, ...]:
    """A finding for each registration the plan names, in its order. A found order is the first of
    the registration's own staff actions."""
    plan = abandonment_to_check(record, D(cutoff))
    checks = (*plan.to_search, *plan.limit_reached)
    assert {check.file_number for check in checks} == set(statuses)
    return tuple(
        finding(check.file_number, statuses[check.file_number], check.staff_actions[0])
        for check in checks
    )


def routed(
    record: IssuerRecord, cutoff: str, found: Sequence[Abandonment] | None = None
) -> RouteResult:
    facts = build_issuer_structure(record, D(cutoff))
    return classify_route(record, facts, D(cutoff), abandonments=found)


def shown(result: RouteResult) -> tuple[str, str, str | None, list[str]]:
    """The entry's file number and abandonment, the stage and the stages."""
    entry = result.registration
    assert entry is not None
    stages: list[str] = [fact.stage for fact in result.stages]
    return entry.file_number, entry.abandonment, result.stage, stages


@pytest.mark.parametrize(
    ("statuses", "expected"),
    [
        # The older is still in progress, so it is the entry: the one case entry_of alone decides.
        ({"333-2": GONE, "333-1": "not_found"}, ("333-1", "not_found", REG, [REG])),
        ({"333-2": "not_found", "333-1": GONE}, ("333-2", "not_found", REG, [REG])),
        ({"333-2": GONE, "333-1": GONE}, ("333-2", GONE, GONE, [REG, GONE])),
        ({"333-2": "unavailable", "333-1": "not_found"}, ("333-2", "unavailable", None, [REG])),
        ({"333-2": "not_found", "333-1": "unavailable"}, ("333-2", "not_found", REG, [REG])),
        ({"333-2": GONE, "333-1": "unavailable"}, ("333-1", "unavailable", None, [REG])),
    ],
    ids=["newer", "older", "both", "newer_unread", "older_unread", "newer_and_older_unread"],
)
def test_the_entry_of_two_registrations_in_progress(
    statuses: Statuses, expected: tuple[str, str, str | None, list[str]]
) -> None:
    record = hand(A, B, ORDER)
    assert shown(routed(record, LATE)) == ("333-2", "not_needed", REG, [REG])
    assert shown(routed(record, LATE, findings(record, LATE, statuses))) == expected


def test_past_three_searches_the_entry_is_unread_and_its_stage_withheld() -> None:
    """Four registrations in progress, the three newest abandoned: the oldest was never searched.
    Searched oldest first, the newest would be the unread one and the oldest the entry."""
    rows = [row(n, "F-1", f"202{n}-02-01", f"333-{n}") for n in (1, 2, 3, 4)]
    record = hand(*rows, row(5, STAFF, "2025-02-01"))
    plan = abandonment_to_check(record, D(LATE))
    assert [check.file_number for check in plan.to_search] == ["333-4", "333-3", "333-2"]
    statuses: Statuses = {"333-4": GONE, "333-3": GONE, "333-2": GONE, "333-1": "limit_reached"}
    result = routed(record, LATE, findings(record, LATE, statuses))
    assert shown(result) == ("333-1", "limit_reached", None, [REG])


def test_a_form_15_after_an_unread_entry_is_the_furthest_stage_either_way() -> None:
    record = hand(A, row(2, STAFF, "2025-01-10"), row(3, "15-15D", "2025-03-01"))
    ends = {GONE: [REG, GONE, "deregistered"], "unavailable": [REG, "deregistered"]}
    for status, stages in ends.items():
        statuses: Statuses = {"333-1": GONE if status == GONE else "unavailable"}
        result = routed(record, LATE, findings(record, LATE, statuses))
        assert shown(result) == ("333-1", status, "deregistered", stages)


def test_a_merger_registration_ends_the_same_way() -> None:
    record = hand(row(1, "F-4", "2024-01-10", "333-9"), row(2, STAFF, "2025-01-10"))
    result = routed(record, LATE, findings(record, LATE, {"333-9": GONE}))
    assert shown(result) == ("333-9", GONE, GONE, [REG, GONE])
    assert [event.kind for event in result.events] == ["registration_filed", GONE]
    assert result.stages[-1].filings == (result.events[-1].filing,)


def test_findings_that_are_not_the_plans_own_are_refused() -> None:
    """One missing, one too many, the wrong order of two, a registration never searched, and an
    order that is no staff action of the registration's window."""
    record = hand(A, B, ORDER)
    newer, older = findings(record, LATE, {"333-2": "not_found", "333-1": "not_found"})
    other = finding("333-3", "not_found", None)
    stray = finding("333-2", GONE, row(9, STAFF, "2025-06-10"))
    for unfit in ((newer,), (newer, older, other), (older, newer), (newer, other), (stray, older)):
        with pytest.raises(InputValidationError) as refused:
            routed(record, LATE, unfit)
        assert refused.value.field == "abandonments"


def recorded(factory: RepositoryFactory, cik: int) -> IssuerRecord:
    repository, _ = factory({**record_routes(), **lafayette_routes()})
    known = Cik.parse(cik)
    return repository.issuer_record(
        ResolvedCompany(cik=known, issuer_name="recorded", ref=CompanyRef(cik=known))
    )


def test_an_empty_tuple_says_nothing_to_search_and_none_says_no_search(
    repository_factory: RepositoryFactory,
) -> None:
    """The plan names Jingrui Wang Pu's first registration, so an empty tuple is refused. None is
    a caller that made no search, and then nothing is known of any registration."""
    record = recorded(repository_factory, JINGRUI)
    with pytest.raises(InputValidationError):
        routed(record, LATE, ())
    with pytest.raises(InputValidationError):
        ipo_header_to_check(record, build_issuer_structure(record, D(LATE)), D(LATE), ())
    assert shown(routed(record, LATE, None)) == ("333-298785", "not_needed", REG, [REG])
    before = "2026-07-09"  # the plan names nothing, so an empty tuple is the step's own answer
    assert routed(record, before, ()) == routed(record, before, None)


@pytest.mark.parametrize(
    ("cik", "cutoff", "status", "expected", "reason"),
    [
        (JINGRUI, "2026-07-09", None, ("333-285871", "not_needed", REG, [REG]), "not_settled"),
        (JINGRUI, "2026-07-10", GONE, ("333-285871", GONE, GONE, [REG, GONE]), "entry_abandoned"),
        (JINGRUI, "2026-09-08", GONE, ("333-298785", "not_needed", REG, [REG]), "not_settled"),
        (JINGRUI, LATE, GONE, ("333-298785", "not_needed", REG, [REG]), "not_settled"),
        (JINGRUI, LATE, "unavailable", ("333-298785", "not_needed", REG, [REG]), "not_settled"),
        (LAFAYETTE, "2026-08-06", None, ("333-276319", "not_needed", REG, [REG]), "not_settled"),
        (LAFAYETTE, "2026-08-07", GONE, ("333-276319", GONE, GONE, [REG, GONE]), "entry_abandoned"),
        (LAFAYETTE, LATE, GONE, ("333-276319", GONE, GONE, [REG, GONE]), "entry_abandoned"),
        (LAFAYETTE, LATE, "unavailable", ("333-276319", "unavailable", None, [REG]), "not_settled"),
    ],
)
def test_the_two_recorded_companies_and_what_the_reader_is_told(
    repository_factory: RepositoryFactory,
    cik: int,
    cutoff: str,
    status: AbandonmentStatus | None,
    expected: tuple[str, str, str | None, list[str]],
    reason: str,
) -> None:
    record = recorded(repository_factory, cik)
    searched = "333-285871" if cik == JINGRUI else "333-276319"
    given = findings(record, cutoff, {} if status is None else {searched: status})
    result = routed(record, cutoff, given)
    assert shown(result) == expected
    choice = document_to_read(result)
    assert isinstance(choice, NotRead) and (choice.reason, choice.filing) == (reason, None)


def test_the_reasons_nothing_is_read_are_the_closed_seven() -> None:
    assert get_args(NotReadReason) == READ_REASONS


def test_the_findings_choose_the_entry_whose_header_is_asked_for() -> None:
    """A first registration in progress and declared abandoned, then a newer one that took effect,
    listed and was withdrawn, and a later 425. With no findings the first is the entry and its
    header would change nothing. With them the newer is, and its header can."""
    record = hand(
        row(1, "S-1", "2019-03-01", "333-1"),
        row(2, STAFF, "2020-01-10"),
        row(3, "S-1", "2020-07-01", "333-2"),
        row(4, "8-A12B", "2020-08-01", "001-1"),
        row(5, "CERT", "2020-08-02", "001-1"),
        row(6, "EFFECT", "2020-08-03", "333-2", items="S-1,,2020-08-03 16:00:00"),
        row(7, "RW", "2020-10-01", "333-2"),
        row(8, "425", "2021-02-01"),
        sic="3711",
    )
    facts = build_issuer_structure(record, D(LATE))
    named = ipo_header_to_check(record, facts, D(LATE), findings(record, LATE, {"333-1": GONE}))
    assert named is not None and named.accession_no.dashed == "0001234567-20-000003"
    for given in (None, findings(record, LATE, {"333-1": "not_found"})):
        assert ipo_header_to_check(record, facts, D(LATE), given) is None
