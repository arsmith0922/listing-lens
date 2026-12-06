"""check_standards' tiers in full, for a test that reads a field only a full tier has (D85): a
named tier, a continued listing, and a call with full_detail are always full."""

from __future__ import annotations

from listinglens.tools.models_check import CheckStandardsResult
from listinglens.tools.models_tier import TierView


def full_tiers(result: CheckStandardsResult) -> tuple[TierView, ...]:
    tiers = tuple(tier for tier in result.tiers if isinstance(tier, TierView))
    assert len(tiers) == len(result.tiers), "a brief tier where a full one was expected"
    return tiers
