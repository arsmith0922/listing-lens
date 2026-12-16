from __future__ import annotations

from typing import Final

from listinglens.memo.render_model import HEADINGS

# The words of a v2 memo beyond v1's (D88, rulings 2, 9 and the commit 5 rulings 3a and 3b),
# approved word for word. A test pins each against an independent copy. The other six headings
# are v1's own. A changed word is a decision.
NEW_HEADINGS: Final = {
    "company": "Company",
    "route": "Route to market",
    "red_flags": "Red flags",
    "verdict": "Listing standards verdict",
}
HEADINGS_V2: Final = {**HEADINGS, **NEW_HEADINGS}
QUOTES_HEADING: Final = "Quotes"
FOLD_LINE: Final = (
    "Curly quotation marks and dashes are shown here as plain characters, and any other special "
    "character by its code."
)
EMPTY_LIST: Final = "none"
# A flag's line: its kind, its own date and its filing. A missed annual report's date is the
# deadline that passed and its filing the report before the missed year, so it has its own line.
FLAG_LINE: Final = "{kind}, {date}. {filing label}"
MISSED_LINE: Final = (
    "{kind}, due {date}. The last annual report before the missed year is {filing label}"
)
# The page's disclosure of the flags a claim names or counts (D88, rulings 18 and the commit 5
# ruling 3e): its label, and the line that says how many older flags its count holds beyond those
# it lists, the singular for one.
LABEL_QUOTES: Final = "Filings and quotes"
LABEL_FILINGS: Final = "Filings"
MORE_ONE: Final = "1 more older flag is counted but not listed here."
MORE_MANY: Final = "{n} more older flags are counted but not listed here."
