from __future__ import annotations

from typing import Final

# The scope note and the field texts of list_red_flags' result (D82, D84, D87), as approved word
# for word and compared with an independent copy in the tests. Plain ASCII. The IPO header and
# Form 25 lookups are classify_pathway's own views, with their own texts (D80, D81); the 6-K
# notice search's are in notices_text.py, and the auditor-change and going-concern searches' in
# warnings_text.py. The abandonment searches' are in abandonment_text.py (D96).
SCOPE_NOTE: Final = (
    "Flags and context are read from the SEC's submissions record (form types, dates, report "
    "periods and 8-K items), where needed one SEC filing header (CIKs and SIC codes only), up to "
    "three Form 25s (the classes each removed and the rule box it marks), and up to three EDGAR "
    "full-text searches with the documents they find: a company's 6-Ks for exchange notices (up to "
    "20 read) and auditor changes (up to 10), and its 6-Ks and annual reports for going-concern "
    "doubt (up to 6 and 3), each read by fixed rules and quoted by the sentence it rests on. Up to "
    "three more full-text searches ask whether an SEC order declared one of its registrations "
    "abandoned: whether one matches, never its text. None of it is verified by ListingLens. A flag "
    "is a cited filing worth reading, not a finding of wrongdoing. This output is a risk signal, "
    "not investment advice and not a recommendation to buy or sell any security."
)

# ListRedFlagsResult
RESULT_SCOPE_NOTE: Final = "What the flags are read from, and what they are not."
CUTOFF: Final = (
    "Today in UTC, the last day read. Always equal to evaluated_on, because no tool takes a date."
)
WINDOW: Final = "The three years the flags are counted over."
FLAGS: Final = "Every red flag dated in the window, newest first. Never capped."
FLAG_COUNTS: Final = (
    "Each of the thirteen flag kinds, in a fixed order, with its count in the window and before "
    "it, zeros included, and whether it was looked for. A zero means the kind was looked for and "
    "not found, with two exceptions. A company filing as a foreign issuer files no 8-Ks and one "
    "filing as a domestic issuer no 6-Ks, so those kinds cannot appear for it. A company with no "
    "6-K by the cutoff is never searched for the 6-K kinds, nor one with no 6-K or annual report "
    "for going_concern_doubt, nor one with no abandonment_lookups for registration_abandoned. A "
    "searched kind counts only the documents read, and its search shows any matched but not read, "
    "except that registration_abandoned counts the SEC orders its searches matched, which are "
    "never read. Where looked_for is false, a search for the kind failed or was not made, so its "
    "zeros mean not looked for and a count above zero may be short."
)
HISTORY: Final = (
    "Flags dated before the window, newest first, at most ten; flag_counts counts every one. "
    "Listed, never counted in the window."
)
HISTORY_OMITTED: Final = (
    "How many flags before the window flag_counts counts but history does not cite."
)
CONTEXT: Final = (
    "Each of the eight context kinds, in a fixed order: filings counted and cited but never "
    "flagged, because the record cannot tell a routine one from a warning, because a notice was "
    "filed within ten days of a Form 25 it belongs to, or because a filing reports regained "
    "compliance or an alleviated going-concern doubt."
)
DEADLINES: Final = (
    "How the annual-report deadlines were checked; each one missed is a missed_annual_report flag."
)
IPO_HEADER_LOOKUP: Final = (
    "The SEC header of the IPO registration statement, asked for only because it decides which "
    "Form 25 is read, as in classify_pathway."
)
FORM25_LOOKUPS: Final = (
    "Each Form 25 read, the same ones classify_pathway reads: the Form 25 that would otherwise "
    "make the company delisted, in filing order. At most three are fetched and read, and the "
    "next one after three shows as limit_reached, unread. One read as a class removal marked "
    "12d2-2(b) is an exchange_struck_class flag; every other is either the company's delisting, "
    "which is an outcome, or a routine class removal, and is never a flag. Empty when none would."
)
ABANDONMENT_LOOKUPS: Final = (
    "Each registration searched for an SEC order declaring it abandoned, as in classify_pathway: "
    "the same searches, made in both tools. Empty when none is."
)
MENTIONS: Final = (
    "Each 6-K read that announces no deficiency notice, delisting step or regained compliance, "
    "newest first, every one listed: a press release or cover that only mentions a search phrase, "
    "or a contract or other exhibit, which is never read as a notice. Never a flag, and never "
    "counted in flag_counts."
)
NOTICE_SEARCH: Final = (
    "The EDGAR full-text search of the company's 6-Ks for exchange notices, and what was done with "
    "each 6-K it matched."
)
AUDITOR_SEARCH: Final = (
    "The EDGAR full-text search of the company's 6-Ks for an auditor change, and what was done "
    "with each document it matched."
)
GOING_CONCERN_SEARCH: Final = (
    "The EDGAR full-text search of the company's 6-Ks and annual reports for going-concern doubt, "
    "and what was done with each document it matched."
)
AUDITOR_NOTE: Final = (
    "Set when an auditor change is flagged (reported_auditor_change or auditor_change, in the "
    "window or before it) and the record shows a business address in China or Hong Kong, or "
    "foreign-issuer forms with the filer category Non-accelerated filer. Otherwise null. It "
    "changes no severity, count or score."
)

