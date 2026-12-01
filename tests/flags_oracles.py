"""The flags of the twelve recorded companies (D82), written by hand from the recorded submissions
JSON, never from the code: at 2026-11-25 (window 2023-11-26 to 2026-11-25), the context counts
that differ at 2026-10-31 (window from 2023-11-01), and Luckin at 2020-06-30 and Puda at
2011-09-11, each the day before its delisting 25-NSE, the last four in flags_oracles_more.py. The
flags and deadlines at 2026-10-31 equal those at 2026-11-25. Credit Suisse's and GE's deadlines
are of the trimmed recorded records: each of their overflow pages holds 40 of the rows it lists,
so GE shows no annual report, and Credit Suisse's 20-Fs for FY2016 to FY2021, on rows the
recording dropped, read as missed. The live tool reads every page."""

from __future__ import annotations

from tests.flags_oracles_more import PUDA_2026_11_25, TRANS_AMERICAN_2026_11_25
from tests.flags_rows import NONE_YET, Dl, F, Oracle

NT = "late_filing_notice"
MISSED = "missed_annual_report"
FOREIGN, DOMESTIC = "foreign_issuer_forms", "domestic_forms"
# FY2026: Dec 31 plus 90 days or four months, then 15, then 14.
NEXT_10K, NEXT_20F = "2027-04-29", "2027-05-29"

