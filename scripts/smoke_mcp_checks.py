"""The pure checks behind scripts/smoke_mcp.py (D48): plausibility rules over the tools' typed
results, the wire-size ceilings, the child's environment, and the redaction of the SEC contact.
Nothing here touches the network, so tests/test_scripts_smoke_mcp.py covers it offline."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Sequence
from datetime import date
from pathlib import Path

from smoke_mcp_tiers import near

from listinglens.tools.models_basic import ListFilingsResult, ResolveCompanyResult
from listinglens.tools.models_check import CheckStandardsResult
from listinglens.tools.models_financials import ExtractFinancialsResult, FigureView

# The C4 wire ceilings (D47), the largest of the four recorded companies plus margin. A live
# company can be bigger (a bank with 45 tickers), so an overrun is a finding, not a failure.
CEILINGS = {
    "resolve_company": 1_100,
    "list_filings (20)": 14_000,
    "list_filings (100)": 64_000,
    "extract_financials": 17_000,
    "check_standards (one tier)": 52_000,
    "check_standards (three tiers)": 64_000,  # D85: in brief
}
# list_red_flags' wire ceiling (D82, D84, D87), kept out of CEILINGS as the tests keep it, and the
# size of a text result past which Claude Code saves it to a file (D84). A live company can be
# larger than AGM Group, the busiest recorded case, so an overrun is a finding, not a failure. Each
# is pinned equal to the tests' own.
FLAGS_WIRE_CEILING = 85_000
CLIENT_SAVE_CHARS = 50_000
# get_issuer_structure's (D77) and classify_pathway's (D80) own wire ceilings, kept out of CEILINGS
# as the tests keep them and pinned equal to the tests' own, each with its finding's id (D88). The
# memo calls both for AGM Group beside list_red_flags, so the smoke does too.
STRUCTURE_WIRE_CEILING = 14_000
ROUTE_WIRE_CEILING = 32_000
OWN_CEILINGS = {
    "get_issuer_structure": ("S4", STRUCTURE_WIRE_CEILING),
    "classify_pathway": ("R4", ROUTE_WIRE_CEILING),
}
# D49: a figure ending more than this many days before the end of the company's own latest
# fiscal year is from an earlier year. The engine's number, kept here on purpose and pinned
# equal to it by a test, so the smoke judges the engine against a separate copy.
STALE_AFTER_DAYS = 183
# Dated by their own calendar, not the fiscal period: the public float is measured at the end of
# the second quarter and the share count on the cover page, so they sit apart from the rest.
OWN_CALENDAR = frozenset({"public_float", "shares_outstanding"})
# The engine's list (D51), kept here on purpose and pinned equal to it by a test; 6-K is a current
# report and is not periodic.
PERIODIC_FORMS = frozenset(
    {
        "10-K",
        "10-K/A",
        "10-KT",
        "10-KT/A",
        "10-Q",
        "10-Q/A",
        "10-QT",
        "10-QT/A",
        "20-F",
        "20-F/A",
        "40-F",
        "40-F/A",
    }
)
ACCESSION = re.compile(r"^\d{10}-\d{2}-\d{6}$")


def wire_bytes(text: str, structured: dict[str, object]) -> int:
    """content text + structuredContent + isError in compact JSON-RPC encoding."""
    message = {
        "content": [{"type": "text", "text": text}],
        "structuredContent": structured,
        "isError": False,
    }
    return len(json.dumps(message, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))


def flags_findings(chars: int, wire: int) -> list[tuple[str, str]]:
    """The findings of one list_red_flags call, each with its id: its text content past the
    client's file save, and its wire size past its ceiling."""
    found: list[tuple[str, str]] = []
    if chars > CLIENT_SAVE_CHARS:
        found.append(
            (
                "save",
                f"{chars:,} characters of text, past the {CLIENT_SAVE_CHARS:,} at which Claude "
                "Code saves a result to a file",
            )
        )
    if wire > FLAGS_WIRE_CEILING:
        found.append(
            ("L4", f"{wire:,} bytes on the wire against the {FLAGS_WIRE_CEILING:,} ceiling")
        )
    return found


def wire_findings(tool: str, wire: int) -> list[tuple[str, str]]:
    """The finding of one get_issuer_structure or classify_pathway call, with its id: its wire
    size past its ceiling, in L4's words."""
    fid, ceiling = OWN_CEILINGS[tool]
    if wire > ceiling:
        return [(fid, f"{wire:,} bytes on the wire against the {ceiling:,} ceiling")]
    return []


def ceiling_label(tool: str, *, tiers: int = 1, limit: int = 20) -> str | None:
    """Which C4 ceiling a call is judged against, or None for a call that has none."""
    if tool == "check_standards":
        return "check_standards (three tiers)" if tiers > 1 else "check_standards (one tier)"
    if tool == "list_filings":
        return "list_filings (100)" if limit > 20 else "list_filings (20)"
    return tool if tool in CEILINGS else None


def scrub(text: str, secret: str) -> str:
    """The text with the SEC contact replaced, so a message can be shown."""
    return text.replace(secret, "<contact>") if secret else text


def count_leaks(texts: Iterable[str], secret: str) -> int:
    """How many of the texts contain the contact. Run on the RAW text, before scrubbing."""
    return sum(1 for text in texts if secret and secret in text)


