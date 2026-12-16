from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Final, Literal

from listinglens.memo.checker_rules import RULE_ORDER, RULE_ORDER_V2, AnyRule
from listinglens.memo.narrative import (
    SECTION_KINDS,
    SECTIONS,
    Narrative,
    primary_section,
    sections_of_count,
)
from listinglens.memo.narrative_v2 import (
    SECTION_KINDS_V2,
    SECTIONS_V2,
    NarrativeV2,
    primary_section_v2,
    sections_of_count_v2,
)
from listinglens.memo.placeholders import FIELDS, FIELDS_V2
from listinglens.memo.rules_accusation import ACCUSATION_PHRASES

# What the one checker reads per format (D88, ruling 3): the sections, the kinds each takes, where
# a count goes, where a primary fact must be referenced, the rules in their order, the fields a
# placeholder may name and the accusation words. v1's layout is made of v1's own objects, so a v1
# draft is checked exactly as before. The layout of a draft is its model's: a Narrative is v1 and
# a NarrativeV2 is v2, so no draft can be read under another format's rules.


@dataclass(frozen=True)
class Layout:
    format: Literal["memo-facts-v1", "memo-facts-v2"]
    sections: tuple[str, ...]
    section_kinds: Mapping[str, frozenset[str]]
    sections_of_count: Callable[[str], tuple[str, ...]]
    primary_section: Callable[[str, str], str | None]  # (kind, fact id)
    rules: tuple[AnyRule, ...]
    fields: Mapping[str, tuple[str, ...]]
    accusations: tuple[str, ...]


def _primary_section_v1(kind: str, fact_id: str) -> str | None:
    """v1's primary section, called as v1's checker calls it: a count by its name."""
    return primary_section(kind, fact_id.removeprefix("count.") if kind == "count" else None)


V1: Final = Layout(
    format="memo-facts-v1",
    sections=SECTIONS,
    section_kinds=SECTION_KINDS,
    sections_of_count=sections_of_count,
    primary_section=_primary_section_v1,
    rules=RULE_ORDER,
    fields=FIELDS,
    accusations=(),
)
V2: Final = Layout(
    format="memo-facts-v2",
    sections=SECTIONS_V2,
    section_kinds=SECTION_KINDS_V2,
    sections_of_count=sections_of_count_v2,
    primary_section=primary_section_v2,
    rules=RULE_ORDER_V2,
    fields=FIELDS_V2,
    accusations=ACCUSATION_PHRASES,
)


def layout_of(narrative: Narrative | NarrativeV2) -> Layout:
    return V2 if isinstance(narrative, NarrativeV2) else V1
