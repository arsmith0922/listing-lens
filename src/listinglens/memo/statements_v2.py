from __future__ import annotations

from typing import Final

from listinglens.memo.statements import EXCHANGE_NOTE, EXCHANGE_NOTE_ID, SCOPE_NOTE_ID
from listinglens.tools.echo import SCOPE_NOTE

# The statements of a v2 memo (D88, rulings 9 and 17), each under an id that ends in its version,
# approved word for word. The list is fixed for the format, in this order. The flags note is a
# template whose two dates the page fills from the flag window (D71's date words). The auditor note
# is the text of listinglens.tools.warnings_text.NOTE_TEXT, copied because the memo may not import
# that module, and a test holds the copy equal. It is shown exactly when the auditor_note fact
# exists, never because of this list.
AI_DISCLOSURE_V2_ID: Final = "ai_disclosure_v2"
COMPANY_NOTE_ID: Final = "company_note_v1"
FLAGS_NOTE_ID: Final = "flags_note_v1"
AUDITOR_NOTE_ID: Final = "auditor_note_v1"
AI_DISCLOSURE_V2: Final = (
    "A program took every figure from the company's SEC filings and measured each against the "
    "Nasdaq rules, read the exchange's own directory, applied fixed rules to the company's own "
    "filings to find its route to market and its warnings, and cited every fact. An AI model "
    "wrote the sentences below from those facts alone, without seeing any filing text. The "
    "program checked every sentence, put in every value, attached every source and placed every "
    "quote. Passages marked Reading are the model's interpretation, not facts."
)
COMPANY_NOTE: Final = (
    "These facts are as the SEC's record stood on the day of this memo. A company's address, "
    "place of incorporation or filer category may have been different at an earlier date, such "
    "as when it came to market."
)
FLAGS_NOTE: Final = (
    "Fixed rules looked for warnings in the company's own SEC filing record from {first_day} to "
    "{last_day}, and counted any older ones. A flag is a cited filing worth reading, not a "
    "finding of wrongdoing, and finding none does not mean the company is sound. Flags do not "
    "feed the listing standards verdict."
)
AUDITOR_NOTE: Final = (
    "The SEC's record shows the facts listed here: a business address in China or Hong Kong, or "
    "foreign-issuer forms with the filer category Non-accelerated filer, a category that covers "
    "smaller companies, newly public ones and companies with no public float. For such an issuer "
    "an auditor change can be a warning sign, worth reading closely for who ended the engagement "
    "and why. This note changes no severity, count or score."
)
STATEMENT_IDS_V2: Final = (
    SCOPE_NOTE_ID,
    AI_DISCLOSURE_V2_ID,
    EXCHANGE_NOTE_ID,
    COMPANY_NOTE_ID,
    FLAGS_NOTE_ID,
    AUDITOR_NOTE_ID,
)
STATEMENT_TEXTS_V2: Final = {
    SCOPE_NOTE_ID: SCOPE_NOTE,
    AI_DISCLOSURE_V2_ID: AI_DISCLOSURE_V2,
    EXCHANGE_NOTE_ID: EXCHANGE_NOTE,
    COMPANY_NOTE_ID: COMPANY_NOTE,
    FLAGS_NOTE_ID: FLAGS_NOTE,
    AUDITOR_NOTE_ID: AUDITOR_NOTE,
}