# FlagWindowView
FIRST_DAY: Final = "The first day counted: the day after the cutoff's date three years earlier."
LAST_DAY: Final = "The last day counted: the cutoff."

# FlagView
FLAG_KIND: Final = (
    "listing_notice (8-K item 3.01: notice of delisting or failure to satisfy a continued listing "
    "rule or standard, or transfer of listing, an item that also covers routine notices, so read "
    "the filing), non_reliance (item 4.02: issued financial statements can no longer be relied "
    "on), bankruptcy (item 1.03: bankruptcy or receivership), missed_annual_report (no annual "
    "report for a fiscal year by the most lenient deadline the rules allow, and when the record "
    "then falls silent, only that first missed year is flagged), exchange_struck_class (a Form 25 "
    "marked 12d2-2(b) that removed only a class other than the common equity), "
    "exchange_deficiency_notice (a 6-K press release or cover announcing that an exchange told the "
    "company it does not meet a listing rule or standard, or granted it an extension or an "
    "exception, or accepted its plan to regain compliance), exchange_delisting_step (a 6-K "
    "announcing a step toward delisting: a staff determination to delist, a hearings panel "
    "decision unless it finds the company in compliance with no new condition, a suspension, or a "
    "Form 25 the exchange will file), late_filing_notice (NT 10-K, NT 10-Q or NT 20-F), "
    "auditor_change (item 4.01: change in the certifying accountant), obligation_triggered (item "
    "2.04: an event that accelerates or increases a financial obligation), reported_auditor_change "
    "(a 6-K reporting that the company's auditor was dismissed, resigned, declined to stand or was "
    "replaced, the change Regulation S-K Item 304 and Form 20-F Item 16F describe), "
    "registration_abandoned (an SEC order declared one of the company's registrations abandoned "
    "under Rule 479, found by full-text search and never read) or going_concern_doubt (a 6-K or "
    "annual report stating substantial doubt about the company's ability to continue as a going "
    "concern, in an auditor's report under PCAOB AS 2415 or in the company's own words under FASB "
    "ASC 205-40)."
)
SEVERITY: Final = (
    "high for listing_notice, non_reliance, bankruptcy, missed_annual_report, "
    "exchange_struck_class, exchange_deficiency_notice, exchange_delisting_step, "
    "going_concern_doubt and registration_abandoned. Medium for late_filing_notice, "
    "auditor_change, reported_auditor_change and obligation_triggered. Fixed by kind, and nothing "
    "is scored."
)
ON: Final = (
    "The date the flag is counted by: its filing's date, or for missed_annual_report the "
    "deadline that passed."
)
FLAG_FILING: Final = (
    "The filing, cited to the company's submissions record; for missed_annual_report, the latest "
    "annual report for a fiscal year before the one missed. For registration_abandoned, the SEC "
    "order."
)
ITEM: Final = (
    "The 8-K item for listing_notice, non_reliance, bankruptcy, auditor_change and "
    "obligation_triggered, otherwise null. An 8-K with two of these items gives two flags."
)
PERIOD: Final = (
    "For late_filing_notice, the period of the late report as the notice states it, or null. For "
    "missed_annual_report, the end of the fiscal year missed. For going_concern_doubt, the annual "
    "report's period, or null for a 6-K. Otherwise null."
)
REPORT: Final = (
    "For missed_annual_report, the annual report for that fiscal year when it came after the "
    "deadline and by the cutoff, and null when it had not come; otherwise null."
)
FLAG_QUOTE: Final = (
    "For exchange_deficiency_notice, exchange_delisting_step, reported_auditor_change and "
    "going_concern_doubt, the sentence of the document read that decides the flag, or, when that "
    "sentence is longer than 300 characters, the part of it in whole words, at most 300, that "
    "holds its decisive phrase: a passage quote for the last two kinds and a text quote otherwise. "
    "Null for every other kind."
)
DETAIL: Final = (
    "For reported_auditor_change: dismissed (the company dismissed the auditor or did not "
    "re-appoint it), resigned (the auditor resigned, declined to stand or chose not to stand "
    "again), or not_stated (the sentence does not say who ended the engagement, or says both). For "
    "going_concern_doubt: auditor_report (in an auditor's report) or company (in the company's own "
    "words). Otherwise null."
)
AUDITOR_LETTER: Final = (
    "For reported_auditor_change, the outgoing auditor's letter (an EX-16 exhibit) the auditor "
    "search matched in the same filing, by document name, never read. Otherwise null."
)
FILE_NUMBERS: Final = (
    "For registration_abandoned, the SEC file number of each registration the order was found for, "
    "oldest first. Each search matched the order's document on the words declared abandoned and "
    "that number, and its text is never read, so a number the order only mentions would be listed "
    "too. Otherwise empty."
)

