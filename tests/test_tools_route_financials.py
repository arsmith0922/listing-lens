"""extract_financials and check_standards for Coinbase and Lotus over the recorded stack (D88), at
2026-10-31. Every oracle is written by hand from the raw companyfacts recordings, read with plain
json, never from a tool's output."""

from __future__ import annotations

import json
import tempfile
from datetime import date
from functools import cache
from pathlib import Path

from listinglens.tools.args import CheckStandardsArgs, ExtractFinancialsArgs
from listinglens.tools.models_check import CheckStandardsResult
from listinglens.tools.models_financials import ExtractFinancialsResult, FigureView
from listinglens.tools.models_tier import TierView
from tests.conftest import EDGAR_FIXTURES_DIR
from tests.tools_stack import CIKS, ROUTE_CIKS, recorded_service

COINBASE, LOTUS = str(ROUTE_CIKS["coinbase"]), str(ROUTE_CIKS["lotus"])
COINBASE_10K, COINBASE_10Q = "0001679788-26-000015", "0001679788-26-000122"
LOTUS_20F, LOTUS_20F_2023 = "0001104659-26-050310", "0001104659-24-050028"
YEAR_2025 = (date(2025, 1, 1), date(2025, 12, 31))

# value, first day (None for a balance), last day or the balance's date, tag, accession, form
Row = tuple[str, date | None, date, str, str, str]
COINBASE_FIGURES: dict[str, Row] = {
    "revenue": ("7181325000", *YEAR_2025, "Revenues", COINBASE_10K, "10-K"),
    "net_income": ("1260327000", *YEAR_2025, "NetIncomeLoss", COINBASE_10K, "10-K"),
    # The latest instant, 2026-09-30, not the fiscal year's end: the same 10-Q also restates
    # 14,793,058,000 at 2025-12-31.
    "stockholders_equity": (
        "13940181000",
        None,
        date(2026, 9, 30),
        "StockholdersEquity",
        COINBASE_10Q,
        "10-Q",
    ),
}
LOTUS_FIGURES: dict[str, Row] = {
    "stockholders_equity": (
        "-1322498000",
        None,
        date(2025, 12, 31),
        "StockholdersEquity",
        LOTUS_20F,
        "20-F",
    ),
    "net_income": ("-464220000", *YEAR_2025, "NetIncomeLoss", LOTUS_20F, "20-F"),
    # No IncomeLossFromContinuingOperations tag: net income stands in, from an earlier fiscal
    # year than the latest, corroborated by the pretax tag less the tax.
    "income_from_continuing_operations": (
        "-110531000",
        date(2021, 1, 1),
        date(2021, 12, 31),
        "NetIncomeLoss",
        LOTUS_20F_2023,
        "20-F",
    ),
}


def _check(cik: str, **fields: str) -> CheckStandardsArgs:
    return CheckStandardsArgs.model_validate(
        {"cik": cik, "pathway": "traditional_ipo", "listing_type": "continued", **fields}
    )


@cache
def _results() -> tuple[dict[str, ExtractFinancialsResult], dict[str, CheckStandardsResult]]:
    with (
        tempfile.TemporaryDirectory() as folder,
        recorded_service(Path(folder)) as (service, _, _),
    ):
        financials = {
            cik: service.extract_financials(ExtractFinancialsArgs(cik=cik))
            for cik in (COINBASE, LOTUS)
        }
        checks = {
            "coinbase": service.check_standards(_check(COINBASE)),
            "lotus_named": service.check_standards(_check(LOTUS, tier="global_select")),
            "lotus": service.check_standards(_check(LOTUS)),
        }
    return financials, checks


def _row(figure: FigureView) -> Row:
    period, cited = figure.period, figure.citation
    last = period.instant if period.instant is not None else period.end
    assert last is not None
    return (figure.value, period.start, last, cited.concept, cited.accession_no, cited.form_type)


def _figures(cik: str) -> dict[str, Row]:
    return {f.concept.value: _row(f) for f in _results()[0][cik].figures}


def _tiers(result: CheckStandardsResult) -> list[tuple[str, tuple[str, ...], dict[str, str]]]:
    full = [t for t in result.tiers if isinstance(t, TierView)]
    assert len(full) == len(result.tiers)
    measured = [{f.rule_id: f.measured for f in t.findings} for t in full]
    return [(t.tier.value, t.selected_by_tickers, m) for t, m in zip(full, measured, strict=True)]


def _raw(stem: str) -> bytes:
    return (EDGAR_FIXTURES_DIR / f"companyfacts_{stem}.json").read_bytes()


