"""The rest of the hand oracles of flags_oracles.py (D82), written by hand from the recorded
submissions JSON, never from the code: Puda and Trans American at 2026-11-25, the context counts
that differ at 2026-10-31, and Luckin at 2020-06-30 and Puda at 2011-09-11, each the day before its
delisting 25-NSE."""

from __future__ import annotations

from tests.flags_rows import NONE_YET, Dl, F, Oracle

NT = "late_filing_notice"
MISSED = "missed_annual_report"
DOMESTIC = "domestic_forms"
NEXT_10K = "2027-04-29"  # FY2026: Dec 31 + 90 days, + 15, + 14

PUDA_EARLIER = [  # Puda's flags before 2011-09-12, newest first
    F("auditor_change", "2011-08-25", "0001144204-11-049738", "4.01"),
    F("listing_notice", "2011-08-10", "0001144204-11-045303", "3.01"),
    F("auditor_change", "2011-07-14", "0001144204-11-040405", "4.01"),
    F("non_reliance", "2011-07-14", "0001144204-11-040405", "4.02"),
    F("listing_notice", "2011-06-24", "0001144204-11-037553", "3.01"),
    F("listing_notice", "2009-09-22", "0001144204-09-049388", "3.01"),
    F(NT, "2009-08-17", "0001144204-09-043917", None, "2009-06-30"),
    F(NT, "2008-03-31", "0001144204-08-018905", None, "2007-12-31"),
    F(NT, "2007-05-15", "0001144204-07-025844", None, "2007-03-31"),
    F(NT, "2007-04-03", "0001144204-07-016965", None, "2006-12-31"),
    F("non_reliance", "2007-01-12", "0001144204-07-001528", "4.02"),
    F("non_reliance", "2006-09-18", "0001144204-06-038858", "4.02"),
    F(NT, "2006-08-14", "0001144204-06-033459", None, "2006-06-30"),
    F("non_reliance", "2006-05-15", "0000899797-06-000184", "4.02"),
    F("listing_notice", "2005-09-21", "0001144204-05-029452", "3.01"),
    F("auditor_change", "2005-07-22", "0001144204-05-022367", "4.01"),
    F(NT, "2004-05-17", "0001144204-04-006950", None, "2004-03-31"),
]
PUDA_FIRST, PUDA_LATEST = "0001111198-04-000008", "0001144204-11-015305"
PUDA_2026_11_25: Oracle = (
    [],  # rule 6: FY2011 is missed and the record falls silent, so no later year is checked
    [F(MISSED, "2012-04-28", PUDA_LATEST, None, "2011-12-31"), *PUDA_EARLIER],
    {},
    {
        "officer_change": 12,
        "amended_periodic_report": 22,
        "comment_letter": 21,
        "comment_response": 22,
    },
    Dl(
        "computed",
        DOMESTIC,
        "12-31",
        PUDA_FIRST,
        PUDA_LATEST,
        (),
        8,
        None,
        ("record_silent", "0001144204-11-051032"),
    ),
)
TRANS_AMERICAN_2026_11_25: Oracle = (
    [
        F("non_reliance", "2026-07-17", "0001683168-26-005614", "4.02"),
        F(NT, "2026-05-15", "0001683168-26-004028", None, "2026-03-31"),
        F(MISSED, "2026-04-29", "0001683168-25-005173", None, "2025-12-31"),
        F(NT, "2026-03-31", "0001683168-26-002509", None, "2025-12-31"),
        F(NT, "2025-11-14", "0001683168-25-008417", None, "2025-09-30"),
        F(NT, "2025-08-14", "0001683168-25-006133", None, "2025-06-30"),
        F("auditor_change", "2025-07-02", "0001683168-25-004880", "4.01"),
        F(NT, "2025-05-15", "0001683168-25-003653", None, "2025-03-31"),
        F(MISSED, "2025-04-29", "0001683168-24-004606", None, "2024-12-31", "0001683168-25-005173"),
        F(NT, "2025-03-31", "0001683168-25-002074", None, "2024-12-31"),
        F(NT, "2024-11-14", "0001683168-24-008048", None, "2024-09-30"),
        F("obligation_triggered", "2024-10-11", "0001683168-24-007110", "2.04"),
        F(NT, "2024-08-14", "0001683168-24-005642", None, "2024-06-30"),
        F(NT, "2024-04-01", "0001683168-24-001987", None, "2023-12-31"),
    ],
    [],
    {
        "officer_change": 2,
        "amended_periodic_report": 2,
        "comment_letter": 2,
        "comment_response": 4,
    },
    {"comment_letter": 2},
    Dl(
        "computed",
        DOMESTIC,
        "12-31",
        "0001683168-24-004606",
        "0001683168-25-005173",
        (),
        2,
        NEXT_10K,
    ),
)

# The context counts that differ at 2026-10-31: a comment letter, response or 5.02 filed from
# 2023-11-01 to 2023-11-25 is in that window and before the later one.
AT_2026_10_31: dict[str, tuple[dict[str, int], dict[str, int]]] = {
    "lotus": (
        {"comment_letter": 8, "comment_response": 10},
        {"comment_letter": 4, "comment_response": 1},
    ),
    "lucid": (
        {"officer_change": 18, "comment_letter": 3, "comment_response": 2},
        {
            "officer_change": 8,
            "amended_periodic_report": 1,
            "comment_letter": 6,
            "comment_response": 8,
            "listing_notice_matched": 1,
        },
    ),
    "luckin": (
        {"comment_letter": 3, "comment_response": 1},
        {"comment_letter": 8, "comment_response": 10},
    ),
    "trans_american": (
        {
            "officer_change": 2,
            "amended_periodic_report": 2,
            "comment_letter": 3,
            "comment_response": 4,
        },
        {"comment_letter": 1},
    ),
}

# The day before each delisting 25-NSE.
LUCKIN_2020_06_30: Oracle = (
    [F(NT, "2020-06-15", "0001104659-20-073381", None, "2019-12-31")],
    [],
    {"comment_letter": 4, "comment_response": 7},
    {},
    NONE_YET,
)
PUDA_2011_09_11: Oracle = (
    PUDA_EARLIER[:7],
    PUDA_EARLIER[7:],
    {"officer_change": 4, "comment_letter": 4, "comment_response": 4},
    {
        "officer_change": 8,
        "amended_periodic_report": 22,
        "comment_letter": 17,
        "comment_response": 18,
    },
    Dl("computed", DOMESTIC, "12-31", PUDA_FIRST, PUDA_LATEST, (), 7, "2012-04-28"),
)
