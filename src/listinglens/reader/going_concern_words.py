from __future__ import annotations

import re
from typing import Final

from listinglens.reader.notice_words import MONTHS

# The words and reaches of the going-concern reading (D87), reading rules version 1, and the one
# file in reader/ that holds them. Fixed rules, no model. Each word is traced to a recorded or
# built sentence, and each reach is the shortest that reads every recorded and built sentence
# (ruling 5b), measured with a clause ending a reach (ruling 5). The conditional markers are D84's.
READING_RULES: Final = "1"
GOING_CONCERN_SECTION: Final = "Going concern"

# A going-concern sentence holds the doubt and the company's own ability to continue (R5). The
# company names itself "our", "its", or "the" and one capitalized word, such as the Partnership or
# the Bank, the capital read case-sensitively, with "the Company" and "the Group" in any case.
DOUBT: Final = re.compile(r"\bsubstantial\s+doubts?\b", re.IGNORECASE)
_THE: Final = r"\bthe\s+(?:Company|Group|(?-i:[A-Z])[a-z]*)"
OWN_ABILITY: Final = re.compile(
    rf"(?:\b(?:our|its)|{_THE}(?:['\u2019]s)?)\s+ability\s+to\s+continue\s+as"
    r"\s+a\s+going\s+concern\b|\bwe\s+(?:\w+\s+){0,4}?continue\s+as\s+a\s+going\s+concern\b",
    re.IGNORECASE,
)
ALLEVIATE: Final = re.compile(r"\balleviat(?:e|es|ed|ing)\b", re.IGNORECASE)
AFTER_TO: Final = "to"  # an alleviation hoped for: "intended to alleviate" (ruling 6)

# A marker or a negator counts within its reach of words before the phrase (or the alleviate
# word), and only when no comma, semicolon, colon or "which" lies between them (ruling 5). A word
# is a run of letters, digits, apostrophes (straight or curly) and hyphens.
HYPOTHETICAL_REACH: Final = 8  # Credit Suisse's "could ... raise substantial doubt", 8 words
NEGATION_REACH: Final = 5  # ruling 5b's "did not identify conditions that raise", 5 words
NEGATORS: Final = ("no", "not", "nor", "none", "neither", "cannot")  # ruling 4
CLAUSE_STOP: Final = re.compile(r"[,;:]|\bwhich\b", re.IGNORECASE)
WORD: Final = re.compile(r"[\w'\u2019-]+")

# A definition of the doubt, never a doubt: AGM Group's "... going concern exists when ...".
DESCRIBED: Final = re.compile(r"\bexists\s+when\b", re.IGNORECASE)
# An outgoing auditor's report quoted under Item 304 or Item 16F: an earlier report.
ITEM_304: Final = re.compile(
    r"\badverse\s+opinion\s+or\s+(?:a\s+)?disclaimer\s+of\s+opinion\b", re.IGNORECASE
)
ITEM_304_REACH: Final = 2_000  # characters: twice the furthest recorded (675), rounded up

# An auditor's report runs from its opinion sentence to its tenure sentence, or for want of one
# REPORT_REACH characters: twice the longest recorded report (5,220), rounded up (ruling 7).
OPINION: Final = re.compile(r"In\s+our\s+opinion\b")
FAIRLY: Final = re.compile(r"\bpresents?\s+fairly\b", re.IGNORECASE)
# The tenure sentence names the company in the same "the" form, as "auditor" or "auditors".
TENURE: Final = re.compile(rf"\bserved\s+as\s+{_THE}\s?['\u2019]\s?s\s+auditors?\b", re.IGNORECASE)
REPORT_REACH: Final = 11_000
# A report's period: the first date after "as of" in its opinion, else after "ended". A report
# more than PERIOD_SLACK_DAYS before the filing's own period is an earlier report.
_DATE: Final = rf"({'|'.join(MONTHS)})\s+(\d{{1,2}}),?\s+(\d{{4}})"
AS_OF: Final = re.compile(rf"\bas\s+of\s+{_DATE}")
ENDED: Final = re.compile(rf"\bended\s+{_DATE}")
PERIOD_SLACK_DAYS: Final = 7
