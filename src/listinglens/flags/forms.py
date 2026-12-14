from __future__ import annotations

from datetime import date
from typing import Final

from listinglens.domain.removal import Provision
from listinglens.routes import forms as route_forms

# The forms, 8-K items and Rule 12d2-2 boxes the flags layer reads (D82), as EDGAR and the Form 25
# spell them. The one file in flags/ that holds such literals; the 8-K, the Form 25s, the Form 15s
# and the periodic reports are the route layer's own (routes/forms.py), read from there.
ITEMS_RENUMBERED: Final = date(2004, 8, 23)  # Release 33-8400's items: no earlier 8-K is read
LISTING_NOTICE: Final = "3.01"  # notice of delisting or failure to satisfy a listing rule
NON_RELIANCE: Final = "4.02"  # non-reliance on previously issued financial statements
BANKRUPTCY: Final = "1.03"  # bankruptcy or receivership
AUDITOR_CHANGE: Final = "4.01"  # change in the certifying accountant
OBLIGATION_TRIGGERED: Final = "2.04"  # triggering events that accelerate or increase an obligation
OFFICER_CHANGE: Final = "5.02"  # a director or officer leaves, joins or is paid
LATE_NOTICES: Final = frozenset({"NT 10-K", "NT 10-Q", "NT 20-F"})  # an /A of one never counts
AMENDED_PERIODIC: Final = frozenset({"10-K/A", "10-Q/A", "20-F/A", "40-F/A", "10KSB/A", "10QSB/A"})
COMMENT_LETTER: Final = "UPLOAD"  # an SEC staff comment letter
COMMENT_RESPONSE: Final = "CORRESP"  # the company's response
ANNUAL: Final = frozenset({"10-K", "10-K405", "10KSB", "20-F"})  # an /A never counts
TRANSITION: Final = frozenset({"10-KT"})
FORTY_F: Final = "40-F"  # its deadline is not computed
FOREIGN_CURRENT: Final = "6-K"  # also the one form the 6-K notice search asks for (D84)
PRESS_RELEASE: Final = "EX-99"  # a 6-K's press release exhibit, EX-99 or EX-99.n
# The phrases a 6-K notice search asks for, each quoted and joined by OR (D84): Nasdaq's, NYSE's
# (Section 802.01), NYSE American's (Sections 1003, 1007 and 1009) and the wording all three use.
# EFTS matches whole tokens, so a plural, a section's letter or an apostrophe needs its own phrase.
NOTICE_PHRASES: Final = (
    "minimum bid price",
    "Listing Qualifications",
    "Market Value of Publicly Held Shares",
    "Staff Determination",
    "delisting determination",
    "Hearings Panel",
    "continued listing requirement",
    "continued listing standard",
    "continued listing standards",
    "regained compliance",
    "Section 802.01B",
    "Section 802.01C",
    "Section 802.01E",
    "Section 1003",
    "Section 1007",
    "Section 1009",
)
# The phrases of the 6-K auditor-change search (D87), each quoted and joined by OR: Item 304's own
# wording, the change itself in its usual words, a declined re-appointment, and the outgoing
# auditor's letter (an EX-16 exhibit, matched so it can be shown, never read).
AUDITOR_PHRASES: Final = (
    "accounting principles or practices",
    "reportable event",
    "reportable events",
    "change of auditor",
    "change of auditors",
    "change in auditor",
    "change in auditors",
    "change in certifying accountant",
    "certifying accountant",
    "change of independent registered public accounting firm",
    "change in independent registered public accounting firm",
    "new independent registered public accounting firm",
    "declined to stand",
    "decline to stand",
    "we agree with the statements",
)
AUDITOR_LETTER: Final = "EX-16"  # the outgoing auditor's letter, EX-16 or EX-16.n
# The going-concern search (D87): both phrases, each quoted and joined by a space, which EFTS reads
# as AND, over the company's 6-Ks and annual reports (ANNUAL above; an amendment is never read).
GOING_CONCERN_PHRASES: Final = ("substantial doubt", "going concern")
# The auditor note's record facts (D87 commit 3, ruling 7): the SEC's place codes for China and
# Hong Kong, in either of the record's two place fields, and the filer category part that, with
# foreign-issuer forms, marks an issuer too.
CHINA_CODES: Final = frozenset({"F4", "K3"})
NON_ACCELERATED: Final = "Non-accelerated filer"
# The company's own filings, whose absence after a missed deadline is the record falling silent:
# its periodic, annual and transition reports, its 8-Ks and 6-Ks, and its late-filing notices.
# Filings about it by others (a Schedule 13D or 13G, a Form 144, Forms 3 to 5, a 25-NSE) are not.
OWN: Final = (
    route_forms.PERIODIC
    | ANNUAL
    | TRANSITION
    | LATE_NOTICES
    | {route_forms.CURRENT_REPORT, FOREIGN_CURRENT}
)
STRUCK: Final[Provision] = "12d2-2(b)"  # the exchange struck the class under its own rules
REDEEMED: Final[frozenset[Provision]] = frozenset(
    {"12d2-2(a)(1)", "12d2-2(a)(2)", "12d2-2(a)(3)", "12d2-2(a)(4)"}
)
