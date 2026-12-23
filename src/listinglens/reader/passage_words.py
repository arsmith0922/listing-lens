from __future__ import annotations

import re
from typing import Final

# The byte anchors and margins of passage reading (D87), and the one file in reader/ that holds
# them. A large document is never read whole: its raw bytes are searched for these anchors, and
# only a passage around each hit is read. Each anchor is matched in the raw bytes, case ignored,
# with up to MAX_RUNS runs between its words of whitespace, a no-break space (its entity or its
# UTF-8 bytes) or a tag with up to MAX_TAG bytes between its brackets, so a match is never longer
# than MAX_MATCH and always ends inside the after-margin a recording keeps. Each run is atomic,
# taking all it can and never giving any back, so a long run of spaces is read in linear time.
MAX_RUNS: Final = 8
MAX_TAG: Final = 700
MAX_SPACE: Final = 200
_GAP: Final = rb"(?>\s{1,%d}|&(?:nbsp|#160|#xa0);|\xc2\xa0|<[^<>]{0,%d}>){1,%d}" % (
    MAX_SPACE,
    MAX_TAG,
    MAX_RUNS,
)
DOUBT: Final = re.compile(rb"substantial" + _GAP + rb"doubt", re.IGNORECASE)
# "present fairly", or "presents fairly" as L Catterton's 2021 10-K writes its opinion.
OPINION: Final = re.compile(rb"presents?" + _GAP + rb"fairly", re.IGNORECASE)
AUDITOR: Final = re.compile(rb"auditor|accountant|accounting" + _GAP + rb"firm", re.IGNORECASE)
# Where a document marks a page of a second prospectus, as "[Alternate Page for Resale Prospectus]"
# or "[Alternative Page" (D97). A mark that is shown, never an anchor a passage is read around.
ALTERNATE_PAGE: Final = re.compile(rb"\[alternat(?:e|ive)" + _GAP + rb"page", re.IGNORECASE)
GOING_CONCERN_ANCHORS: Final = (DOUBT, OPINION)
AUDITOR_ANCHORS: Final = (AUDITOR,)
# Each anchor's name, the one place it is written, for the recorder's line.
ANCHOR_NAMES: Final = {DOUBT: "doubt", OPINION: "opinion", AUDITOR: "auditor"}
# The longest a match can be: the longest pair of words (substantial and doubt, longer than
# presents and fairly), and MAX_RUNS runs of the longest kind, a tag with its two angle brackets.
MAX_MATCH: Final = len(b"substantial") + len(b"doubt") + MAX_RUNS * (MAX_TAG + 2)
# The margins a recording keeps around each hit (ruling 6 of D87). A reader may use any margins
# up to these, and reads the same passages from a recording as from the whole document.
RECORD_BEFORE: Final = 12_000
RECORD_AFTER: Final = 8_000
# The readers read at the record margins, all a recording holds (D87 commit 2). More passages
# than MAX_PASSAGES in one document is too_many_passages, total and visible.
MAX_PASSAGES: Final = 100
# A heading never counts in either reader: a sentence with no lower-case word of six letters or
# more, such as "Dismissal of Independent Registered Public Accounting Firm".
HEADING_WORD: Final = re.compile(r"\b[a-z]{6,}\b")
