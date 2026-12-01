"""The fiscal-year cycle behind the deadlines (D82), on hand-built records: taken from the periods
of the company's own annual and transition reports; the first report never checked; years checked
after its period, not its filing; a transition report or a changed year end starting a new cycle,
the change and the old cycle's later years not checked; a 52- or 53-week year; two reports for one
year; and a missed year citing the latest annual report for an earlier fiscal year."""

from __future__ import annotations

from tests.flags_rows import Dl, F, compact, dated, deadline_facts, hand_flags

MISSED = "missed_annual_report"
DOMESTIC, FOREIGN = "domestic_forms", "foreign_issuer_forms"


def test_the_first_annual_report_is_never_checked() -> None:
    first = dated(1, "10-K", "2022-01-03", period="2020-12-31")  # 9 months after its deadline
    second = dated(2, "10-K", "2022-03-01", period="2021-12-31")
    found = hand_flags(first, second, cutoff="2022-12-31")
    assert found.flags == ()
    assert deadline_facts(found) == Dl(
        "computed",
        DOMESTIC,
        "12-31",
        first.accession_no.dashed,
        second.accession_no.dashed,
        (),
        1,
        "2023-04-29",
    )


def test_years_are_checked_after_the_first_report_s_period_not_its_filing() -> None:
    """As Luckin's: its first 20-F (FY2019) came after FY2020's deadline, so FY2020's late 20-F
    is missed, citing FY2019's."""
    first = dated(1, "20-F", "2021-06-30", period="2019-12-31")
    late = dated(2, "20-F", "2021-09-21", period="2020-12-31")
    found = hand_flags(first, late, cutoff="2021-12-31")
    assert compact(found, in_window=True) == [
        F(
            MISSED,
            "2021-05-29",
            first.accession_no.dashed,
            None,
            "2020-12-31",
            late.accession_no.dashed,
        )
    ]


def test_a_transition_report_starts_a_new_cycle() -> None:
    """12-31, then a 10-KT to 2020-06-30, then 06-30: the 10-KT and the old cycle's 2020-12-31
    are not checked; the new cycle's FY2021 is on time and FY2022 late."""
    transition = dated(2, "10-KT", "2020-09-01", period="2020-06-30")
    late = dated(4, "10-K", "2022-12-01", period="2022-06-30")
    found = hand_flags(
        dated(1, "10-K", "2020-03-01", period="2019-12-31"),
        transition,
        dated(3, "10-K", "2021-08-15", period="2021-06-30"),
        late,
        cutoff="2023-01-31",
    )
    assert [(f.on.isoformat(), f.period and f.period.isoformat()) for f in found.flags] == [
        ("2022-10-27", "2022-06-30")
    ]
    facts = deadline_facts(found)
    assert (facts.year_end, facts.changes, facts.checked, facts.next) == (
        "06-30",
        (transition.accession_no.dashed,),
        2,
        "2023-10-27",
    )


def test_a_changed_year_end_starts_a_new_cycle() -> None:
    change = dated(3, "10-K", "2021-12-01", period="2021-09-30")
    found = hand_flags(
        dated(1, "10-K", "2020-03-01", period="2019-12-31"),
        dated(2, "10-K", "2021-03-01", period="2020-12-31"),
        change,
        dated(4, "10-K", "2022-12-10", period="2022-09-30"),
        cutoff="2023-01-31",
    )
    assert found.flags == ()  # the old cycle's 2021-12-31 is not checked
    facts = deadline_facts(found)
    assert (facts.year_end, facts.changes, facts.checked) == (
        "09-30",
        (change.accession_no.dashed,),
        2,
    )


def test_a_52_or_53_week_year_stays_one_cycle() -> None:
    found = hand_flags(
        dated(1, "10-K", "2021-11-15", period="2021-09-25"),
        dated(2, "10-K", "2022-11-14", period="2022-09-24"),
        dated(3, "10-K", "2023-11-20", period="2023-09-30"),
        dated(4, "10-K", "2024-11-18", period="2024-09-28"),
        cutoff="2025-06-30",
    )
    assert found.flags == ()
    facts = deadline_facts(found)
    assert (facts.year_end, facts.changes, facts.checked, facts.next) == (
        "09-28",
        (),
        3,
        "2026-01-25",
    )


def test_of_two_reports_for_one_year_the_first_filed_counts() -> None:
    first = dated(1, "10-K", "2022-03-01", period="2021-12-31")
    again = dated(2, "10-K", "2022-03-05", period="2021-12-31")
    found = hand_flags(
        again, first, dated(3, "10-K", "2023-03-01", period="2022-12-31"), cutoff="2023-12-31"
    )
    facts = deadline_facts(found)
    assert (facts.first, facts.checked) == (first.accession_no.dashed, 1)


def test_of_two_reports_for_one_year_the_first_filed_decides_even_with_the_later_period() -> None:
    """FY2021's reports within a week: the later period (12-31) filed first, on time; the earlier
    period (12-28) filed after its deadline. The first filed is the year's report, so no miss."""
    first = dated(2, "10-K", "2022-03-10", period="2021-12-31")
    found = hand_flags(
        dated(1, "10-K", "2021-03-01", period="2020-12-31"),
        first,
        dated(3, "10-K", "2022-05-15", period="2021-12-28"),
        cutoff="2022-12-31",
    )
    assert found.flags == ()
    facts = deadline_facts(found)
    assert (facts.checked, facts.next) == (1, "2023-04-29")


def test_years_with_no_report_inside_a_cycle_are_missed() -> None:
    """FY2017, then FY2020, with 8-Ks between: FY2018 and FY2019 never came, each citing FY2017's
    10-K; the record is not silent, so the walk goes on."""
    fy2017 = dated(1, "10-K", "2018-03-01", period="2017-12-31")
    found = hand_flags(
        fy2017,
        dated(2, "8-K", "2019-06-03", "8.01"),
        dated(3, "8-K", "2020-06-01", "8.01"),
        dated(4, "10-K", "2021-03-01", period="2020-12-31"),
        cutoff="2021-06-30",
    )
    cites = fy2017.accession_no.dashed
    assert compact(found, in_window=True) == [
        F(MISSED, "2020-06-12", cites, None, "2019-12-31"),  # with the 45 days
        F(MISSED, "2019-04-29", cites, None, "2018-12-31"),  # 2019-03-31, + 15, + 14
    ]
    assert deadline_facts(found).checked == 3
