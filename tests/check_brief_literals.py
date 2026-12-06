"""check_standards' whole brief result for GE on the tool day, 2026-10-31 (D85): an initial listing,
no tier named, so the three tiers come in brief. Written by hand from companyfacts_ge_edge.json and
the Nasdaq rule files, never from the code. GE's facts hold no StockholdersEquity, revenue or
pretax tag and no IncomeLossFromContinuingOperations, so those rules are concept_absent; its one
measured figure is Assets of 127,672,000,000 at 2026-06-30 from its Q2 10-Q (0000040545-26-000049),
which clears Global Select's total-assets rule and is a quarter-end balance where Global needs a
fiscal year-end one. Every market, holder and market-maker rule needs an input it never has."""

from __future__ import annotations

from tests.tools_literals_c import DIRECTORY_SHA256, DIRECTORY_STAMP, DIRECTORY_URL

Json = dict[str, object]
SCOPE = (
    "Figures are as reported in SEC XBRL filings and are not verified by ListingLens. This output "
    "is a risk signal, not investment advice and not a recommendation to buy or sell any security."
)
MP, UPHS, MM, RLH = (
    "market_price",
    "unrestricted_publicly_held_shares",
    "market_maker_count",
    ("round_lot_holders"),
)
MVUPHS, MVLS = (
    "market_value_of_unrestricted_publicly_held_shares",
    ("market_value_of_listed_securities"),
)
EQUITY, PRETAX, REVENUE = "stockholders_equity", "pretax_income", "revenue"
INCOME, HISTORY = "income_from_continuing_operations", "operating_history"


def group(primary: str, measures: str, inputs: list[str], *rules: str) -> Json:
    return {
        "primary": primary,
        "measures": measures,
        "missing_inputs": inputs,
        "rule_ids": [*rules],
    }


def needs(measures: str, *rules: str) -> Json:
    """Rules that need one input ListingLens does not have, the input being what they test."""
    return group("input_required", measures, [measures], *rules)


def absent(concept: str, *rules: str) -> Json:
    return group("concept_absent", concept, [], *rules)


def standard(standard_id: str, name: str, *rules: str) -> Json:
    return {
        "standard_id": standard_id, "name": name, "value": "unknown", "thin": False,
        "reported_financials": "undetermined", "rule_ids": [*rules],
    }  # fmt: skip


def signal_caveat(absent_concepts: list[str], year_end: list[str]) -> Json:
    return {
        "absent_concepts": absent_concepts, "needs_multi_year": True,
        "needs_year_end_balance": year_end, "stale_concepts": [], "tests_no_filed_figure": False,
    }  # fmt: skip


def verdict(inputs: list[str], absent_concepts: list[str], year_end: list[str]) -> Json:
    caveat = {
        "missing_inputs": inputs, "absent_concepts": absent_concepts, "needs_multi_year": True,
        "needs_year_end_balance": year_end, "stale_concepts": [],
    }  # fmt: skip
    return {"verdict": "cannot_determine", "value": "unknown", "thin": False, "caveat": caveat}


def tier(name: str, signal: Json, findings: list[Json], common: list[str], **rest: object) -> Json:
    return {
        "tier": name, "selected_by_tickers": [], "rules_in_force": True, "note": None,
        "reported_financials": "undetermined", "reported_financials_caveat": signal,
        "findings": findings, "common_rule_ids": common, **rest,
    }  # fmt: skip


