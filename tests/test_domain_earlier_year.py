"""D49's earlier-fiscal-year test, shared by the engine and the memo (domain/earlier_year.py,
D88): a figure ending more than 183 days before the latest fiscal year's end is from an earlier
fiscal year, unless its concept is dated by its own calendar."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from listinglens.domain.earlier_year import STALE_AFTER_DAYS, from_earlier_fiscal_year
from listinglens.domain.financials import TargetConcept

YEAR_END = date(2025, 12, 31)
CONCEPTS = [concept for concept in TargetConcept]


@pytest.mark.parametrize(
    "concept",
    [
        c
        for c in CONCEPTS
        if c not in (TargetConcept.PUBLIC_FLOAT, TargetConcept.SHARES_OUTSTANDING)
    ],
)
def test_183_days_behind_is_not_earlier_and_184_is(concept: TargetConcept) -> None:
    assert STALE_AFTER_DAYS == 183
    assert not from_earlier_fiscal_year(concept, YEAR_END - timedelta(days=183), YEAR_END)
    assert from_earlier_fiscal_year(concept, YEAR_END - timedelta(days=184), YEAR_END)


@pytest.mark.parametrize("days", [184, 365, 1461, 5000])
@pytest.mark.parametrize("concept", [TargetConcept.PUBLIC_FLOAT, TargetConcept.SHARES_OUTSTANDING])
def test_a_cover_page_concept_is_never_earlier_at_any_distance(
    concept: TargetConcept, days: int
) -> None:
    assert not from_earlier_fiscal_year(concept, YEAR_END - timedelta(days=days), YEAR_END)


def test_the_recorded_public_floats_184_days_behind_are_not_earlier() -> None:
    """Trans American's (2024-06-30) and Coinbase's (2025-06-30), each 184 days before its
    company's latest fiscal year end."""
    for ends, year_end in ((date(2024, 6, 30), date(2024, 12, 31)), (date(2025, 6, 30), YEAR_END)):
        assert (year_end - ends).days == 184
        assert not from_earlier_fiscal_year(TargetConcept.PUBLIC_FLOAT, ends, year_end)


@pytest.mark.parametrize("days", [0, 1, 90])
def test_a_figure_ending_on_or_after_the_year_end_is_not_earlier(days: int) -> None:
    ends = YEAR_END + timedelta(days=days)
    assert not from_earlier_fiscal_year(TargetConcept.NET_INCOME, ends, YEAR_END)
    assert not from_earlier_fiscal_year(TargetConcept.STOCKHOLDERS_EQUITY, ends, YEAR_END)


def test_lotus_and_ata_2021_continuing_operations_figures_are_earlier() -> None:
    """Both end 2021-12-31, 1,461 days before their 2025-12-31 year end."""
    ends = date(2021, 12, 31)
    assert (YEAR_END - ends).days == 1461
    concept = TargetConcept.INCOME_FROM_CONTINUING_OPERATIONS
    assert from_earlier_fiscal_year(concept, ends, YEAR_END)
