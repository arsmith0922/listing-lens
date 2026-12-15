from __future__ import annotations

from datetime import date

from listinglens.domain.financials import TargetConcept

# D49's test of whether a figure is from an earlier fiscal year than the company's latest, in one
# place so the engine's stale-figure guard (margin/windows.py) and the memo's older mark (D88)
# share one rule.

# A figure that ends more than this many days before the end of the company's latest fiscal year
# is from an earlier fiscal year (D49). A year is about 365 days, a half year about 182, so a
# figure from the previous year is at least about 350 days behind and a fresh one is never behind
# at all; 183 sits between with room for 52 and 53 week years and for odd year ends.
STALE_AFTER_DAYS = 183

# The two concepts dated by their own calendar, not by the fiscal year (D49): the public float
# is measured at the end of the second fiscal quarter, so it normally ends about six months
# before the fiscal year does, and the share count is the cover page's, dated after the year
# end. Neither is ever "from an earlier fiscal year", so the stale-figure guard skips them.
COVER_PAGE_CONCEPTS: frozenset[TargetConcept] = frozenset(
    {TargetConcept.SHARES_OUTSTANDING, TargetConcept.PUBLIC_FLOAT}
)


def from_earlier_fiscal_year(concept: TargetConcept, ends: date, fiscal_year_end: date) -> bool:
    """True exactly when the concept is not one dated by its own calendar and the figure ends
    more than STALE_AFTER_DAYS days before the end of the company's latest fiscal year (D49)."""
    if concept in COVER_PAGE_CONCEPTS:
        return False
    return (fiscal_year_end - ends).days > STALE_AFTER_DAYS
