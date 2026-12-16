from __future__ import annotations

import re
from typing import Final, NamedTuple

# How a value enters the narrative text (D66): a placeholder {fact-id:field}, filled by the
# renderer from the fact. The grammar is one regular expression; a brace left over after the
# placeholders are removed is malformed text. The fields a placeholder may name are an allowlist
# per kind of fact, and each field is one the writer's view shows for that kind (a test pins it),
# so the writer is never told to use a field it cannot see. Kinds with no field (the two caveats)
# cannot be the subject of a placeholder. A figure's period is one field: the renderer words it.
PLACEHOLDER: Final = re.compile(r"\{([a-z0-9][a-z0-9._-]{0,254}):([a-z_]{1,32})\}")
FIELDS: Final[dict[str, tuple[str, ...]]] = {
    "company": ("text",),
    "filing": ("form_type", "filed", "report_date"),
    "fiscal_year": ("end",),
    "data_status": ("status",),
    "figure": ("amount", "unit", "period"),
    "gap": ("concept", "reason"),
    "nasdaq_status": ("symbol", "market_category", "financial_status", "status", "tier"),
    "finding": ("measured", "threshold", "headroom", "state", "rule_section", "unit"),
    "not_measured": ("rule_section", "primary"),
    "condition_status": ("standard_name", "value"),
    "reported_financials": ("signal",),
    "verdict": ("verdict",),
    "count": ("count", "form_type"),
}
# The fields of a v2 draft (D88, ruling 16), in the order the v2 prompt lists them: v1's, the flag
# of a count of one kind of flag, and the twelve v2 kinds. A field the writer reads only to choose
# its words (a flag's window and letter, the deadlines' side, a search's after_decision and
# truncated, as_of, the route's settlement, the auditor note's facts) is never a placeholder field.
FIELDS_V2: Final[dict[str, tuple[str, ...]]] = {
    "company": ("text",),
    "incorporation": ("place", "code"),
    "business_address": ("city", "place", "code"),
    "filer_forms": ("files_as", "form_type", "filed"),
    "filer_category": ("category",),
    "route": (
        "outcome",
        "route",
        "candidates",
        "reason",
        "settled_by",
        "phrase",
        "stage",
        "stage_on",
        "counterparty_cik",
    ),
    "route_question": ("asked", "relation"),
    "lookup": ("lookup", "error"),
    "flag_window": ("first_day", "last_day"),
    "flag": (
        "flag",
        "severity",
        "on",
        "form_type",
        "filed",
        "period",
        "report_filed",
        "detail",
        "item",
    ),
    "deadlines": ("status", "years_checked", "stopped_by"),
    "search": (
        "search",
        "status",
        "matched",
        "read",
        "limit_reached",
        "not_in_record",
        "unavailable",
        "mentions",
        "kinds_not_looked_for",
    ),
    "auditor_note": ("covers",),
    "filing": ("form_type", "filed", "report_date"),
    "fiscal_year": ("end",),
    "data_status": ("status",),
    "figure": ("amount", "unit", "period"),
    "gap": ("concept", "reason"),
    "nasdaq_status": ("symbol", "market_category", "financial_status", "status", "tier"),
    "finding": ("measured", "threshold", "headroom", "state", "rule_section", "unit"),
    "not_measured": ("rule_section", "primary"),
    "condition_status": ("standard_name", "value"),
    "reported_financials": ("signal",),
    "verdict": ("verdict",),
    "count": ("count", "form_type", "flag"),
}


class Placeholder(NamedTuple):
    fact_id: str
    field: str


class ParsedText(NamedTuple):
    prose: str  # the text with every placeholder removed
    placeholders: tuple[Placeholder, ...]
    malformed: bool  # a brace is left in the prose


def parse_text(text: str) -> ParsedText:
    found = tuple(Placeholder(m.group(1), m.group(2)) for m in PLACEHOLDER.finditer(text))
    prose = PLACEHOLDER.sub("", text)
    return ParsedText(prose, found, "{" in prose or "}" in prose)
