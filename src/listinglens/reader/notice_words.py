from __future__ import annotations

import re
from typing import Final

# The words of the 6-K notice reading (D84), reading rules version 1, and the one file in reader/
# that holds them. Fixed rules, no model. A decisive phrase counts only in an event sentence, one
# that names an exchange party and an event verb, and only when that sentence is not a retelling
# and no conditional marker comes before the phrase in it. reader/ holds no search phrase and no
# form literal: the phrases arrive as an argument, and the forms are the flags layer's.
READING_RULES: Final = "1"
RETELLING_DAYS: Final = 30  # an event dated more than this before the filing is a retelling
NOTICE_SECTION: Final = "Exchange notice"  # the quote of a deficiency, a step or regained
MATCH_SECTION: Final = "Search match"  # the quote of not_a_notice: where a phrase is found
SUFFIXES: Final = (".htm", ".html", ".txt")
GAP: Final = r"\s+"  # what may stand between a search phrase's words in the text
BOM: Final = chr(0xFEFF)
MONTHS: Final = (
    "January", "February", "March", "April", "May", "June", "July", "August", "September",
    "October", "November", "December",
)  # fmt: skip

# Sentences. A line is never crossed; a sentence ends at ., ? or !, with any closing quote or
# parenthesis, before a space and a capital letter, a digit or an opening quote or parenthesis,
# but never after one of these abbreviations or a single capital letter.
SENTENCE_END: Final = re.compile(r"[.?!][\"\u201d\u2019)]*(?=\s+[\"\u201c\u2018(A-Z0-9])")
ENDS_SENTENCE: Final = re.compile(r"[.?!][\"\u201d\u2019)]*$")
INITIAL: Final = re.compile(r"[A-Z]")
ABBREVIATIONS: Final = frozenset(
    {
        "Inc", "Ltd", "Corp", "Co", "No", "Nos", "U.S", "Mr", "Ms", "Dr", "St", "Jan", "Feb",
        "Mar", "Apr", "Jun", "Jul", "Aug", "Sep", "Sept", "Oct", "Nov", "Dec", "L.L.C", "S.A",
        "N.V",
    }
)  # fmt: skip

# An event sentence: an exchange party and an event verb.
PARTY: Final = re.compile(
    r"\b(?:Nasdaq|NASDAQ|NYSE|NYSEAM|Listing Qualifications|Staff|Panel|"
    r"the Exchange(?! Act| Commission)|Listing Rules?|Company Guide|Listed Company Manual|"
    r"Section 802\.01[A-E]|Section 10\d\d)\b"
)
EVENT: Final = re.compile(
    r"\b(?:receiv(?:ed|es|ing)|receipt|notif(?:ied|ying|ies)|inform(?:ed|ing)|"
    r"determin(?:ed|ation)|grant(?:ed|s|ing)|accept(?:ed|s)|approv(?:ed|al)|issued|"
    r"withdr(?:ew|aw|awal|awn)|will be suspended|will file|confirm(?:ed|ing|s)|advis(?:ed|ing)|"
    r"resolved|regain(?:ed|s)|evidenced|maintained)\b",
    re.IGNORECASE,
)

# A retelling opens with one of these, or its event date, the first date written "on Month D,
# YYYY", is more than RETELLING_DAYS before the filing. A date after "dated" is a letter's own.
OPENER: Final = re.compile(r"As previously (?:disclosed|reported|announced)\b", re.IGNORECASE)
EVENT_DATE: Final = re.compile(rf"\b(?:on|On)\s+({'|'.join(MONTHS)})\s+(\d{{1,2}}),?\s+(\d{{4}})")

# A decisive phrase is conditional when one of these comes before it in its sentence. "may" is
# matched in lower case only: "May" and "MAY" are the month.
_MARKERS: Final = (
    "if|unless|until|in the event|should|provided that|could|would|will provide|"
    "there can be no assurance"
)
MARKER: Final = re.compile(rf"\b(?:{_MARKERS})\b", re.IGNORECASE)
MAY: Final = re.compile(r"\bmay\b")
MARKER_LENGTH: Final = max(map(len, _MARKERS.split("|")))  # the most characters a marker has

# The decisive phrases of each outcome. The order of these is the precedence: a delisting step,
# then a deficiency, then regained compliance. After the stems withdr, commence, initiate and grant
# at most 20 letters may follow, so that one long word that repeats a stem is read in linear time.
# A word with more letters than that after its stem does not count, and no such word exists.
STEP: Final = re.compile(
    r"determined to delist|determination to delist|Staff Determination|delisting determination|"
    r"additional basis for delisting|Delisting Notice|"
    r"withdr\w{0,20} (?:of )?its request for (?:a |the )?(?:Nasdaq )?[Hh]earing|will be suspended|"
    r"will file a Form 25|(?:commence|initiate)\w{0,20} (?:suspension and )?delisting "
    r"(?:procedures|proceedings)"
)
PANEL: Final = re.compile(
    r"Panel (?:issued|has determined|determined|granted)|Hearings Panel issued|"
    r"decision (?:issued by|of) the (?:Nasdaq )?Hearings Panel|Grants .{0,60}Continued Listing"
)
PANEL_CONDITION: Final = re.compile(r"subject to|conditions?\b", re.IGNORECASE)
DEFICIENCY: Final = re.compile(
    r"not in compliance|no longer (?:meets|complies|satisfies|in compliance)|"
    r"does not (?:currently )?(?:comply|meet|satisfy)|did not (?:meet|comply|satisfy)|"
    r"failed to (?:meet|maintain|satisfy|comply)|below compliance|"
    r"is below (?:the )?(?:\w+.s )?continued listing standards?|[Ff]ailure to [Ss]atisfy|"
    r"[Nn][Oo][Nn]-?[Cc][Oo][Mm][Pp][Ll][Ii][Aa][Nn][Cc][Ee] (?:[Nn][Oo][Tt][Ii][Cc][Ee]|"
    r"[Nn]otification)|[Dd]eficiency (?:[Nn]otices?|[Nn]otifications?|[Ll]etters?)|"
    r"(?:received|grant\w{0,20}|approved) (?:the Company |our |its )?(?:an? )?(?:additional )?"
    r"(?:\w+[- ]calendar[- ]day )?(?:extension|exception)|"
    r"accepted (?:the Company.s |its )?(?:compliance )?[Pp]lan|"
    r"approved our application to extend"
)  # an extension, an exception or an accepted plan is a deficiency still open (R5)
REGAINED: Final = re.compile(
    r"\b[Rr]egained (?:\w+ ){0,2}(?:[Ff]ull )?[Cc]ompliance|\bRegains (?:[Ff]ull )?Compliance|"
    r"evidenced compliance|determined that the Company complies|"
    r"resolved the continued listing deficiency|maintained compliance"
)
