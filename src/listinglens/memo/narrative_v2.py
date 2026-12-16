from __future__ import annotations

from typing import Final

from pydantic import BaseModel, model_validator

from listinglens.memo.narrative import (
    MAX_CLAIMS,
    MAX_DRAFT_PROSE,
    SECTION_KINDS,
    SECTIONS,
    Claim,
    Section,
    primary_section,
    sections_of_count,
)
from listinglens.memo.placeholders import parse_text
from listinglens.tools.echo import TOOL_CONFIG

# What the writer returns for a v2 memo (D88): the company, its route to market and its red flags,
# then v1's seven sections, the verdict last. A claim and a section are v1's own, with every limit
# of v1 (30 claims a section, 100 a draft, 24,000 characters of prose), which hold with half again
# as headroom over the largest v2 draft. A fact of kind company may be named in any section (D68).
SECTIONS_V2: Final = ("company", "route", "red_flags", *SECTIONS)
SECTION_KINDS_V2: Final[dict[str, frozenset[str]]] = {
    "company": frozenset(
        {"incorporation", "business_address", "filer_forms", "filer_category", "company"}
    ),
    "route": frozenset({"route", "route_question", "lookup", "company"}),
    "red_flags": frozenset(
        {"flag_window", "flag", "deadlines", "search", "auditor_note", "lookup", "company"}
    ),
    **SECTION_KINDS,
}
COMPANY_KINDS: Final = frozenset(
    {"incorporation", "business_address", "filer_forms", "filer_category"}
)
FLAG_KINDS: Final = frozenset({"flag", "deadlines", "search"})
FLAG_COUNTS: Final = ("flags.", "context.")
ROUTE_LOOKUP: Final = "lookup.classify_pathway."


def sections_of_count_v2(name: str) -> tuple[str, ...]:
    """The counts of flags and of their context go to red_flags, and every other count where v1
    sends it."""
    if name.startswith(FLAG_COUNTS):
        return ("red_flags",)
    return sections_of_count(name)


def primary_section_v2(kind: str, fact_id: str) -> str | None:
    """The section a primary fact of a v2 draft must be referenced in, by its kind and, for a
    lookup or a count, its id: a lookup of the route's tool goes to route and one of the flags'
    tool to red_flags."""
    if kind in COMPANY_KINDS:
        return "company"
    if kind in ("route", "route_question"):
        return "route"
    if kind == "lookup":
        return "route" if fact_id.startswith(ROUTE_LOOKUP) else "red_flags"
    if kind in FLAG_KINDS:
        return "red_flags"
    if kind == "count":
        name = fact_id.removeprefix("count.")
        return "red_flags" if name.startswith(FLAG_COUNTS) else primary_section(kind, name)
    return primary_section(kind, None)


class NarrativeV2(BaseModel):
    model_config = TOOL_CONFIG

    company: Section
    route: Section
    red_flags: Section
    reported_financials: Section
    findings: Section
    standards: Section
    not_measured: Section
    exchange_status: Section
    filings: Section
    verdict: Section

    def claims(self) -> tuple[tuple[str, int, Claim], ...]:
        """Every claim with its section and its place in the section, in reading order."""
        return tuple(
            (name, index, claim)
            for name in SECTIONS_V2
            for index, claim in enumerate(getattr(self, name).claims)
        )

    @model_validator(mode="after")
    def _the_draft_fits(self) -> NarrativeV2:
        """v1's two draft limits, with v1's words, so the checker maps them to the same rules."""
        every = self.claims()
        if len(every) > MAX_CLAIMS:
            raise ValueError("the draft has too many claims")
        if sum(len(parse_text(claim.text).prose) for _, _, claim in every) > MAX_DRAFT_PROSE:
            raise ValueError("the draft is too long")
        return self
