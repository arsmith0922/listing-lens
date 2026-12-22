"""Independent copies of the approved v2 term definitions 37 to 67 (D88, commit 5b), and
71 (D96)."""

from __future__ import annotations

from typing import Final

# Typed fresh from the build instruction, never imported from src: each number's field key and
# member, then its text and its length in characters.
KEYS: Final[dict[int, tuple[str, str]]] = {
    37: ("flag.flag", "listing_notice"),
    38: ("flag.flag", "non_reliance"),
    39: ("flag.flag", "bankruptcy"),
    40: ("flag.flag", "missed_annual_report"),
    41: ("flag.flag", "exchange_struck_class"),
    42: ("flag.flag", "exchange_deficiency_notice"),
    43: ("flag.flag", "exchange_delisting_step"),
    44: ("flag.flag", "going_concern_doubt"),
    45: ("flag.flag", "late_filing_notice"),
    46: ("flag.flag", "auditor_change"),
    47: ("flag.flag", "reported_auditor_change"),
    48: ("flag.flag", "obligation_triggered"),
    49: ("flag.severity", "high"),
    50: ("flag.severity", "medium"),
    51: ("flag.detail", "dismissed"),
    52: ("flag.detail", "resigned"),
    53: ("flag.detail", "not_stated"),
    54: ("flag.detail", "auditor_report"),
    55: ("flag.detail", "company"),
    56: ("deadlines.status", "computed"),
    57: ("deadlines.status", "no_annual_report"),
    58: ("deadlines.status", "forty_f_filer"),
    59: ("deadlines.status", "no_deciding_filing"),
    60: ("deadlines.stopped_by", "form_15"),
    61: ("deadlines.stopped_by", "record_silent"),
    62: ("search.search", "notice"),
    63: ("search.search", "auditor"),
    64: ("search.search", "going_concern"),
    65: ("search.status", "not_needed"),
    66: ("search.status", "read"),
    67: ("search.status", "unavailable"),
    71: ("flag.flag", "registration_abandoned"),
}
TEXTS: Final[dict[int, str]] = {
    37: (
        "Of a flag, 8-K item 3.01: notice of delisting or failure to satisfy a continued "
        "listing rule or standard, or transfer of listing, an item that also covers "
        "routine notices, so read the filing."
    ),
    38: "Of a flag, 8-K item 4.02: issued financial statements can no longer be relied on.",
    39: "Of a flag, 8-K item 1.03: bankruptcy or receivership.",
    40: (
        "Of a flag: no annual report for a fiscal year by the most lenient deadline the "
        "rules allow, and when the record then falls silent, only that first missed year "
        "is flagged."
    ),
    41: (
        "Of a flag: a Form 25 marked 12d2-2(b) that removed only a class other than the "
        "common equity."
    ),
    42: (
        "Of a flag: a 6-K press release or cover announcing that an exchange told the "
        "company it does not meet a listing rule or standard, or granted it an extension "
        "or an exception, or accepted its plan to regain compliance."
    ),
    43: (
        "Of a flag: a 6-K announcing a step toward delisting: a staff determination to "
        "delist, a hearings panel decision unless it finds the company in compliance with "
        "no new condition, a suspension, or a Form 25 the exchange will file."
    ),
    44: (
        "Of a flag: a 6-K or annual report stating substantial doubt about the company's "
        "ability to continue as a going concern, in an auditor's report under PCAOB AS "
        "2415 or in the company's own words under FASB ASC 205-40."
    ),
    45: (
        "Of a flag: a notice that a periodic report will be filed late (NT 10-K, NT 10-Q "
        "or NT 20-F)."
    ),
    46: "Of a flag, 8-K item 4.01: change in the certifying accountant.",
    47: (
        "Of a flag: a 6-K reporting that the company's auditor was dismissed, resigned, "
        "declined to stand or was replaced, the change Regulation S-K Item 304 and Form "
        "20-F Item 16F describe."
    ),
    48: (
        "Of a flag, 8-K item 2.04: an event that accelerates or increases a financial obligation."
    ),
    49: (
        "Of a flag's severity: the higher of the two levels, fixed by the flag's kind. "
        "Nothing is scored."
    ),
    50: (
        "Of a flag's severity: the lower of the two levels, fixed by the flag's kind. "
        "Nothing is scored."
    ),
    51: "Of an auditor change: the company dismissed the auditor or did not re-appoint it.",
    52: (
        "Of an auditor change: the auditor resigned, declined to stand or chose not to stand again."
    ),
    53: ("Of an auditor change: the sentence does not say who ended the engagement, or says both."),
    54: "Of where a going-concern doubt is stated: in an auditor's report.",
    55: "Of where a going-concern doubt is stated: in the company's own words.",
    56: (
        "Of the annual-report deadline check: the deadlines were checked. Quarterly "
        "deadlines are never computed."
    ),
    57: (
        "Of the annual-report deadline check: the record holds no annual report by the day "
        "of this memo, so none is checked."
    ),
    58: (
        "Of the annual-report deadline check: the company has filed a 40-F, whose deadline "
        "is not computed."
    ),
    59: (
        "Of the annual-report deadline check: the record does not show whether it files as "
        "a domestic or a foreign issuer."
    ),
    60: (
        "Why no later deadline is checked: the company filed a Form 15 by the day of this "
        "memo, and no deadline on or after its date is checked."
    ),
    61: (
        "Why no later deadline is checked: a fiscal year was missed, its report had not "
        "come by the day of this memo, and the record holds none of the company's own "
        "filings after that deadline, so that year is flagged and no later one is checked. "
        "The record cannot tell a merger from a company that went dark."
    ),
    62: ("Of a search: the EDGAR full-text search of the company's 6-Ks for exchange notices."),
    63: ("Of a search: the EDGAR full-text search of the company's 6-Ks for an auditor change."),
    64: (
        "Of a search: the EDGAR full-text search of the company's 6-Ks and annual reports "
        "for going-concern doubt."
    ),
    65: (
        "Of a search's status: the record holds none of the filings the search reads by "
        "the day of this memo, so there was nothing to search."
    ),
    66: "Of a search's status: the search ran.",
    67: (
        "Of a search's status: it failed, so no document was read and its flag kinds were "
        "not looked for."
    ),
    71: (
        "Of a flag: an SEC order declared one of the company's registrations abandoned under "
        "Rule 479, found by an EDGAR full-text search and never read."
    ),
}
LENGTHS: Final[dict[int, int]] = {
    37: 191,
    38: 81,
    39: 53,
    40: 170,
    41: 93,
    42: 216,
    43: 227,
    44: 215,
    45: 92,
    46: 62,
    47: 181,
    48: 88,
    49: 96,
    50: 95,
    51: 81,
    52: 90,
    53: 87,
    54: 65,
    55: 69,
    56: 104,
    57: 115,
    58: 98,
    59: 113,
    60: 135,
    61: 300,
    62: 83,
    63: 84,
    64: 105,
    65: 132,
    66: 37,
    67: 96,
    71: 144,
}
# The definitions whose words after the context are a tool's own: the constant each sentence comes
# from, one name for every sentence when they share it. ADAPTED ones say the day of this memo
# where the tool says the cutoff.
REUSED: Final[dict[int, tuple[str, ...]]] = {
    37: ("flags_text.FLAG_KIND",),
    38: ("flags_text.FLAG_KIND",),
    39: ("flags_text.FLAG_KIND",),
    40: ("flags_text.FLAG_KIND",),
    41: ("flags_text.FLAG_KIND",),
    42: ("flags_text.FLAG_KIND",),
    43: ("flags_text.FLAG_KIND",),
    44: ("flags_text.FLAG_KIND",),
    46: ("flags_text.FLAG_KIND",),
    47: ("flags_text.FLAG_KIND",),
    48: ("flags_text.FLAG_KIND",),
    51: ("flags_text.DETAIL",),
    52: ("flags_text.DETAIL",),
    53: ("flags_text.DETAIL",),
    54: ("flags_text.DETAIL",),
    55: ("flags_text.DETAIL",),
    56: ("flags_text.STATUS",),
    57: ("flags_text.STATUS",),
    58: ("flags_text.STATUS",),
    59: ("flags_text.STATUS",),
    61: ("flags_text.STOPPED_BY",),
    62: ("flags_text.NOTICE_SEARCH",),
    63: ("flags_text.AUDITOR_SEARCH",),
    64: ("flags_text.GOING_CONCERN_SEARCH",),
    66: ("notices_text.SEARCH_STATUS",),
}
ADAPTED: Final = frozenset({57, 61})
