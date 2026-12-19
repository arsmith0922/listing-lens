"""The classification of what the checker found in run 4 (D91), as D69 classified run 1 and D90 run
3: one row for each rule, draft, section and claim of the five findings on the 15 recorded answers,
made by reading each answer. All five are true catches caused by the writer. D69 put a counting
word taken from a test's name ("two-of-three") down to the prompt, and "Two concepts were not
found" to the table, but since D69 the prompt has said never to name a test by the counting words
in its name, and count.gaps is allowed in reported_financials and placed in the same claim, so in
run 4 both are the writer's. `claim` counts from one, as the retry lines do, and is 0 for a finding
on the draft as a whole. Below the rows: the readings of the eleven passing answers that no rule
measures, and two readings of D90, (c) and (g), counted in runs 3 and 4 for Phase 5."""

from __future__ import annotations

from typing import Final

from tests.memo_classification_run3 import PASSING as PASSING_RUN3
from tests.memo_classification_run3 import Place, Row

W = "memo.writer-"
R = "memo.writer_retry-"
AIXI: Final = W + "14f0bc784f49.json"
TA_ONE: Final = W + "ef1021a58adf.json"
AIXI_THREE: Final = W + "bfaba6f8ba30.json"
LOTUS: Final = W + "35b22a69e153.json"
PUF: Final = "primary_fact_unreferenced"
QW: Final = "quantity_word"
TC: Final = "true_catch"
RF: Final = "reported_financials"
ROWS: tuple[Row, ...] = (
    Row(AIXI, QW, "not_measured", 2, TC, "writer", 1, ("three", "two")),
    Row(TA_ONE, QW, "not_measured", 2, TC, "writer", 1, ("two",)),
    Row(AIXI_THREE, QW, RF, 2, TC, "writer", 1, ("two",)),
    Row(AIXI_THREE, QW, RF, 5, TC, "writer", 1, ("two",)),
    Row(LOTUS, PUF, "red_flags", 0, TC, "writer"),
)
# How each quantity row's claim begins, in the order of the rows.
QUANTITY_TEXTS: tuple[str, ...] = (
    "The two-of-three style tests under {",
    "Under {nm.nasdaq-5450b3-gs-assets-latest:rule_section}, the assets and two-year revenue tests",
    "The two higher tiers are undetermined because",
    "Two concepts were not found, public float and income from continuing operations, so there "
    "are {count.gaps:count} gaps.",
)
# The prompt's sentence since D69 that the first two rows did not follow.
COUNTING_WORDS: Final = "never by the counting words in its name"
# The primary fact lotus.one's first attempt left out, and the claim its retry added for it.
LOTUS_FACT: Final = "count.flags.window.kind.reported_auditor_change"
LOTUS_RETRY_CLAIM: Final = Place(R + "62126b8273c6.json", "red_flags", 8, "The count of reported")

# The eleven answers that pass today's checker.
PASSING: tuple[str, ...] = (
    W + "3ba918a60b86.json",  # aacg.one
    W + "878470243a02.json",  # agmh.one
    R + "a5335052ef00.json",  # aixi.one
    W + "0886b2be28e1.json",  # credit_suisse.one
    W + "b764ca60225c.json",  # ge.one
    W + "f705d221d584.json",  # luckin.one
    R + "12adf2d08dd0.json",  # trans_american.one
    R + "b07efd6615ed.json",  # aixi.three
    W + "ce3573dbd467.json",  # trans_american.three
    W + "94ff6391e430.json",  # coinbase.one
    R + "62126b8273c6.json",  # lotus.one
)
CREDIT_SUISSE, GE, TA_ONE_RETRY = PASSING[3], PASSING[4], PASSING[6]
# The readings. (a) "a" before a value a reader says with a vowel sound: five before 8-K, which
# T2 of D90 was written for, and one before EFFECT, which it covers as well.
SPOKEN_WITH_A_VOWEL: Final = ("8-K", "EFFECT")
WRONG_ARTICLES: tuple[Place, ...] = (
    Place(CREDIT_SUISSE, "filings", 3, "EFFECT"),
    Place(GE, "company", 2, "8-K"),
    Place(GE, "filings", 1, "8-K"),
    Place(TA_ONE_RETRY, "company", 2, "8-K"),
    Place(TA_ONE_RETRY, "red_flags", 2, "8-K"),
    Place(TA_ONE_RETRY, "filings", 1, "8-K"),
)
# (b) The route's phrase put in quotation marks the program already adds, which T3 forbids.
DOUBLED_QUOTES: tuple[Place, ...] = tuple(
    Place(PASSING[i], "route", 1, '"{route:phrase}"') for i in (1, 2, 5, 7, 9)
)
INFERENCES: tuple[Place, ...] = (
    Place(PASSING[10], "verdict", 2, "The breached equity finding may point to pressure on"),
)
# (e) A gap written as a figure the filings lack, which T4 rewords: six claims in five of run 3's
# passing answers, none in run 4's.
FILINGS_LACK: Final = r"(absent from|not found in|not in) the filings|the filings gave no figure"
FILINGS_LACK_RUN3: tuple[tuple[str, str, int], ...] = (
    (PASSING_RUN3[0], "not_measured", 3),
    (PASSING_RUN3[1], "not_measured", 5),
    (PASSING_RUN3[3], "not_measured", 1),
    (PASSING_RUN3[3], "not_measured", 3),
    (PASSING_RUN3[4], "not_measured", 3),
    (PASSING_RUN3[6], "not_measured", 3),
)
# (c) "files as" before the filer forms placeholder, in company claim 2: six answers of run 3
# (D90's five drafts and aixi.three's retry) and two of run 4 (ge.one and trans_american.three).
FILES_AS: Final = r"files as (a |an )?\{issuer\.filer_forms:files_as\}"
FILES_AS_RUN3: tuple[str, ...] = tuple(PASSING_RUN3[i] for i in (2, 3, 4, 5, 6, 8))
FILES_AS_RUN4: tuple[str, ...] = (GE, PASSING[8])
# (g) A vocabulary word shown as a label: a placeholder whose value is one of these words, right
# after one of the five lead words. A proxy for the odd sentences D90 named ("its relation to the
# route shown is same", "the verdict is does not meet"), not a count of them.
LABEL_WORDS: Final = frozenset(
    {
        "same",
        "differ",
        "candidates",
        "phrase",
        "not_needed",
        "no_annual_report",
        "cannot_determine",
        "does_not_meet",
        "meets",
    }
)
LABEL_LEAD: Final = r"(?:\bis|\brelation|\bby|\bstatus|:) \{([^{}:]+):([a-z_]+)\}"
# The labels found in each run's passing answers: how many, in how many answers, and by word.
LABELS_RUN3: Final = (18, 9)
LABELS_RUN4: Final = (20, 11)
LABEL_WORDS_RUN3: Final = {
    "cannot_determine": 8,
    "differ": 2,
    "phrase": 2,
    "same": 2,
    "candidates": 1,
    "does_not_meet": 1,
    "no_annual_report": 1,
    "not_needed": 1,
}
LABEL_WORDS_RUN4: Final = {
    "cannot_determine": 12,
    "does_not_meet": 2,
    "same": 2,
    "candidates": 1,
    "differ": 1,
    "no_annual_report": 1,
    "not_needed": 1,
}
