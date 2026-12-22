from __future__ import annotations

from typing import Final

# The definitions of the flags, the deadline check and the searches on a v2 page (D88, ruling 20),
# approved by Austin word for word. A flag's kind has one text, used for the three fields that name
# a kind (a flag, a count of one kind and a search's kinds not looked for), so the Terms section
# shows it once.
FLAG_FIELDS: Final = ("flag.flag", "count.flag", "search.kinds_not_looked_for")
FLAG_KINDS: Final[dict[str, str]] = {
    "listing_notice": (
        "Of a flag, 8-K item 3.01: notice of delisting or failure to satisfy a continued "
        "listing rule or standard, or transfer of listing, an item that also covers routine "
        "notices, so read the filing."
    ),
    "non_reliance": (
        "Of a flag, 8-K item 4.02: issued financial statements can no longer be relied on."
    ),
    "bankruptcy": ("Of a flag, 8-K item 1.03: bankruptcy or receivership."),
    "missed_annual_report": (
        "Of a flag: no annual report for a fiscal year by the most lenient deadline the rules "
        "allow, and when the record then falls silent, only that first missed year is flagged."
    ),
    "exchange_struck_class": (
        "Of a flag: a Form 25 marked 12d2-2(b) that removed only a class other than the common "
        "equity."
    ),
    "exchange_deficiency_notice": (
        "Of a flag: a 6-K press release or cover announcing that an exchange told the company "
        "it does not meet a listing rule or standard, or granted it an extension or an "
        "exception, or accepted its plan to regain compliance."
    ),
    "exchange_delisting_step": (
        "Of a flag: a 6-K announcing a step toward delisting: a staff determination to delist, "
        "a hearings panel decision unless it finds the company in compliance with no new "
        "condition, a suspension, or a Form 25 the exchange will file."
    ),
    "going_concern_doubt": (
        "Of a flag: a 6-K or annual report stating substantial doubt about the company's "
        "ability to continue as a going concern, in an auditor's report under PCAOB AS 2415 or "
        "in the company's own words under FASB ASC 205-40."
    ),
    "registration_abandoned": (
        "Of a flag: an SEC order declared one of the company's registrations abandoned under Rule "
        "479, found by an EDGAR full-text search and never read."
    ),
    "late_filing_notice": (
        "Of a flag: a notice that a periodic report will be filed late (NT 10-K, NT 10-Q or NT "
        "20-F)."
    ),
    "auditor_change": ("Of a flag, 8-K item 4.01: change in the certifying accountant."),
    "reported_auditor_change": (
        "Of a flag: a 6-K reporting that the company's auditor was dismissed, resigned, "
        "declined to stand or was replaced, the change Regulation S-K Item 304 and Form 20-F "
        "Item 16F describe."
    ),
    "obligation_triggered": (
        "Of a flag, 8-K item 2.04: an event that accelerates or increases a financial obligation."
    ),
}
_OTHERS: Final[dict[tuple[str, str], str]] = {
    ("flag.severity", "high"): (
        "Of a flag's severity: the higher of the two levels, fixed by the flag's kind. Nothing "
        "is scored."
    ),
    ("flag.severity", "medium"): (
        "Of a flag's severity: the lower of the two levels, fixed by the flag's kind. Nothing "
        "is scored."
    ),
    ("flag.detail", "dismissed"): (
        "Of an auditor change: the company dismissed the auditor or did not re-appoint it."
    ),
    ("flag.detail", "resigned"): (
        "Of an auditor change: the auditor resigned, declined to stand or chose not to stand again."
    ),
    ("flag.detail", "not_stated"): (
        "Of an auditor change: the sentence does not say who ended the engagement, or says both."
    ),
    ("flag.detail", "auditor_report"): (
        "Of where a going-concern doubt is stated: in an auditor's report."
    ),
    ("flag.detail", "company"): (
        "Of where a going-concern doubt is stated: in the company's own words."
    ),
    ("deadlines.status", "computed"): (
        "Of the annual-report deadline check: the deadlines were checked. Quarterly deadlines "
        "are never computed."
    ),
    ("deadlines.status", "no_annual_report"): (
        "Of the annual-report deadline check: the record holds no annual report by the day of "
        "this memo, so none is checked."
    ),
    ("deadlines.status", "forty_f_filer"): (
        "Of the annual-report deadline check: the company has filed a 40-F, whose deadline is "
        "not computed."
    ),
    ("deadlines.status", "no_deciding_filing"): (
        "Of the annual-report deadline check: the record does not show whether it files as a "
        "domestic or a foreign issuer."
    ),
    ("deadlines.stopped_by", "form_15"): (
        "Why no later deadline is checked: the company filed a Form 15 by the day of this "
        "memo, and no deadline on or after its date is checked."
    ),
    ("deadlines.stopped_by", "record_silent"): (
        "Why no later deadline is checked: a fiscal year was missed, its report had not come "
        "by the day of this memo, and the record holds none of the company's own filings after "
        "that deadline, so that year is flagged and no later one is checked. The record cannot "
        "tell a merger from a company that went dark."
    ),
    ("search.search", "notice"): (
        "Of a search: the EDGAR full-text search of the company's 6-Ks for exchange notices."
    ),
    ("search.search", "auditor"): (
        "Of a search: the EDGAR full-text search of the company's 6-Ks for an auditor change."
    ),
    ("search.search", "going_concern"): (
        "Of a search: the EDGAR full-text search of the company's 6-Ks and annual reports for "
        "going-concern doubt."
    ),
    ("search.status", "not_needed"): (
        "Of a search's status: the record holds none of the filings the search reads by the "
        "day of this memo, so there was nothing to search."
    ),
    ("search.status", "read"): ("Of a search's status: the search ran."),
    ("search.status", "unavailable"): (
        "Of a search's status: it failed, so no document was read and its flag kinds were not "
        "looked for."
    ),
}
DEFINITIONS_FLAGS: Final[dict[tuple[str, str], str]] = {
    **{(field, kind): text for field in FLAG_FIELDS for kind, text in FLAG_KINDS.items()},
    **_OTHERS,
}
