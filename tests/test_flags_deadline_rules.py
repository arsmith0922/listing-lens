"""The missed annual-report deadline's rules (D82), on hand-built records: the most lenient
deadline the rules allow, never flagged early; a year checked only once its deadline is before the
cutoff; the side; a Form 15; and rule 6, a record that falls silent after a missed year: that year
is flagged and no later one is checked, until the company files again."""

from __future__ import annotations

from datetime import date

import pytest

from listinglens.domain.filing import FilingRef
from listinglens.flags.deadlines import Side, deadline
from tests.flags_rows import Dl, F, compact, dated, deadline_facts, hand_flags, kinds

D = date.fromisoformat
FY2020 = dated(1, "10-K", "2021-03-01", period="2020-12-31")
FY2021 = dated(2, "10-K", "2022-03-01", period="2021-12-31")
MISSED = "missed_annual_report"


@pytest.mark.parametrize(
    ("year_end", "side", "due"),
    [
        ("2022-12-31", "domestic_forms", "2023-04-29"),  # 90 days, then 15, then 14
        ("2022-12-31", "foreign_issuer_forms", "2023-05-29"),  # four months
        ("2011-12-15", "foreign_issuer_forms", "2012-05-14"),  # four months from here
        ("2011-12-14", "foreign_issuer_forms", "2012-07-13"),  # six before it
        ("2011-06-30", "foreign_issuer_forms", "2012-01-28"),
        ("2019-12-01", "domestic_forms", "2020-03-29"),  # base 2020-02-29: no relief
        ("2019-12-02", "domestic_forms", "2020-05-14"),  # base 2020-03-01: 45 days more
        ("2020-04-02", "domestic_forms", "2020-09-13"),  # base 2020-07-01: 45 days more
        ("2020-04-03", "domestic_forms", "2020-07-31"),  # base 2020-07-02: none
        ("2019-12-31", "foreign_issuer_forms", "2020-07-13"),  # base 2020-04-30: 45 days more
    ],
)
def test_the_deadline(year_end: str, side: Side, due: str) -> None:
    assert deadline(D(year_end), side) == D(due)


def test_a_report_filed_on_its_deadline_is_on_time_and_the_next_day_late() -> None:
    on_time = dated(3, "10-K", "2022-04-29", period="2021-12-31")
    assert hand_flags(FY2020, on_time, cutoff="2022-12-31").flags == ()
    late = dated(3, "10-K", "2022-04-30", period="2021-12-31")
    found = hand_flags(FY2020, late, cutoff="2022-12-31")
    cites, report = FY2020.accession_no.dashed, late.accession_no.dashed
    assert compact(found, in_window=True) == [
        F(MISSED, "2022-04-29", cites, None, "2021-12-31", report)
    ]


def test_a_year_is_checked_only_once_its_deadline_is_before_the_cutoff() -> None:
    """FY2021's deadline is 2022-04-29: on that day it is not yet checked."""
    on_the_day = hand_flags(FY2020, cutoff="2022-04-29")
    assert on_the_day.flags == ()
    assert deadline_facts(on_the_day).next == "2022-04-29"
    assert deadline_facts(on_the_day).checked == 0
    assert kinds(hand_flags(FY2020, cutoff="2022-04-30")) == [(MISSED, "2022-04-29")]


def test_the_covid_days_keep_a_report_on_time() -> None:
    """FY2019's 10-K, filed 2020-06-01: late by 2020-04-28 without the relief, on time by
    2020-06-12 with it."""
    found = hand_flags(
        dated(1, "10-K", "2019-03-01", period="2018-12-31"),
        dated(2, "10-K", "2020-06-01", period="2019-12-31"),
        cutoff="2020-12-31",
    )
    assert found.flags == ()
    assert deadline_facts(found).checked == 1


def test_a_company_that_filed_both_ways_gets_the_foreign_deadline() -> None:
    """Domestic at the cutoff with a 20-F before: FY2021's 10-K, filed 2022-05-15, is late by the
    10-K's deadline (2022-04-29) and on time by the 20-F's (2022-05-29)."""
    found = hand_flags(
        dated(1, "20-F", "2021-04-01", period="2020-12-31"),
        dated(2, "10-K", "2022-05-15", period="2021-12-31"),
        cutoff="2022-12-31",
    )
    assert found.flags == ()
    assert deadline_facts(found).side == "foreign_issuer_forms"


