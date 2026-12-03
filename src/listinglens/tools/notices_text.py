from __future__ import annotations

from typing import Final

# The field texts of list_red_flags' 6-K notice search and mentions (D84), as approved word for
# word and compared with an independent copy in the tests. Plain ASCII. The lookup's error text
# is route_text.LOOKUP_ERROR, D80's.

# MentionView
MENTION_FILING: Final = "The 6-K, cited to the company's submissions record."
MENTION_QUOTE: Final = (
    "The sentence where a search phrase is found, or, when that sentence is longer than 300 "
    "characters, the part of it in whole words, at most 300, that holds the phrase."
)

# NoticeSearchView
SEARCH_STATUS: Final = (
    "not_needed: the record holds no 6-K by the cutoff, so there was nothing to search. read: the "
    "search ran. unavailable: it failed, so no 6-K was read, and the two 6-K flag kinds were not "
    "looked for."
)
TRUNCATED: Final = (
    "True when the search filled its window of 300 documents. EFTS ranks hits by relevance, not by "
    "date, so matching 6-Ks of any date may be missing."
)
MATCHED: Final = "How many of the company's 6-Ks on or before the cutoff the search matched."
READ: Final = (
    "How many of them were fetched and read, newest first, at most 20, including any listed as "
    "not_read."
)
LIMIT_REACHED: Final = "How many matched 6-Ks were older than the 20 read, and so never read."
NOT_IN_RECORD: Final = (
    "How many search hits name a filing the company's record does not hold on or before the "
    "cutoff, such as another company's. Never read."
)
TEXT_RULES: Final = (
    "The version of the rules that made each document read into text, or null when none was read."
)
READING_RULES: Final = (
    "The version of the rules that read each document's outcome and chose its quote, or null when "
    "none was read."
)
NOTICE_LOOKUPS: Final = (
    "Each 6-K not read to an outcome: every one unavailable or not_read, the newest ten "
    "limit_reached, and the first ten by accession number of the search hits not in the record. "
    "The counts above are whole."
)

# NoticeLookupView
LOOKUP_STATUS: Final = (
    "limit_reached: older than the 20 read. unavailable: its document could not be fetched. "
    "not_read: fetched but not read, for the reason in not_read. not_in_record: a search hit the "
    "company's record does not hold, never read."
)
LOOKUP_FILING: Final = (
    "The 6-K, cited to the company's submissions record, or null for not_in_record."
)
LOOKUP_ACCESSION: Final = "For not_in_record, the hit's accession number, and otherwise null."
LOOKUP_DOCUMENT: Final = (
    "For unavailable and not_read, the document chosen to read, and otherwise null."
)
LOOKUP_NOT_READ: Final = (
    "For not_read: not_text (not an HTML or text document), not_utf8 (not UTF-8 text) or no_phrase "
    "(none of the search phrases is in its text as read). Otherwise null."
)