# stem: (flags in the window, flags before it, context in the window, context before it, deadlines)
AT_2026_11_25: dict[str, Oracle] = {
    "aacg": (
        [],
        [],
        {"comment_letter": 1, "comment_response": 1},
        {"amended_periodic_report": 1, "comment_letter": 17, "comment_response": 17},
        # Years ending 03-31 to FY2017, then 12-31 from the 20-F of 2018-04-12.
        Dl(
            "computed",
            FOREIGN,
            "12-31",
            "0001145549-08-001579",
            "0001104659-26-037267",
            ("0001104659-18-023724",),
            17,
            NEXT_20F,
        ),
    ),
    "agmh": (
        [
            F(
                MISSED,
                "2026-05-29",
                "0001213900-25-042324",
                None,
                "2025-12-31",
                "0001185185-26-003323",
            ),
            F(NT, "2026-04-30", "0001185185-26-001656", None, "2025-12-31"),
            F(NT, "2025-04-28", "0001213900-25-036151", None, "2024-12-31"),
            F(
                MISSED,
                "2024-05-29",
                "0001213900-23-085777",
                None,
                "2023-12-31",
                "0001213900-24-053853",
            ),
            F(NT, "2024-04-30", "0001213900-24-037829", None, "2023-12-31"),
        ],
        [
            F(
                MISSED,
                "2023-05-29",
                "0001213900-22-027279",
                None,
                "2022-12-31",
                "0001213900-23-085777",
            ),
            F(NT, "2023-05-01", "0001213900-23-034755", None, "2022-12-31"),
            F(NT, "2022-05-02", "0001213900-22-022891", None, "2021-12-31"),
            F(NT, "2019-04-30", "0001213900-19-007393", None, "2018-12-31"),
        ],
        {"amended_periodic_report": 1, "comment_letter": 3, "comment_response": 8},
        {"comment_letter": 10, "comment_response": 17},
        Dl(
            "computed",
            FOREIGN,
            "12-31",
            "0001213900-18-005132",
            "0001185185-26-003323",
            (),
            8,
            NEXT_20F,
        ),
    ),
    "aixi": (
        [
            F(NT, "2026-04-29", "0001213900-26-049353", None, "2025-12-31"),
            F(NT, "2025-05-01", "0001213900-25-038089", None, "2024-12-31"),
        ],
        [],
        {"amended_periodic_report": 1, "comment_letter": 1, "comment_response": 1},
        {"amended_periodic_report": 1, "comment_letter": 9, "comment_response": 7},
        Dl(
            "computed",
            FOREIGN,
            "12-31",
            "0001213900-23-033683",
            "0001213900-26-057986",
            (),
            3,
            NEXT_20F,
        ),
    ),
    "coinbase": (
        [],
        [],
        {"officer_change": 7, "comment_letter": 4, "comment_response": 5},
        {"officer_change": 2, "comment_letter": 4, "comment_response": 5},
        Dl(
            "computed",
            DOMESTIC,
            "12-31",
            "0001679788-22-000031",
            "0001679788-26-000015",
            (),
            4,
            NEXT_10K,
        ),
    ),
    "credit_suisse": (
        # Rule 6: FY2024's report has not come and nothing of its own follows its deadline.
        [F(MISSED, "2025-05-29", "0001370368-24-000013", None, "2024-12-31")],
        [  # FY2016 to FY2021: an artifact of the trimmed fixture (module docstring).
            F(MISSED, "2022-05-29", "0001370368-16-000114", None, "2021-12-31"),
            F(MISSED, "2021-05-29", "0001370368-16-000114", None, "2020-12-31"),
            F(MISSED, "2020-07-13", "0001370368-16-000114", None, "2019-12-31"),  # + 45 days
            F(MISSED, "2019-05-29", "0001370368-16-000114", None, "2018-12-31"),
            F(MISSED, "2018-05-29", "0001370368-16-000114", None, "2017-12-31"),
            F(MISSED, "2017-05-29", "0001370368-16-000114", None, "2016-12-31"),
        ],
        {},
        {"comment_letter": 9, "comment_response": 6},
        Dl(
            "computed",
            FOREIGN,
            "12-31",
            "0001370368-16-000114",
            "0001370368-24-000013",
            (),
            9,
            None,
            ("record_silent", "0001610520-24-000119"),
        ),
    ),
    "ge": ([], [], {"officer_change": 3}, {"officer_change": 2, "comment_letter": 1}, NONE_YET),
    "lcaa": (
        [F("listing_notice", "2024-02-08", "0001104659-24-012276", "3.01")],
        [
            F("non_reliance", "2021-11-26", "0001104659-21-143773", "4.02"),
            F(NT, "2021-11-16", "0001104659-21-139918", None, "2021-09-30"),
            F(NT, "2021-05-18", "0001104659-21-068472", None, "2021-03-31"),
        ],
        # The 3.01 of 2024-02-22 is its own delisting's notice (ruling 3).
        {"officer_change": 1, "listing_notice_matched": 1},
        {"amended_periodic_report": 1, "comment_letter": 2, "comment_response": 3},
        Dl(
            "computed",
            DOMESTIC,
            "12-31",
            "0001104659-22-038845",
            "0001104659-23-040151",
            (),
            1,
            None,
            ("form_15", "0001104659-24-031872"),
        ),
    ),
    "lotus": (
        [],
        [],
        {"comment_letter": 7, "comment_response": 9},
        {"comment_letter": 5, "comment_response": 2},
        Dl(
            "computed",
            FOREIGN,
            "12-31",
            "0001104659-24-050028",
            "0001104659-26-050310",
            (),
            2,
            NEXT_20F,
        ),
    ),
    "lucid": (
        [],
        [
            F("auditor_change", "2023-05-31", "0001104659-23-066270", "4.01"),
            F("auditor_change", "2021-07-26", "0001104659-21-095842", "4.01"),
            F("listing_notice", "2021-06-25", "0001104659-21-085486", "3.01"),
            F("listing_notice", "2021-06-01", "0001104659-21-074485", "3.01"),
            F(NT, "2021-05-17", "0001104659-21-068094", None, "2021-03-31"),
            F("non_reliance", "2021-05-14", "0001104659-21-066993", "4.02"),
        ],
        {"officer_change": 17, "comment_letter": 2, "comment_response": 1},
        {
            "officer_change": 9,
            "amended_periodic_report": 1,
            "comment_letter": 7,
            "comment_response": 9,
            "listing_notice_matched": 1,  # 2021-10-08, four days before its warrants' 25-NSE
        },
        Dl(
            "computed",
            DOMESTIC,
            "12-31",
            "0001104659-21-036537",
            "0001628280-26-011053",
            (),
            5,
            NEXT_10K,
        ),
    ),
    "luckin": (
        [],
        [
            F(
                MISSED,
                "2021-05-29",
                "0001104659-21-087180",
                None,
                "2020-12-31",
                "0001104659-21-117647",
            ),
            F(NT, "2020-06-15", "0001104659-20-073381", None, "2019-12-31"),
        ],
        {"comment_letter": 2, "comment_response": 1},
        {"comment_letter": 9, "comment_response": 10},
        Dl(
            "computed",
            FOREIGN,
            "12-31",
            "0001104659-21-087180",
            "0001104659-26-035712",
            (),
            6,
            NEXT_20F,
        ),
    ),
}
AT_2026_11_25["puda"] = PUDA_2026_11_25
AT_2026_11_25["trans_american"] = TRANS_AMERICAN_2026_11_25