GS = "nasdaq-5315"
TOTAL_ASSETS: Json = {
    "rule_id": f"{GS}f3-gs-assets-total-assets", "rule_section": "Rule 5315(f)(3)(D)",
    "standard_id": None, "standard_name": None, "requirement": f"{GS}f3-gs-valuation",
    "branch": "assets_equity", "measures_kind": "concept", "measures": "total_assets",
    "measured": "127672000000", "unit": "usd", "threshold": "80000000", "comparison": "gte",
    "window": {"kind": "instant", "n": None, "m": None, "years": None}, "state": "clear",
    "headroom": "127592000000", "headroom_ratio": "1594.9", "cushion_ratio": "0.10",
    "figure_citation": {
        "cik": "0000040545", "taxonomy": "us-gaap", "concept": "Assets", "unit": "USD",
        "period": {"kind": "instant", "instant": "2026-06-30", "start": None, "end": None},
        "accession_no": "0000040545-26-000049", "form_type": "10-Q", "fiscal_year": 2026,
        "fiscal_period": "Q2", "source": "companyfacts",
    },
    "rule_citation": {
        "section": "Rule 5315(f)(3)(D)",
        "url": "https://listingcenter.nasdaq.com/rulebook/nasdaq/rules/nasdaq-5300-series",
        "quoted_text": "total assets of at least $80 million",
    },
    "rule_verified": True, "translations": [],
}  # fmt: skip
GS_COMMON = [
    f"{GS}-gs-bid-price", f"{GS}-gs-uphs", f"{GS}-gs-market-makers",
    f"{GS}f1-gs-total-holders-550", f"{GS}f1-gs-avg-volume", f"{GS}f1-gs-total-holders-2200",
    f"{GS}f1-gs-round-lot-holders", f"{GS}f2-gs-mv-110", f"{GS}f2-gs-mv-100",
    f"{GS}f2-gs-equity-110", f"{GS}f2-gs-mv-45", f"{GS}f3-gs-earnings-aggregate",
    f"{GS}f3-gs-earnings-positive-each-year", f"{GS}f3-gs-earnings-each-of-two",
    f"{GS}f3-gs-cashflow-aggregate", f"{GS}f3-gs-cashflow-positive-each-year",
    f"{GS}f3-gs-cashflow-avg-market-cap", f"{GS}f3-gs-cashflow-revenue",
    f"{GS}f3-gs-revenue-avg-market-cap", f"{GS}f3-gs-revenue-revenue",
    f"{GS}f3-gs-assets-market-cap", f"{GS}f3-gs-assets-total-assets", f"{GS}f3-gs-assets-equity",
]  # fmt: skip
GLOBAL_SELECT = tier(
    "global_select", signal_caveat([EQUITY, PRETAX, REVENUE], []), [TOTAL_ASSETS], GS_COMMON,
    standards=[],
    not_measured=[
        needs(MP, f"{GS}-gs-bid-price"),
        needs(UPHS, f"{GS}-gs-uphs"),
        needs(MM, f"{GS}-gs-market-makers"),
        needs("total_holders", f"{GS}f1-gs-total-holders-550", f"{GS}f1-gs-total-holders-2200"),
        needs("average_monthly_trading_volume", f"{GS}f1-gs-avg-volume"),
        needs(RLH, f"{GS}f1-gs-round-lot-holders"),
        group("input_required", MVUPHS, [MP, UPHS], f"{GS}f2-gs-mv-110", f"{GS}f2-gs-mv-100",
              f"{GS}f2-gs-mv-45"),
        absent(EQUITY, f"{GS}f2-gs-equity-110", f"{GS}f3-gs-assets-equity"),
        absent(PRETAX, f"{GS}f3-gs-earnings-aggregate", f"{GS}f3-gs-earnings-positive-each-year",
               f"{GS}f3-gs-earnings-each-of-two"),
        needs("cash_flow", f"{GS}f3-gs-cashflow-aggregate",
              f"{GS}f3-gs-cashflow-positive-each-year"),
        needs("average_market_capitalization", f"{GS}f3-gs-cashflow-avg-market-cap",
              f"{GS}f3-gs-revenue-avg-market-cap"),
        absent(REVENUE, f"{GS}f3-gs-cashflow-revenue", f"{GS}f3-gs-revenue-revenue"),
        needs("market_capitalization", f"{GS}f3-gs-assets-market-cap"),
    ],
    verdict=verdict(
        [MP, "total_holders", MM, UPHS, RLH, "market_capitalization",
         "average_market_capitalization", "cash_flow", "average_monthly_trading_volume"],
        [EQUITY, PRETAX, REVENUE], [],
    ),
)  # fmt: skip
G = "nasdaq-5405"
GLOBAL = tier(
    "global", signal_caveat([EQUITY, PRETAX, REVENUE], ["total_assets"]), [],
    [f"{G}-g-bid-price", f"{G}-g-uphs", f"{G}-g-round-lot-holders"],
    standards=[
        standard(f"{G}b1-g", "Income Standard", f"{G}b1-g-pretax-latest",
                 f"{G}b1-g-pretax-two-of-three", f"{G}b1-g-equity", f"{G}b1-g-mvuphs",
                 f"{G}b1-g-market-makers"),
        standard(f"{G}b2-g", "Equity Standard", f"{G}b2-g-equity", f"{G}b2-g-operating-history",
                 f"{G}b2-g-mvuphs", f"{G}b2-g-market-makers"),
        standard(f"{G}b3-g", "Market Value Standard", f"{G}b3-g-mvls", f"{G}b3-g-mvuphs",
                 f"{G}b3-g-market-makers"),
        standard(f"{G}b4-g", "Total Assets/Total Revenue Standard", f"{G}b4-g-assets-latest",
                 f"{G}b4-g-revenue-latest", f"{G}b4-g-assets-two-of-three",
                 f"{G}b4-g-revenue-two-of-three", f"{G}b4-g-mvuphs", f"{G}b4-g-market-makers"),
    ],
    not_measured=[
        needs(MP, f"{G}-g-bid-price"),
        needs(UPHS, f"{G}-g-uphs"),
        needs(RLH, f"{G}-g-round-lot-holders"),
        absent(PRETAX, f"{G}b1-g-pretax-latest", f"{G}b1-g-pretax-two-of-three"),
        absent(EQUITY, f"{G}b1-g-equity", f"{G}b2-g-equity"),
        group("input_required", MVUPHS, [MP, UPHS], f"{G}b1-g-mvuphs", f"{G}b2-g-mvuphs",
              f"{G}b3-g-mvuphs", f"{G}b4-g-mvuphs"),
        needs(MM, f"{G}b1-g-market-makers", f"{G}b2-g-market-makers", f"{G}b3-g-market-makers",
              f"{G}b4-g-market-makers"),
        needs(HISTORY, f"{G}b2-g-operating-history"),
        group("input_required", MVLS, [MP], f"{G}b3-g-mvls"),
        group("window_mismatch", "total_assets", [], f"{G}b4-g-assets-latest",
              f"{G}b4-g-assets-two-of-three"),
        absent(REVENUE, f"{G}b4-g-revenue-latest", f"{G}b4-g-revenue-two-of-three"),
    ],
    verdict=verdict([MP, MM, HISTORY, UPHS, RLH], [EQUITY, PRETAX, REVENUE], ["total_assets"]),
)  # fmt: skip
C = "nasdaq-5505"
CAPITAL = tier(
    "capital", signal_caveat([EQUITY, INCOME], []), [],
    [f"{C}-c-bid-price", f"{C}-c-lower-bid-nta", f"{C}-c-uphs", f"{C}-c-round-lot-holders",
     f"{C}-c-market-makers"],
    standards=[
        standard(f"{C}b1-c", "Equity Standard", f"{C}b1-c-equity", f"{C}b1-c-mvuphs",
                 f"{C}b1-c-operating-history"),
        standard(f"{C}b2-c", "Market Value of Listed Securities Standard", f"{C}b2-c-mvls",
                 f"{C}b2-c-equity", f"{C}b2-c-mvuphs"),
        standard(f"{C}b3-c", "Net Income Standard", f"{C}b3-c-net-income-latest",
                 f"{C}b3-c-net-income-two-of-three", f"{C}b3-c-equity", f"{C}b3-c-mvuphs"),
    ],
    not_measured=[
        needs(MP, f"{C}-c-bid-price"),
        needs("net_tangible_assets", f"{C}-c-lower-bid-nta"),
        needs(UPHS, f"{C}-c-uphs"),
        needs(RLH, f"{C}-c-round-lot-holders"),
        needs(MM, f"{C}-c-market-makers"),
        absent(EQUITY, f"{C}b1-c-equity", f"{C}b2-c-equity", f"{C}b3-c-equity"),
        group("input_required", MVUPHS, [MP, UPHS], f"{C}b1-c-mvuphs", f"{C}b2-c-mvuphs",
              f"{C}b3-c-mvuphs"),
        needs(HISTORY, f"{C}b1-c-operating-history"),
        group("input_required", MVLS, [MP], f"{C}b2-c-mvls"),
        absent(INCOME, f"{C}b3-c-net-income-latest", f"{C}b3-c-net-income-two-of-three"),
    ],
    verdict=verdict([MP, MM, HISTORY, UPHS, RLH, "net_tangible_assets"], [EQUITY, INCOME], []),
)  # fmt: skip
GE_BRIEF: Json = {
    "company": {
        "cik": "0000040545", "issuer_name": "GENERAL ELECTRIC CO",
        "resolved_from": {"kind": "cik", "value": "0000040545"},
    },
    "evaluated_on": "2026-10-31", "scope_note": SCOPE, "listing_type": "initial",
    "pathway": "traditional_ipo", "requested_tier": None, "facts_status": "available",
    "tier_source": {
        "how": "all_tiers_initial", "tickers_tried": ["GE"], "sec_exchanges": ["NYSE"],
        "directory": {
            "available": True, "url": DIRECTORY_URL,
            "stamp": {"raw": DIRECTORY_STAMP, "zone": "not_stated"},
            "file_sha256": DIRECTORY_SHA256, "error": None,
        },
        "matches": [], "test_issues_ignored": 0,
        "note": "An initial listing: the company chooses its tier, so all three are assessed.",
    },
    "nasdaq_status": [], "tiers": [GLOBAL_SELECT, GLOBAL, CAPITAL],
}  # fmt: skip
