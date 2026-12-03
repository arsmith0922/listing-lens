"""The 6-K notice part of the flags (D84), written by hand from the recorded submissions JSON (each
accession's form and filing date) and the outcomes of D84's oracle addendum, never from the code:
at 2026-11-25 (window 2023-11-26 to 2026-11-25) for the five D82 companies that file 6-K notices,
with Luckin at 2020-06-30 and 2020-07-01 around its 25-NSE of 2020-07-01; and CNFinance's and
DDC's whole flags, context and deadlines at 2026-11-25 and 2026-10-31. A filing past the
notice limit (AGM Group's of 2020-02-05 and 2018-11-16) is never read and gives nothing; a
mention gives nothing."""

from __future__ import annotations

from tests.flags_rows import Dl, F, Oracle

DEFICIENCY = "exchange_deficiency_notice"
STEP = "exchange_delisting_step"
NT = "late_filing_notice"
FOREIGN = "foreign_issuer_forms"
LUCKIN_25NSE = "0001354457-20-000301"  # 2020-07-01, the company's own delisting
# The 6-K part: flags in the window, flags before it, and the two new context kinds' counts in
# the window and before it.
NoticePart = tuple[list[F], list[F], dict[str, int], dict[str, int]]

AT_2026_11_25: dict[str, NoticePart] = {
    "agmh": (
        [
            F(DEFICIENCY, "2026-10-13", "0001185185-26-004716"),
            F(DEFICIENCY, "2026-05-26", "0001185185-26-002113"),
            F(STEP, "2025-06-09", "0001213900-25-052376"),
            F(STEP, "2025-04-04", "0001213900-25-029052"),
            F(DEFICIENCY, "2025-03-19", "0001213900-25-025133"),
            F(DEFICIENCY, "2024-07-19", "0001213900-24-063028"),
            F(DEFICIENCY, "2024-05-24", "0001213900-24-046674"),
        ],
        [
            F(DEFICIENCY, "2023-08-08", "0001213900-23-064579"),
            F(DEFICIENCY, "2023-05-19", "0001213900-23-041607"),
            F(DEFICIENCY, "2020-04-01", "0001213900-20-008272"),
        ],
        # 2026-08-12, 2025-10-14, 2025-06-20, 2024-09-18, 2024-06-21; then 2023-11-14, 2020-07-27
        {"regained_compliance": 5},
        {"regained_compliance": 2},
    ),
    "aixi": (
        [
            F(DEFICIENCY, "2026-08-07", "0001213900-26-086721"),
            F(DEFICIENCY, "2025-12-23", "0001213900-25-125474"),
            F(DEFICIENCY, "2024-07-15", "0001213900-24-061202"),
        ],
        [],
        {"regained_compliance": 2},  # 2026-06-03 and 2024-09-11
        {},
    ),
    "aacg": (
        [
            F(DEFICIENCY, "2025-05-14", "0001104659-25-048600"),
            F(DEFICIENCY, "2024-12-03", "0001104659-24-124894"),
            F(DEFICIENCY, "2024-06-03", "0001104659-24-067846"),
            F(DEFICIENCY, "2023-12-15", "0001104659-23-126382"),
        ],
        [F(DEFICIENCY, "2020-05-14", "0001564590-20-025524")],
        {},
        {},
    ),
    "lotus": ([F(DEFICIENCY, "2026-11-02", "0001104659-26-121492")], [], {}, {}),
    "luckin": (
        [],
        [F(STEP, "2020-05-19", "0001104659-20-063497")],
        {},
        {"exchange_notice_matched": 2},  # 2020-06-26 and 2020-06-23
    ),
}
LUCKIN_2020_06_30: NoticePart = (
    [
        F(STEP, "2020-06-26", "0001104659-20-077150"),
        F(STEP, "2020-06-23", "0001104659-20-075861"),
        F(STEP, "2020-05-19", "0001104659-20-063497"),
    ],
    [],
    {},
    {},
)
LUCKIN_2020_07_01: NoticePart = (
    [F(STEP, "2020-05-19", "0001104659-20-063497")],
    [],
    {"exchange_notice_matched": 2},
    {},
)
# Luckin's two steps within ten days of its 25-NSE: (the 6-K, why, the Form 25), newest first.
LUCKIN_MATCHED = [
    ("0001104659-20-077150", "own_delisting", LUCKIN_25NSE),  # 5 days before
    ("0001104659-20-075861", "own_delisting", LUCKIN_25NSE),  # 8 days before
]

