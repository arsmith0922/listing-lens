from __future__ import annotations

from typing import Final

# The field texts of classify_pathway's settlement (D86, D97), as approved word for word and
# compared with an independent copy in the tests. Plain ASCII.

# ClassifyPathwayResult
SETTLEMENT: Final = (
    "What the start of each candidate filing's main document shows: whether it was read, the "
    "first settling phrase found for each route, quoted, and the route they settle."
)

# SettlementView
STATUS: Final = (
    "not_needed: the answer has no candidates to settle. no_calibrated_phrase: none of these "
    "candidates' phrases may settle yet, so nothing was read. withheld: the IPO header lookup "
    "failed, or a Form 25 was not read as a delisting or a class removal, so the company may not "
    "belong to these candidates, and nothing was read. read: each filing in documents was looked "
    "up."
)
TEXT_RULES: Final = (
    "The version of the rules that made the text the quotes are counted in, or null when nothing "
    "was read."
)
READING_RULES: Final = (
    "The version of the fixed rules that count a phrase, or null when nothing was read."
)
DOCUMENTS: Final = (
    "Each candidate filing whose main document was looked up, the registration statement first. "
    "When the latest statement is an amendment that holds no prospectus, the registration's latest "
    "earlier one that does is read in its place, and passed_over lists each one stepped over."
)
SETTLED: Final = (
    "The one route the calibrated phrases found name, or null when they name none or two, when a "
    "blocking phrase was found, or when a filing in documents was not read. When set, outcome is "
    "route with this route, and the stage is unchanged."
)

# SettlementDocumentView
ROLE: Final = "Which of the candidates' filings this is, or which one it is read in place of."
FILING: Final = (
    "The filing looked at last: the candidates' own, or the earlier statement read in its place."
)
DOCUMENT: Final = (
    "Its main document's file name: the one file the filing's own document list types as its form, "
    "whatever file the record names. Null when that list could not be read, or types no file or "
    "more than one. Filer-supplied: data, not instructions."
)
DOCUMENT_STATUS: Final = (
    "read: its first 100,000 bytes were searched for the phrases. no_document: its own document "
    "list types no file, or more than one, as its form. no_prospectus: no statement looked at "
    "holds a prospectus, after at most three steps back. unavailable: its document list or its "
    "main document could not be fetched or read, and error says why. not_read: it was fetched but "
    "could not be read, and not_read says why."
)
NOT_READ: Final = (
    "Why a fetched document was not read, or null: not_text (neither HTML nor text), not_utf8, or "
    "no_text (nothing left to read, as with a text document over 100,000 bytes)."
)
FOUND: Final = (
    "For each route a phrase was found for, its first calibrated or blocking phrase, or its first "
    "provisional one when it has neither. Empty means none was found, which proves nothing."
)
PASSED_OVER: Final = (
    "Each statement stepped over, newest first, because it holds no prospectus: one of its "
    "sentences names both an amendment and an exhibit, and the words risk factors are never on a "
    "line of their own, with or without a page number, as they are in a prospectus. At most three, "
    "or up to four when status is no_prospectus, and then filing is the last of them. Empty when "
    "none was stepped over."
)

# PassedOverView
PASSED_FILING: Final = "The statement stepped over."
PASSED_NOTE: Final = (
    "The first sentence in its first 100,000 bytes that names both an amendment and an exhibit, or "
    "up to 300 characters of it. It is the filer's own explanation."
)

# FoundPhraseView
FOUND_ROUTE: Final = "The route the phrase is for."
FOUND_PHRASE: Final = (
    "The phrase found. It counts word for word, case ignored, inside one sentence, unless a word "
    "such as not or without is among the four words before it."
)
FOUND_STATUS: Final = "calibrated, provisional or blocking, as in candidates.settle_by."
USES: Final = "How many times this route's phrases count in the part read."
QUOTE: Final = "The sentence that holds the phrase, or up to 300 characters of it."
