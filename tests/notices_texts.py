"""The field texts of list_red_flags' 6-K notice search and mentions (D84), typed here a second
time from the approved rulings (plain ASCII apostrophes), so a changed word in the source fails
the comparison. They are deliberately not imported from the code under test."""

from __future__ import annotations

_ERROR = (
    "Why the lookup was unavailable, or null: filing_not_found, company_not_found, "
    "malformed_payload, upstream_error, rate_limited, response_too_large or too_many_redirects."
)

_VIEWS = {
    "MentionView": {
        "filing": "The 6-K, cited to the company's submissions record.",
        "quote": "The sentence where a search phrase is found, or, when that sentence is longer "
        "than 300 characters, the part of it in whole words, at most 300, that holds the phrase.",
    },
    "NoticeSearchView": {
        "status": "not_needed: the record holds no 6-K by the cutoff, so there was nothing to "
        "search. read: the search ran. unavailable: it failed, so no 6-K was read, and the two "
        "6-K flag kinds were not looked for.",
        "truncated": "True when the search filled its window of 300 documents. EFTS ranks hits by "
        "relevance, not by date, so matching 6-Ks of any date may be missing.",
        "matched": "How many of the company's 6-Ks on or before the cutoff the search matched.",
        "read": "How many of them were fetched and read, newest first, at most 20, including any "
        "listed as not_read.",
        "limit_reached": "How many matched 6-Ks were older than the 20 read, and so never read.",
        "not_in_record": "How many search hits name a filing the company's record does not hold "
        "on or before the cutoff, such as another company's. Never read.",
        "text_rules": "The version of the rules that made each document read into text, or null "
        "when none was read.",
        "reading_rules": "The version of the rules that read each document's outcome and chose "
        "its quote, or null when none was read.",
        "notice_lookups": "Each 6-K not read to an outcome: every one unavailable or not_read, "
        "the newest ten limit_reached, and the first ten by accession number of the search hits "
        "not in the record. The counts above are whole.",
    },
    "NoticeLookupView": {
        "status": "limit_reached: older than the 20 read. unavailable: its document could not be "
        "fetched. not_read: fetched but not read, for the reason in not_read. not_in_record: a "
        "search hit the company's record does not hold, never read.",
        "filing": "The 6-K, cited to the company's submissions record, or null for not_in_record.",
        "accession_no": "For not_in_record, the hit's accession number, and otherwise null.",
        "document": "For unavailable and not_read, the document chosen to read, and otherwise "
        "null.",
        "not_read": "For not_read: not_text (not an HTML or text document), not_utf8 (not UTF-8 "
        "text) or no_phrase (none of the search phrases is in its text as read). Otherwise null.",
    },
}
_VIEWS["NoticeSearchView"]["error"] = _ERROR
_VIEWS["NoticeLookupView"]["error"] = _ERROR
# Every field text, keyed "View.field".
NOTICES_FIELDS = {
    f"{view}.{field}": text for view, fields in _VIEWS.items() for field, text in fields.items()
}