# CNFinance: 20-Fs every April for FY2018 to FY2025, no late-filing notice, a 20-F/A of
# 2020-08-25, UPLOADs of 2024-01-11 and 2023-11-27 and CORRESPs of 2023-12-22 and 2023-12-15 in
# the window. Its deficiency 6-K of 2025-04-18 and its regained 6-K of 2025-10-14.
CNFINANCE: Oracle = (
    [F(DEFICIENCY, "2025-04-18", "0001213900-25-033380")],
    [],
    {"comment_letter": 2, "comment_response": 2, "regained_compliance": 1},
    {"amended_periodic_report": 1, "comment_letter": 17, "comment_response": 26},
    # FY2019 to FY2025 checked, FY2018 being the first; FY2026's deadline is 2027-05-29.
    Dl(
        "computed",
        FOREIGN,
        "12-31",
        "0001144204-19-021277",
        "0001213900-26-050285",
        (),
        7,
        "2027-05-29",
    ),
)
# DDC: its first 20-F (FY2023) filed 2025-01-28, never checked (D83 known limit c), after its
# NT 20-F of 2024-04-30; FY2024's 20-F filed 2025-05-15 by its deadline of 2025-05-29, after its
# NT 20-F of 2025-04-29. Four exchange notices and its regained 6-K of 2025-02-19.
DDC_FLAGS = [
    F(NT, "2025-04-29", "0001213900-25-036383", None, "2024-12-31"),
    F(DEFICIENCY, "2024-11-19", "0001213900-24-099916"),
    F(DEFICIENCY, "2024-07-11", "0001213900-24-060642"),
    F(DEFICIENCY, "2024-05-21", "0001213900-24-045565"),
    F(NT, "2024-04-30", "0001213900-24-037496", None, "2023-12-31"),
    F(DEFICIENCY, "2024-04-26", "0001213900-24-036607"),
]
DDC_DEADLINES = Dl(
    "computed",
    FOREIGN,
    "12-31",
    "0001213900-25-007160",
    "0001213900-26-045881",
    (),
    2,
    "2027-05-29",
)
DDC: Oracle = (
    DDC_FLAGS,
    [],
    # UPLOADs 2026-01-27 and 2025-07-31 (two); CORRESPs 2026-01-30, 2025-08-07 (two), 2025-08-05
    # (two). Before: UPLOADs from 2022-12-09 to 2023-11-14, CORRESPs 2023-07-24 to 2023-11-16.
    {"comment_letter": 3, "comment_response": 5, "regained_compliance": 1},
    {"comment_letter": 7, "comment_response": 6},
    DDC_DEADLINES,
)
WHOLE: dict[str, dict[str, Oracle]] = {
    "2026-11-25": {"cnfinance": CNFINANCE, "ddc": DDC},
    # From 2023-11-01 the window also holds DDC's UPLOAD of 2023-11-14 and its three CORRESPs of
    # 2023-11-16; CNFinance's counts are unchanged (its CORRESP of 2023-10-30 is before both).
    "2026-10-31": {
        "cnfinance": CNFINANCE,
        "ddc": (
            DDC_FLAGS,
            [],
            {"comment_letter": 4, "comment_response": 8, "regained_compliance": 1},
            {"comment_letter": 6, "comment_response": 3},
            DDC_DEADLINES,
        ),
    },
}