def child_env(contact: str, cache_dir: Path, log_level: str = "INFO") -> dict[str, str]:
    """Exactly the three variables the server reads; the SDK adds its own safe defaults."""
    if not cache_dir.is_absolute():
        raise ValueError("the cache directory must be absolute")
    return {
        "SEC_EDGAR_CONTACT": contact,
        "LISTINGLENS_CACHE_DIR": str(cache_dir),
        "LISTINGLENS_LOG_LEVEL": log_level,
    }


def _end(figure: FigureView) -> date:
    period = figure.period
    end = period.instant or period.end
    if end is None:
        raise ValueError("a figure period always has an end")
    return end


def stale_figures(extract: ExtractFinancialsResult) -> list[str]:
    """F-live-1: the figures extract_financials shows that end more than the tolerance before
    its own latest_fiscal_year. They are shown beside the anchor on purpose; what must never
    happen is a check_standards finding resting on one (stale_findings)."""
    anchor = extract.latest_fiscal_year
    if anchor is None:
        return []
    return [
        f"{f.concept.value} ends {_end(f)} (accession {f.citation.accession_no}) against a "
        f"latest fiscal year ending {anchor.end}"
        for f in extract.figures
        if f.concept.value not in OWN_CALENDAR and (anchor.end - _end(f)).days > STALE_AFTER_DAYS
    ]


def stale_findings(check: CheckStandardsResult, extract: ExtractFinancialsResult) -> list[str]:
    """What the F-live-1 fix guarantees: no finding rests on a figure ending more than the
    tolerance before the company's latest fiscal year (the anchor), the two cover-page
    concepts excepted."""
    anchor = extract.latest_fiscal_year
    if anchor is None:
        return []
    found: list[str] = []
    for tier in check.tiers:
        for item in tier.findings:
            cited = item.figure_citation
            if cited is None or item.measures in OWN_CALENDAR:
                continue
            ends = cited.period.instant or cited.period.end
            if ends is not None and (anchor.end - ends).days > STALE_AFTER_DAYS:
                found.append(
                    f"{tier.tier.value} {item.rule_id}: measured {item.measures} for the period "
                    f"ending {ends} (accession {cited.accession_no}) against a latest fiscal "
                    f"year ending {anchor.end}"
                )
    return found


def odd_source_figures(figures: Sequence[FigureView]) -> list[str]:
    """F-live-2: figures taken from a form that is not a periodic report, or with no fiscal
    period label."""
    return [
        f"{f.concept.value} cites form {f.citation.form_type!r}, fiscal period "
        f"{f.citation.fiscal_period!r}"
        for f in figures
        if f.citation.form_type not in PERIODIC_FORMS or f.citation.fiscal_period is None
    ]


def resolve_problems(
    result: ResolveCompanyResult, cik: str, name_word: str, ticker: str | None, today: date
) -> list[str]:
    found: list[str] = []
    if result.company.cik != cik.zfill(10):
        found.append(f"cik {result.company.cik} is not {cik.zfill(10)}")
    if name_word not in result.company.issuer_name.casefold():
        found.append(f"issuer name {result.company.issuer_name!r} lacks {name_word!r}")
    if ticker is not None and ticker not in result.tickers:
        found.append(f"ticker {ticker} not among {list(result.tickers)}")
    if not near(result.evaluated_on, today):
        found.append(f"evaluated_on {result.evaluated_on} is not today")
    return found


def filings_problems(
    result: ListFilingsResult, limit: int, forms: tuple[str, ...], today: date
) -> list[str]:
    found: list[str] = []
    if result.returned > limit or result.returned + result.omitted != result.total_matching:
        found.append("the counts do not add up or exceed the limit")
    dates = [f.filed_date for f in result.filings]
    if dates != sorted(dates, reverse=True):
        found.append("filings are not newest first")
    if any(not ACCESSION.match(f.accession_no) for f in result.filings):
        found.append("an accession is not in dashed form")
    wanted = {form.casefold() for form in forms}
    if wanted and any(f.form_type.casefold() not in wanted for f in result.filings):
        found.append("a filing does not match the form filter exactly")
    if not near(result.evaluated_on, today):
        found.append(f"evaluated_on {result.evaluated_on} is not today")
    return found


def extract_problems(
    result: ExtractFinancialsResult, today: date, *, min_figures: int = 3
) -> list[str]:
    found: list[str] = []
    seen = [f.concept for f in result.figures] + [g.concept for g in result.gaps]
    if len(seen) != len(set(seen)):
        found.append("a concept appears twice")
    if result.facts_status == "available":
        if len(result.figures) < min_figures:
            found.append(f"only {len(result.figures)} figures")
    elif result.figures or result.gaps:
        found.append("no_xbrl_facts but figures or gaps are present")
    if any(not ACCESSION.match(f.citation.accession_no) for f in result.figures):
        found.append("a citation accession is not in dashed form")
    if not near(result.evaluated_on, today):
        found.append(f"evaluated_on {result.evaluated_on} is not today")
    return found


def finding_mismatches(check: CheckStandardsResult, extract: ExtractFinancialsResult) -> list[str]:
    """A latest-year or instant finding measures the very figure extract_financials shows."""
    values = {f.concept.value: f.value for f in extract.figures}
    found: list[str] = []
    for tier in check.tiers:
        for item in tier.findings:
            if item.window.kind not in {"instant", "latest_fiscal_year"}:
                continue
            shown = values.get(item.measures)
            if shown is not None and shown != item.measured:
                found.append(f"{item.rule_id}: measured {item.measured}, extract shows {shown}")
    return found