def test_the_two_companies_stay_out_of_the_seven() -> None:
    assert not {"coinbase", "lotus"} & set(CIKS)


def test_coinbase_figures_are_its_2025_10k_and_its_latest_10q() -> None:
    result = _results()[0][COINBASE]
    assert result.facts_status == "available"
    assert result.latest_fiscal_year is not None
    year = result.latest_fiscal_year
    assert (year.end, year.accession_no, year.form_type) == (
        date(2025, 12, 31),
        COINBASE_10K,
        "10-K",
    )
    figures = _figures(COINBASE)
    assert {k: figures[k] for k in COINBASE_FIGURES} == COINBASE_FIGURES
    assert result.gaps == ()


def test_coinbase_latest_10q_restates_the_year_end_equity_beside_the_latest() -> None:
    facts = json.loads(_raw("coinbase"))["facts"]["us-gaap"]["StockholdersEquity"]["units"]["USD"]
    in_10q = {(f["end"], f["val"]) for f in facts if f["accn"] == COINBASE_10Q}
    assert {("2025-12-31", 14793058000), ("2026-09-30", 13940181000)} <= in_10q


def test_lotus_figures_are_its_2025_20f_in_usd_with_one_from_2021() -> None:
    result = _results()[0][LOTUS]
    assert result.facts_status == "available"
    assert result.latest_fiscal_year is not None
    year = result.latest_fiscal_year
    assert (year.end, year.accession_no, year.form_type) == (date(2025, 12, 31), LOTUS_20F, "20-F")
    figures = _figures(LOTUS)
    assert {k: figures[k] for k in LOTUS_FIGURES} == LOTUS_FIGURES
    assert {f.unit for f in result.figures if f.concept.value != "shares_outstanding"} == {"USD"}
    assert [(g.concept.value, g.reason) for g in result.gaps] == [
        ("public_float", "concept_not_found")
    ]


def test_lotus_continuing_operations_rests_on_the_2021_pretax_tag() -> None:
    (figure,) = [
        f
        for f in _results()[0][LOTUS].figures
        if f.concept.value == "income_from_continuing_operations"
    ]
    evidence = figure.corroborated_by
    assert evidence is not None
    assert (evidence.pretax_tag, evidence.pretax_value, evidence.tax_value) == (
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
        "-108678000",
        "1853000",
    )


def test_lotus_record_has_no_continuing_operations_tag_and_three_cny_concepts() -> None:
    gaap = json.loads(_raw("lotus"))["facts"]["us-gaap"]
    assert "IncomeLossFromContinuingOperations" not in gaap
    assert sorted(c for c, v in gaap.items() if "CNY" in v["units"]) == [
        "LineOfCreditFacilityRemainingBorrowingCapacity",
        "LinesOfCreditCurrent",
        "ProceedsFromIssuanceOfDebt",
    ]


def test_coinbase_with_no_tier_takes_global_select_from_coin() -> None:
    result = _results()[1]["coinbase"]
    assert result.tier_source.how == "directory"
    assert _tiers(result) == [
        (
            "global_select",
            ("COIN",),
            {
                "nasdaq-5450b3-gs-revenue-latest": "7181325000",
                "nasdaq-5450b1-gs-equity": "13940181000",
            },
        )
    ]


LOTUS_GS = {
    "nasdaq-5450b1-gs-equity": "-1322498000",
    "nasdaq-5450b3-gs-assets-latest": "1952748000",
    "nasdaq-5450b3-gs-revenue-latest": "519098000",
}


def test_lotus_named_global_select_gives_that_one_tier() -> None:
    result = _results()[1]["lotus_named"]
    assert result.tier_source.how == "named"
    assert _tiers(result) == [("global_select", (), LOTUS_GS)]


def test_lotus_with_no_tier_gives_both_tiers_from_lot_and_lotww() -> None:
    result = _results()[1]["lotus"]
    assert result.tier_source.how == "directory_mixed"
    assert _tiers(result) == [
        ("global_select", ("LOT",), LOTUS_GS),
        ("capital", ("LOTWW",), {"nasdaq-5550b1-c-equity": "-1322498000"}),
    ]


def test_the_no_break_space_in_lotus_name_never_reaches_a_result() -> None:
    assert _raw("lotus").count(b"Lotus Technology\xc2\xa0Inc.") == 1
    financials, checks = _results()
    texts = [r.model_dump_json() for r in financials.values()]
    texts += [r.model_dump_json() for r in checks.values()]
    assert all(text.isascii() for text in texts)