# FlagCountView
COUNT_KIND: Final = "The flag kind, as in flags."
COUNT_SEVERITY: Final = "Its fixed severity."
IN_WINDOW: Final = "How many are dated in the window."
BEFORE_WINDOW: Final = "How many are dated before it."
LOOKED_FOR: Final = (
    "False only when a search for the kind failed or was not made: notice_search unavailable for "
    "exchange_deficiency_notice and exchange_delisting_step, auditor_search unavailable for "
    "reported_auditor_change, going_concern_search unavailable for going_concern_doubt, and any of "
    "abandonment_lookups unavailable or limit_reached for registration_abandoned. Its zeros then "
    "mean not looked for. Only registration_abandoned can then have a count above zero: the orders "
    "its other searches found, so there may be more. True otherwise."
)

# ContextKindView
CONTEXT_KIND: Final = (
    "officer_change (8-K item 5.02: a director or officer leaves, is appointed or is paid, and the "
    "record does not say which), amended_periodic_report (10-K/A, 10-Q/A, 20-F/A, 40-F/A, 10KSB/A "
    "or 10QSB/A), comment_letter (an SEC staff comment letter, form UPLOAD), comment_response (the "
    "company's reply, form CORRESP), listing_notice_matched (an 8-K item 3.01 filed within ten "
    "days of an exchange transfer's Form 25, of a Form 25 read as a class removal marked "
    "12d2-2(a), or of the company's own delisting), exchange_notice_matched (a 6-K deficiency "
    "notice or delisting step filed within ten days of one of the same Form 25s), "
    "regained_compliance (a 6-K announcing that the company regained compliance, which never "
    "cancels an earlier flag) or going_concern_alleviated (a 6-K or annual report stating that "
    "substantial doubt about the company's ability to continue as a going concern was alleviated, "
    "which never cancels a flag, and which, when the same document also states the doubt, quotes "
    "the alleviation beside that flag)."
)
CITED: Final = "The latest in the window, newest first, at most five."
OMITTED: Final = "How many in the window are counted but not cited."

