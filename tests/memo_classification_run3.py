"""The classification of what the checker found in run 3 (D90), as D69 classified run 1: one row for
each rule, draft, section and claim of the 106 findings on the 16 recorded answers, made by reading
each answer. `call` says whether the checker was right about a real defect (a true catch), wrong (a
false positive, none in run 3), or right only because the draft stopped after its company claims
(a stub). `cause` says what made the writer do it: the order the response format writes against
the orders the prompt states (format_order, the lead that run 4 tests), or the writer itself.
`claim` counts from one, as the retry lines do, and is 0 for a finding on the draft as a whole. A
primary_fact_unreferenced row stands for `findings` findings in one section. Below the rows: the
leak no rule finds, and the readings of the ten passing answers that no rule measures."""

from __future__ import annotations

from typing import Final, Literal, NamedTuple

Call = Literal["true_catch", "false_positive", "stub"]
Cause = Literal["format_order", "writer"]


class Row(NamedTuple):
    file: str  # a recording of run-3/
    rule: str
    section: str
    claim: int  # from one, 0 for the draft as a whole
    call: Call
    cause: Cause
    findings: int = 1
    entries: tuple[str, ...] = ()


class Place(NamedTuple):
    file: str
    section: str
    claim: int  # from one
    text: str  # what the reading found there


W = "memo.writer-"
R = "memo.writer_retry-"
AGMH: Final = W + "ea26c5d46a38.json"
AGMH_RETRY: Final = R + "eb989719dd41.json"
AIXI: Final = W + "b67ee2e4612a.json"
AIXI_THREE: Final = W + "c04958e6ac8e.json"
COINBASE: Final = W + "a2a2ffdc597d.json"
LOTUS: Final = W + "e594460cc412.json"
PUF: Final = "primary_fact_unreferenced"
MALFORMED: Final = "malformed_placeholder"
ST: Final = "stub"
TC: Final = "true_catch"
FO: Final = "format_order"
RF: Final = "reported_financials"
ROWS: tuple[Row, ...] = (
    Row(AGMH, PUF, "company", 0, ST, FO, 2),
    Row(AGMH, PUF, "route", 0, ST, FO, 1),
    Row(AGMH, PUF, "red_flags", 0, ST, FO, 13),
    Row(AGMH, PUF, RF, 0, ST, FO, 2),
    Row(AGMH, PUF, "findings", 0, ST, FO, 3),
    Row(AGMH_RETRY, "quantity_word", "red_flags", 2, TC, "writer", 1, ("two",)),
    Row(AIXI, MALFORMED, "company", 1, TC, FO),
    Row(AIXI, PUF, "company", 0, ST, FO, 3),
    Row(AIXI, PUF, "route", 0, ST, FO, 1),
    Row(AIXI, PUF, "red_flags", 0, ST, FO, 11),
    Row(AIXI, PUF, RF, 0, ST, FO, 2),
    Row(AIXI, PUF, "findings", 0, ST, FO, 4),
    Row(AIXI_THREE, MALFORMED, "company", 1, TC, FO),
    Row(AIXI_THREE, PUF, "company", 0, ST, FO, 3),
    Row(AIXI_THREE, PUF, "route", 0, ST, FO, 1),
    Row(AIXI_THREE, PUF, "red_flags", 0, ST, FO, 11),
    Row(AIXI_THREE, PUF, RF, 0, ST, FO, 6),
    Row(AIXI_THREE, PUF, "findings", 0, ST, FO, 16),
    Row(COINBASE, PUF, "route", 0, ST, FO, 2),
    Row(COINBASE, PUF, "red_flags", 0, ST, FO, 1),
    Row(COINBASE, PUF, RF, 0, ST, FO, 2),
    Row(COINBASE, PUF, "findings", 0, ST, FO, 3),
    Row(LOTUS, MALFORMED, "company", 1, TC, FO),
    Row(LOTUS, PUF, "route", 0, ST, FO, 2),
    Row(LOTUS, PUF, "red_flags", 0, ST, FO, 7),
    Row(LOTUS, PUF, RF, 0, ST, FO, 2),
    Row(LOTUS, PUF, "findings", 0, ST, FO, 4),
)
# How each leaked first claim ends: a basis key written after the text, where the format allows
# only the end of the claim. agmh.one's is found by no rule, the other three by
# malformed_placeholder.
LEAKS: tuple[Place, ...] = (
    Place(AGMH, "company", 1, ".basis"),
    Place(AIXI, "company", 1, ".','basis':[]}"),
    Place(AIXI_THREE, "company", 1, ".','basis':[]}"),
    Place(LOTUS, "company", 1, ".}"),
)
MISSES: tuple[Place, ...] = (LEAKS[0],)
# The count agmh.one's retry could have placed where it wrote "Two".
QUANTITY_ROUTE: Final = "count.flags.window.kind.missed_annual_report"

# The ten answers that pass today's checker under run 3's rules.
PASSING: tuple[str, ...] = (
    W + "5ddc21fe189d.json",  # aacg.one
    R + "ecb6362d0e15.json",  # aixi.one
    W + "ee51a2da849d.json",  # credit_suisse.one
    W + "74a4ea10c90b.json",  # ge.one
    W + "6870a4cb0590.json",  # luckin.one
    W + "2532d9ad63ff.json",  # trans_american.one
    R + "0552046ed9ac.json",  # aixi.three
    W + "f88cac5f7576.json",  # trans_american.three
    R + "f8d40dd7dfe8.json",  # coinbase.one
    R + "0dfc7a79b8c8.json",  # lotus.one
)
GE, TA_ONE, TA_THREE = PASSING[3], PASSING[5], PASSING[7]
# The readings: "a" before a form spoken with a vowel sound (the article that D71 found and the
# prompt still owed), the route's phrase put in quotation marks the program already adds, and the
# one inference. Each Place names the value or the text the reading found.
WRONG_ARTICLES: tuple[Place, ...] = (
    Place(GE, "filings", 2, "8-K"),
    Place(TA_ONE, "red_flags", 2, "8-K"),
    Place(TA_ONE, "filings", 2, "8-K"),
    Place(TA_ONE, "filings", 2, "NT 10-Q"),
    Place(TA_THREE, "company", 2, "8-K"),
    Place(TA_THREE, "red_flags", 1, "8-K"),
)
DOUBLED_QUOTES: tuple[Place, ...] = (
    Place(PASSING[0], "route", 1, '"{route:phrase}"'),
    Place(PASSING[4], "route", 1, '"{route:phrase}"'),
    Place(PASSING[6], "route", 1, '"{route:phrase}"'),
    Place(PASSING[8], "route", 1, '"{route:phrase}"'),
)
INFERENCES: tuple[Place, ...] = (
    Place(GE, RF, 3, "The missing equity and revenue figures may explain why"),
)
OLDER_FIGURE: Final = "fig.income_from_continuing_operations.2021-12-31"
