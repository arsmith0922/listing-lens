"""The flag for a registration an SEC order declared abandoned (D96), at the layer, on hand-built
records: one flag for each order found, dated and cited by its row, naming every registration it was
found for, oldest first; a staff action no search matched is never a flag; and a finding that does
not fit the record is refused."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

import pytest

from listinglens.core.errors import InputValidationError
from listinglens.domain.abandonment import Abandonment, AbandonmentStatus
from listinglens.domain.filing import FilingRef
from listinglens.domain.issuer import IssuerRecord
from listinglens.flags.build import red_flags
from listinglens.flags.models import RedFlags
from listinglens.issuer.build import build_issuer_structure
from tests.abandonment_stack import STAFF
from tests.routes_records import hand, row

D = date.fromisoformat
FIRST, SECOND = row(1, "S-1", "2019-03-01", "333-1"), row(2, "S-1", "2021-03-01", "333-2")
OLD, NEW = row(3, STAFF, "2020-06-01"), row(4, STAFF, "2025-06-01")
RECORD = hand(FIRST, SECOND, OLD, NEW)


def found(number: str, order: FilingRef) -> Abandonment:
    return Abandonment(
        file_number=number, status="abandoned", order=order, document="filename1.pdf"
    )


def nothing(number: str, status: AbandonmentStatus) -> Abandonment:
    return Abandonment(file_number=number, status=status, order=None, document=None)


def flags(
    findings: Sequence[Abandonment], cutoff: str = "2026-06-01", record: IssuerRecord = RECORD
) -> RedFlags:
    day = D(cutoff)
    facts = build_issuer_structure(record, day)
    return red_flags(record, facts, day, abandonments=findings)


def shown(result: RedFlags) -> list[tuple[str, tuple[str, ...], bool]]:
    """Each flag's order, the registrations it names, and whether the window counts it."""
    assert {flag.kind for flag in result.flags} <= {"registration_abandoned"}
    return [
        (flag.filing.accession_no.dashed, flag.file_numbers, result.counted(flag.on))
        for flag in result.flags
    ]


def test_each_order_is_a_high_flag_dated_and_cited_by_its_row() -> None:
    result = flags([found("333-2", NEW), found("333-1", OLD)])
    assert shown(result) == [
        (NEW.accession_no.dashed, ("333-2",), True),
        (OLD.accession_no.dashed, ("333-1",), False),
    ]
    flag = result.flags[0]
    assert (flag.severity, flag.on, flag.filing.form_type) == ("high", D("2025-06-01"), STAFF)
    assert (flag.item, flag.period, flag.report, flag.detail) == (None, None, None, None)


def test_one_order_for_two_registrations_is_one_flag_naming_both_oldest_first() -> None:
    result = flags([found("333-2", NEW), found("333-1", NEW)])
    assert shown(result) == [(NEW.accession_no.dashed, ("333-1", "333-2"), True)]


def test_a_staff_action_no_search_matched_is_never_a_flag() -> None:
    assert flags([]).flags == ()
    states: tuple[AbandonmentStatus, ...] = ("not_found", "unavailable", "limit_reached")
    for state in states:
        assert flags([nothing("333-2", state), nothing("333-1", state)]).flags == ()
    one = flags([nothing("333-2", "not_found"), found("333-1", OLD)])
    assert shown(one) == [(OLD.accession_no.dashed, ("333-1",), False)]


@pytest.mark.parametrize(
    ("findings", "cutoff"),
    [
        ([nothing("333-1", "not_found"), nothing("333-1", "not_found")], "2026-06-01"),
        ([found("333-1", FIRST)], "2026-06-01"),  # a statement, not a staff action
        ([found("333-1", row(9, STAFF, "2025-06-01"))], "2026-06-01"),  # not in the record
        ([found("333-1", row(4, STAFF, "2025-06-02"))], "2026-06-01"),  # its row on another day
        ([found("333-2", NEW)], "2025-05-31"),  # after the cutoff
    ],
    ids=["twice", "form", "stranger", "changed", "later"],
)
def test_a_finding_that_does_not_fit_the_record_is_refused(
    findings: list[Abandonment], cutoff: str
) -> None:
    with pytest.raises(InputValidationError) as refused:
        flags(findings, cutoff)
    assert refused.value.field == "abandonments"
