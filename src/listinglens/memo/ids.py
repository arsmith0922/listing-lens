from __future__ import annotations

import re
from types import MappingProxyType
from typing import Final

from listinglens.core.errors import FactInvalid, IdCollision, IdentityRefused
from listinglens.memo.fact_value import FactValue
from listinglens.memo.values import (
    CompanyValue,
    ConditionValue,
    CountValue,
    DataStatusValue,
    DirectoryStatusValue,
    FigureValue,
    FinancialCaveatValue,
    FindingValue,
    FiscalYearValue,
    GapValue,
    NotMeasuredValue,
    SignalValue,
    VerdictCaveatValue,
    VerdictValue,
)
from listinglens.memo.values_v2 import FilerCategoryValue, FlagValue, LookupValue, SearchValue

# Fact ids are lower-case ASCII slugs built from the fact's own content (D64), so they do not
# depend on the run, the order of the facts, or how many tiers were checked.
_SLUG = re.compile(r"[a-z0-9][a-z0-9._-]*")
# The v2 kinds that occur once in a fact set (D88), each with its one id.
SINGLE_IDS: Final = MappingProxyType(
    {
        "incorporation": "issuer.incorporation",
        "business_address": "issuer.business_address",
        "filer_forms": "issuer.filer_forms",
        "route": "route",
        "route_question": "route.question",
        "flag_window": "flags.window",
        "deadlines": "flags.deadlines",
        "auditor_note": "flags.auditor_note",
    }
)


def slug(text: str) -> str:
    """Lower case, a slash becomes an underscore and a space a hyphen. Anything else outside
    letters, digits, dot, underscore and hyphen is refused, not dropped, so two different texts do
    not quietly become one. Two that still map to one slug meet the IdRegistry."""
    out = text.lower().replace("/", "_").replace(" ", "-")
    if not _SLUG.fullmatch(out):
        raise IdentityRefused("it cannot be written as an id")
    return out


class IdRegistry:
    """Hands out each fact id once; a second claim is an IdCollision."""

    def __init__(self) -> None:
        self._claimed: set[str] = set()

    def claim(self, fact_id: str) -> str:
        if fact_id in self._claimed:
            raise IdCollision("facts", fact_id)
        self._claimed.add(fact_id)
        return fact_id


def _company(value: CompanyValue) -> str:
    if value.field in ("ticker", "exchange"):
        return f"company.{value.field}.{slug(value.text)}"
    return f"company.{value.field}"


def _figure(value: FigureValue) -> str:
    period = value.period
    end = period.instant if period.kind == "instant" else period.end
    return f"fig.{value.concept}.{end}"


def _condition(value: ConditionValue) -> str:
    if value.level == "standard":
        return f"cond.{value.tier}.{value.standard_id}"
    return f"cond.{value.tier}.{value.standard_id or 'common'}.{value.requirement}.{value.branch}"


# The lookups a tool may list more than once, so their ids carry a place (D88, ruling 4).
LISTED_LOOKUPS: Final = frozenset({"form25", "settlement_document", "abandonment"})


def flag_id(value: FlagValue, accession_no: str) -> str:
    """flag.<kind>.<on>.<accession> (ruling 5): the date tells apart flags of one kind on one
    filing (Credit Suisse's six older missed annual reports share one 20-F), and the kind tells
    apart flags of two kinds on one filing."""
    return f"flag.{value.flag}.{value.on}.{accession_no}"


def lookup_id(value: LookupValue, place: int | None) -> str:
    """lookup.<tool>.<lookup>, and .<n> for a lookup its tool lists more than once, n counting
    from 1 in the tool's own order (ruling 4)."""
    base = f"lookup.{value.tool}.{value.lookup}"
    if (place is not None) != (value.lookup in LISTED_LOOKUPS) or (place is not None and place < 1):
        raise FactInvalid(base, "a listed lookup has a place from 1 and no other lookup has one")
    return base if place is None else f"{base}.{place}"


def expected_id(value: FactValue) -> str | None:
    """The id the content of a value calls for, or None when it needs more than the value: the
    ids of a filing and of a flag carry an accession, and a lookup's its place in its tool's
    list, which the value does not hold (D88)."""
    if value.type in SINGLE_IDS:
        return SINGLE_IDS[value.type]
    if isinstance(value, FilerCategoryValue):
        return f"issuer.filer_category.{slug(value.category)}"
    if isinstance(value, SearchValue):
        return f"search.{value.search}"
    if isinstance(value, CompanyValue):
        return _company(value)
    if isinstance(value, DataStatusValue):
        return "fin.data_status"
    if isinstance(value, FiscalYearValue):
        return "fin.fiscal_year_end"
    if isinstance(value, FigureValue):
        return _figure(value)
    if isinstance(value, GapValue):
        return f"gap.{value.concept}"
    if isinstance(value, DirectoryStatusValue):
        return f"nasdaq.{slug(value.symbol)}"
    if isinstance(value, FindingValue):
        return f"find.{value.rule_id}"
    if isinstance(value, NotMeasuredValue):
        return f"nm.{value.rule_id}"
    if isinstance(value, ConditionValue):
        return _condition(value)
    if isinstance(value, SignalValue):
        return f"tier.{value.tier}.reported_financials"
    if isinstance(value, FinancialCaveatValue):
        return f"tier.{value.tier}.financial_caveat"
    if isinstance(value, VerdictValue):
        return f"tier.{value.tier}.verdict"
    if isinstance(value, VerdictCaveatValue):
        return f"tier.{value.tier}.verdict_caveat"
    if isinstance(value, CountValue):
        return f"count.{value.name}"
    return None