@pytest.mark.parametrize(
    ("filings", "status"),
    [
        ((dated(1, "UPLOAD", "2021-03-01"),), "no_deciding_filing"),
        ((FY2020, dated(2, "40-F", "2022-03-01", period="2021-12-31")), "forty_f_filer"),
        ((dated(1, "8-K", "2021-03-01", "8.01"),), "no_annual_report"),
    ],
)
def test_what_is_not_computed(filings: tuple[FilingRef, ...], status: str) -> None:
    assert deadline_facts(hand_flags(*filings, cutoff="2026-11-25")) == Dl(status)


def test_no_deadline_on_or_after_a_form_15_is_checked() -> None:
    """FY2022's deadline is 2023-04-29. A Form 15 that day stops before it; one the day after
    comes too late, and the year is missed, with an 8-K after it so the record is not silent."""
    on_the_day = hand_flags(FY2020, FY2021, dated(3, "15-12G", "2023-04-29"), cutoff="2026-11-25")
    assert on_the_day.flags == ()
    facts = deadline_facts(on_the_day)
    assert (facts.checked, facts.next, facts.stop) == (1, None, ("form_15", "0001234567-23-000003"))
    after = hand_flags(
        FY2020,
        FY2021,
        dated(3, "15-12G", "2023-04-30"),
        dated(4, "8-K", "2023-04-30", "8.01"),
        cutoff="2026-11-25",
    )
    assert kinds(after) == [(MISSED, "2023-04-29")]
    assert deadline_facts(after).stop == ("form_15", "0001234567-23-000003")


def test_a_record_silent_after_a_missed_year_flags_it_once() -> None:
    """FY2022 is missed and nothing of the company's own follows: others' filings about it (a
    Schedule 13D, a Form 144, a Form 4, an exchange's 25-NSE) do not count."""
    found = hand_flags(
        FY2020,
        FY2021,
        dated(3, "SC 13D", "2023-06-01"),
        dated(4, "144", "2023-07-01"),
        dated(5, "4", "2024-01-02"),
        dated(6, "25-NSE", "2024-02-01"),
        cutoff="2026-11-25",
    )
    assert kinds(found) == [(MISSED, "2023-04-29")]
    facts = deadline_facts(found)
    assert (facts.checked, facts.next) == (2, None)
    assert facts.stop == ("record_silent", FY2021.accession_no.dashed)


def test_a_company_that_keeps_filing_notices_is_flagged_every_year() -> None:
    notices = [
        dated(n, "NT 10-K", f"{year}-03-31", period=f"{year - 1}-12-31")
        for n, year in enumerate(range(2022, 2027), start=10)
    ]
    found = hand_flags(FY2020, *notices, dated(20, "NT 10-Q", "2026-05-15"), cutoff="2026-11-25")
    missed = [
        flag.period and flag.period.isoformat() for flag in found.flags if flag.kind == MISSED
    ]
    assert missed == ["2025-12-31", "2024-12-31", "2023-12-31", "2022-12-31", "2021-12-31"]
    facts = deadline_facts(found)
    assert (facts.checked, facts.next, facts.stop) == (5, "2027-04-29", None)


def test_a_company_that_resumes_filing_is_checked_again() -> None:
    """Silent after FY2021 until an 8-K of 2024-06-03: as of 2023-12-31 the walk stops at
    FY2021; as of 2026-11-25 the record is no longer silent there, and it stops at FY2024."""
    resumed = dated(3, "8-K", "2024-06-03", "8.01")
    before = hand_flags(FY2020, resumed, cutoff="2023-12-31")
    assert kinds(before) == [(MISSED, "2022-04-29")]
    assert deadline_facts(before).stop == ("record_silent", FY2020.accession_no.dashed)
    after = hand_flags(FY2020, resumed, cutoff="2026-11-25")
    assert kinds(after) == [
        (MISSED, "2025-04-29"),
        (MISSED, "2024-04-28"),
        (MISSED, "2023-04-29"),
        (MISSED, "2022-04-29"),
    ]
    assert deadline_facts(after).stop == ("record_silent", resumed.accession_no.dashed)
