"""The field texts of list_red_flags' auditor-change and going-concern searches, their mentions,
lookups and passage quotes, and the auditor note (D87), typed here a second time from the plan's
drafts and the architect's rulings, final as ruled (plain ASCII apostrophes), so a changed word in
the source fails the comparison. They are deliberately not imported from the code under test.
The keys a passage quote shares with a text quote, and the counts a search shares with the notice
search, are D84's and D81's typed copies."""

from __future__ import annotations

from tests.notices_texts import NOTICES_FIELDS
from tests.removal_texts import REMOVAL_FIELDS

NOTE_TEXT = (
    "The SEC's record shows the facts listed here: a business address in China or Hong Kong, or "
    "foreign-issuer forms with the filer category Non-accelerated filer, a category that covers "
    "smaller companies, newly public ones and companies with no public float. For such an issuer "
    "an auditor change can be a warning sign, worth reading closely for who ended the engagement "
    "and why. This note changes no severity, count or score."
)
_QUOTE = {key: REMOVAL_FIELDS[f"QuoteView.{key}"] for key in ("cik", "accession_no")}
_QUOTE |= {key: REMOVAL_FIELDS[f"QuoteView.{key}"] for key in ("document_name", "anchor_text")}
_SHARED = {
    key: NOTICES_FIELDS[f"NoticeSearchView.{key}"]
    for key in ("error", "truncated", "not_in_record", "text_rules", "reading_rules")
}
_COUNTS = _SHARED | {
    "matched": "How many documents of the company's filings on or before the cutoff the search "
    "matched and may read: never an outgoing auditor's letter, nor in the auditor search another "
    "exhibit of a filing whose cover or press release matched.",
    "read": "How many were fetched and read, newest filing first and each filing's in a fixed "
    "order, including any listed as not_read. Every document tried counts against the limit, read "
    "or unavailable: 10 for auditor changes, and 6 6-K documents and 3 annual reports for "
    "going-concern doubt.",
    "after_decision": "How many were left unread because their filing had already decided: an "
    "earlier document of the same filing reported the change or stated the doubt.",
    "limit_reached": "How many were never fetched because the limit was reached.",
    "readings": "How many filings were read to one reading: the first of their documents to "
    "decide, or else the first read.",
    "mentions": "The newest three filings read to neither a flag nor context, each with its "
    "reason and quote. mentions_omitted counts the rest. Never flags.",
    "mentions_omitted": "How many more filings read to a mention are counted but not listed.",
    "lookups": "Each document not read to a reading: every one unavailable, each filing whose "
    "reading is not_read, the newest ten limit_reached, and the first ten by accession number of "
    "the search hits not in the record. The counts above are whole.",
}
_VIEWS = {
    "PassageQuoteView": _QUOTE
    | {
        "kind": "Always passage: a verbatim span of the text of one passage of a document, the "
        "passage given by its raw bytes.",
        "section_label": "The part of the document it is from: Auditor change in the auditor "
        "search, Going concern in the going-concern search.",
        "byte_start": "Where the passage starts in the document's raw bytes. Those bytes to "
        "byte_end, decoded and read under the text rules, are the text char_start and char_end "
        "count in.",
        "byte_end": "Where the passage ends in the document's raw bytes.",
        "char_start": "Where the quote starts in the passage's text as read, in characters.",
        "char_end": REMOVAL_FIELDS["QuoteView.char_end"],
    },
    "WarningMentionView": {
        "filing": "The filing, cited to the company's submissions record.",
        "reason": "Why it gives no flag. Auditor search: ratification (an auditor ratified or "
        "re-appointed), retelling (a change told again, or more than 90 days old), conditional (a "
        "change that may happen), not_announcing (an exhibit that is neither the cover nor a press "
        "release), letter (an outgoing auditor's letter) or no_change (no change reported). "
        "Going-concern search: hypothetical (a doubt that could arise), negated (a doubt denied), "
        "described (the doubt defined), earlier_report (an earlier year's or an outgoing auditor's "
        "report) or no_doubt (none about the company).",
        "quote": "The sentence the reason rests on, or, when that sentence is longer than 300 "
        "characters, the part of it in whole words, at most 300, that holds its phrase.",
        "auditor_letter": "In the auditor search, the outgoing auditor's letter (an EX-16 "
        "exhibit) it matched in the same filing, by document name, never read. Otherwise null.",
    },
    "WarningLookupView": {
        "status": "limit_reached: never fetched, the limit reached. unavailable: its document "
        "could not be fetched. not_read: fetched but not read, for the reason in not_read. "
        "not_in_record: a search hit the company's record does not hold, never read.",
        "filing": "The filing, cited to the company's submissions record, or null for "
        "not_in_record.",
        "accession_no": NOTICES_FIELDS["NoticeLookupView.accession_no"],
        "document": "For limit_reached, unavailable and not_read, the document, and otherwise "
        "null.",
        "error": NOTICES_FIELDS["NoticeLookupView.error"],
        "not_read": "For not_read: not_text (not an HTML or text document), not_utf8 (not UTF-8 "
        "text), no_phrase (no sentence read holds the search's words) or too_many_passages (more "
        "than 100 passages). Otherwise null.",
    },
    "AuditorSearchView": _COUNTS
    | {
        "status": "not_needed: the record holds no 6-K by the cutoff. read: the search ran. "
        "unavailable: it failed, so no document was read and reported_auditor_change was not "
        "looked for.",
    },
    "GoingConcernSearchView": _COUNTS
    | {
        "status": "not_needed: the record holds no 6-K or annual report by the cutoff. read: the "
        "search ran. unavailable: it failed, so no document was read and going_concern_doubt was "
        "not looked for.",
        "alleviations_beside": "How many going_concern_alleviated entries quote an alleviation "
        "beside a going_concern_doubt flag of the same filing.",
    },
    "NoteFactView": {
        "fact": "business_address, filer_category or filer_forms.",
        "value": "The fact as the record gives it: the place code, the category part, or "
        "foreign_issuer_forms.",
        "cite": "Where it is in the SEC's record: the field, or for filer_forms the latest "
        "deciding filing on or before the cutoff.",
    },
    "AuditorNoteView": {
        "text": "What the note says, the same for every company it is set for.",
        "covers": "How many auditor-change flags the note covers: reported_auditor_change and "
        "auditor_change, in the window and before it.",
        "facts": "The record facts it rests on, each cited: business_address (F4 China or K3 Hong "
        "Kong, in either of the record's two place fields), and filer_category with filer_forms "
        "(Non-accelerated filer, filing foreign-issuer forms).",
    },
}
# Every field text, keyed "View.field".
WARNINGS_FIELDS = {
    f"{view}.{field}": text for view, fields in _VIEWS.items() for field, text in fields.items()
}