# ContextEntryView
ENTRY_FILING: Final = "The filing, cited to the company's submissions record."
MATCHED: Final = (
    "For listing_notice_matched and exchange_notice_matched, the Form 25 it was filed within ten "
    "days of, and otherwise null."
)
MATCHED_BY: Final = (
    "For listing_notice_matched and exchange_notice_matched: exchange_transfer, class_removal "
    "(marked 12d2-2(a)) or own_delisting, and otherwise null."
)
ENTRY_QUOTE: Final = (
    "For exchange_notice_matched, regained_compliance and going_concern_alleviated, the sentence "
    "of the document read that decides the entry, or, when that sentence is longer than 300 "
    "characters, the part of it in whole words, at most 300, that holds its decisive phrase. Null "
    "for every other kind."
)

# DeadlinesView
STATUS: Final = (
    "computed: the deadlines were checked. no_annual_report: the record holds no annual report "
    "by the cutoff, so none is checked. forty_f_filer: the company has filed a 40-F, whose "
    "deadline is not computed. no_deciding_filing: the record does not show whether it files as "
    "a domestic or a foreign issuer. Quarterly deadlines are never computed."
)
SIDE: Final = (
    "The deadline used. domestic_forms: 90 days after the fiscal year end, the longest for a "
    "10-K. foreign_issuer_forms: four months after it, or six for a fiscal year ending before "
    "2011-12-15; a company that has filed both ways gets this one. Either way 15 days are added "
    "for a late-filing notice (Rule 12b-25), whether or not one was filed, 45 days when the "
    "deadline fell from 2020-03-01 to 2020-07-01 (the SEC's COVID-19 relief), and 14 days for "
    "weekends, holidays and fiscal years of 52 or 53 weeks. A year is checked once its deadline "
    "is before the cutoff. Null unless computed."
)
FISCAL_YEAR_END: Final = (
    "The month and day the fiscal year ends, MM-DD, from the period of the latest annual report; "
    "null unless computed."
)
FIRST_ANNUAL_REPORT: Final = (
    "The first annual report (10-K, 10-K405, 10KSB, 10-KT or 20-F). Only fiscal years ending "
    "after its period are checked, so it is never a miss itself. Null when there is none."
)
LATEST_ANNUAL_REPORT: Final = (
    "The latest annual report filed by the cutoff; null when there is none."
)
CYCLE_CHANGES: Final = (
    "Annual reports that changed the cycle: a transition report (10-KT) or one whose fiscal year "
    "ends on another day. The change itself, and any later year of the old cycle, are not "
    "checked."
)
YEARS_CHECKED: Final = (
    "How many fiscal years were checked: those whose deadline is before the cutoff, up to the "
    "one that stopped the checking."
)
NEXT_DEADLINE: Final = (
    "The deadline of the next fiscal year not yet checked; null when stopped_by is set or when "
    "the deadlines were not computed."
)
STOPPED_BY: Final = (
    "Why no later deadline is checked, or null when nothing stops them. form_15: a Form 15 by "
    "the cutoff; no deadline on or after its date is checked. record_silent: a fiscal year was "
    "missed, its report had not come by the cutoff, and the record holds none of the company's "
    "own filings after that deadline (a periodic report, an 8-K, a 6-K or a late-filing notice; "
    "filings about it by others do not count), so that year is flagged and no later one is "
    "checked. The record cannot tell a merger from a company that went dark. Silence is judged "
    "as of the cutoff, so a company that files again is checked again."
)

# StopView
STOP_KIND: Final = "form_15 or record_silent, as in stopped_by."
STOP_FILING: Final = (
    "For form_15, the Form 15; for record_silent, the company's last own filing by the cutoff. "
    "Cited to the company's submissions record."
)
