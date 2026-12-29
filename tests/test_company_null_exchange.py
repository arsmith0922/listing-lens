"""A ticker that the SEC's record lists with no exchange (D95, part 1). data.sec.gov gives a null
exchange for the one ticker of some companies in registration (Hacker Interstellar's SOUD, Jingrui
Wang Pu's JRWP). The payload accepts the null, any other non-string is still refused, and the
profile leaves the null out and keeps every string as the SEC spells it. Built from recorded records
with only the two lists changed: AGM Group's as SOUD, Lotus's as the mixed case, and L Catterton's
as Lotus's merger partner. Every expected value is written by hand."""

from __future__ import annotations

import json
from collections.abc import Callable
from functools import cache
from pathlib import Path

import pytest

from listinglens.core.errors import MalformedPayload
from listinglens.domain.company import CompanyRef, ResolvedCompany
from listinglens.domain.identifiers import Cik
from listinglens.ingestion.endpoints import submissions_url
from listinglens.ingestion.payloads.submissions import FilingIndexPage, SubmissionsDocument
from listinglens.memo.build import build_fact_set, build_fact_set_v2
from listinglens.memo.canonical import fact_set_digest
from listinglens.memo.facts import FactSet
from listinglens.memo.results import ToolResults, parse_tool_result
from listinglens.tools.args import CheckStandardsArgs
from tests.conftest import EDGAR_FIXTURES_DIR, RepositoryFactory, Route
from tests.memo_results_v2 import DAY, assemble_v2, texts_v2, texts_with
from tests.tools_stack import CIKS, ROUTE_CIKS, recorded_service

AGMH, LOTUS, LCAA = CIKS["agmh"], ROUTE_CIKS["lotus"], ROUTE_CIKS["lcaa"]
REFUSED = "1 validation error(s) for SubmissionsDocument: {}: Input should be a valid string"
PAGE: dict[str, list[object]] = {
    field.alias or name: [] for name, field in FilingIndexPage.model_fields.items()
}
OTHERS = ("filings", "financials", "structure", "route", "flags")


def bare(tickers: list[object], exchanges: list[object]) -> dict[str, object]:
    return {
        "cik": "0002070237",
        "entityType": "other",
        "name": "X",
        "tickers": tickers,
        "exchanges": exchanges,
        "formerNames": [],
        "filings": {"recent": PAGE, "files": []},
    }


def body(stem: str, tickers: list[str], exchanges: list[str | None]) -> bytes:
    """A recorded submissions record with only its tickers and exchanges replaced."""
    raw = json.loads((EDGAR_FIXTURES_DIR / f"submissions_{stem}.json").read_bytes())
    raw["tickers"], raw["exchanges"] = tickers, exchanges
    return json.dumps(raw).encode("utf-8")


def routes(
    cik: int, stem: str, tickers: list[str], exchanges: list[str | None]
) -> dict[str, Route]:
    return {submissions_url(Cik.parse(cik)): body(stem, tickers, exchanges)}


SOUD = routes(AGMH, "agmh", ["SOUD"], [None])


@cache
def soud() -> dict[str, str]:
    return texts_with(AGMH, SOUD)


@cache
def mixed() -> dict[str, str]:
    return texts_with(LOTUS, routes(LOTUS, "lotus", ["LOT", "LOTWW"], ["Nasdaq", None]))


def v1(texts: dict[str, str]) -> FactSet:
    results = ToolResults(
        resolve=parse_tool_result("resolve_company", texts["resolve"]),
        filings=parse_tool_result("list_filings", texts["filings"]),
        financials=parse_tool_result("extract_financials", texts["financials"]),
        check=parse_tool_result("check_standards", texts["check"]),
    )
    return build_fact_set(results).facts


def v2(texts: dict[str, str]) -> FactSet:
    return build_fact_set_v2(assemble_v2(texts)).facts


def test_a_null_exchange_parses_beside_its_ticker() -> None:
    document = SubmissionsDocument.parse(bare(["SOUD"], [None]), "u")
    assert (document.tickers, document.exchanges) == (["SOUD"], [None])


def test_a_mixed_list_parses_in_its_order() -> None:
    document = SubmissionsDocument.parse(bare(["LOT", "LOTWW"], ["Nasdaq", None]), "u")
    assert (document.tickers, document.exchanges) == (["LOT", "LOTWW"], ["Nasdaq", None])


@pytest.mark.parametrize(
    ("exchanges", "field"),
    [
        ([5], "exchanges.0"),
        ([True], "exchanges.0"),
        ([1.5], "exchanges.0"),
        ([{}], "exchanges.0"),
        ([[]], "exchanges.0"),
        (["Nasdaq", 0], "exchanges.1"),
    ],
    ids=["int", "bool", "float", "object", "list", "second"],
)
def test_any_other_non_string_exchange_is_refused(exchanges: list[object], field: str) -> None:
    with pytest.raises(MalformedPayload) as caught:
        SubmissionsDocument.parse(bare(["X"], exchanges), "u")
    assert (caught.value.field, caught.value.detail) == (field, REFUSED.format(field))


def test_a_null_ticker_is_still_refused() -> None:
    with pytest.raises(MalformedPayload) as caught:
        SubmissionsDocument.parse(bare([None], ["Nasdaq"]), "u")
    assert (caught.value.field, caught.value.detail) == ("tickers.0", REFUSED.format("tickers.0"))


@pytest.mark.parametrize(
    ("record", "detail"),
    [
        (
            {**bare(["SOUD"], []), "exchanges": None},
            "1 validation error(s) for SubmissionsDocument: "
            "exchanges: Input should be a valid list",
        ),
        (
            {key: value for key, value in bare(["SOUD"], []).items() if key != "exchanges"},
            "1 validation error(s) for SubmissionsDocument: exchanges: Field required",
        ),
    ],
    ids=["null_list", "missing_key"],
)
def test_a_null_or_missing_exchanges_list_is_refused(
    record: dict[str, object], detail: str
) -> None:
    with pytest.raises(MalformedPayload) as caught:
        SubmissionsDocument.parse(record, "u")
    assert (caught.value.field, caught.value.detail) == ("exchanges", detail)


def _agmh() -> ResolvedCompany:
    cik = Cik.parse(AGMH)
    return ResolvedCompany(cik=cik, issuer_name="AGM Group Holdings Inc.", ref=CompanyRef(cik=cik))


@pytest.mark.parametrize(
    ("tickers", "exchanges", "kept"),
    [
        (["SOUD"], [None], ()),
        (["LOT", "LOTWW"], ["Nasdaq", None], ("Nasdaq",)),
        (["A", "B", "C", "D"], [None, "NYSE", None, "Nasdaq"], ("NYSE", "Nasdaq")),
        (["A", "B", "C"], ["Nasdaq", "Nasdaq", None], ("Nasdaq", "Nasdaq")),
        (["A", "B"], ["", None], ("",)),
    ],
    ids=["null", "mixed", "in_order", "repeats_kept", "empty_string_kept"],
)
def test_the_profile_leaves_a_null_exchange_out(
    repository_factory: RepositoryFactory,
    tickers: list[str],
    exchanges: list[str | None],
    kept: tuple[str, ...],
) -> None:
    repository, _ = repository_factory(routes(AGMH, "agmh", tickers, exchanges))
    profile = repository.company_profile(_agmh())
    assert (profile.tickers, profile.exchanges) == (tuple(tickers), kept)


def test_the_issuer_record_reads_as_the_recorded_one(repository_factory: RepositoryFactory) -> None:
    """The recorder's path (IngestionService.issuer_record): the record holds neither list."""
    raw = (EDGAR_FIXTURES_DIR / "submissions_agmh.json").read_bytes()
    held, _ = repository_factory(SOUD)
    recorded, _ = repository_factory({submissions_url(Cik.parse(AGMH)): raw})
    assert held.issuer_record(_agmh()) == recorded.issuer_record(_agmh())


def test_resolve_company_gives_the_ticker_and_no_exchange() -> None:
    resolved = parse_tool_result("resolve_company", soud()["resolve"])
    assert (resolved.tickers, resolved.exchanges) == (("SOUD",), ())


def test_a_continued_listing_finds_no_match() -> None:
    check = parse_tool_result("check_standards", soud()["check"])
    source = check.tier_source
    assert (source.how, source.tickers_tried, source.sec_exchanges, source.matches) == (
        "no_match",
        ("SOUD",),
        (),
        (),
    )
    assert (check.tiers, check.nasdaq_status) == ((), ())


def test_an_initial_listing_assesses_all_three_tiers(tmp_path: Path) -> None:
    fields = {"cik": str(AGMH), "pathway": "traditional_ipo", "listing_type": "initial"}
    with recorded_service(tmp_path, overrides=dict(SOUD), start=DAY) as (service, _, _):
        check = service.check_standards(CheckStandardsArgs.model_validate(fields))
    source = json.loads(check.tier_source.model_dump_json())
    assert (source["how"], source["tickers_tried"], source["sec_exchanges"]) == (
        "all_tiers_initial",
        ["SOUD"],
        [],
    )
    assert (source["matches"], check.nasdaq_status) == ([], ())
    tiers = [json.loads(tier.model_dump_json())["tier"] for tier in check.tiers]
    assert tiers == ["global_select", "global", "capital"]


@pytest.mark.parametrize("tool", OTHERS)
def test_the_other_five_tools_answer_as_on_the_recorded_record(tool: str) -> None:
    assert soud()[tool] == texts_v2()["agmh"][tool]


def test_the_mixed_case_resolves_with_one_exchange() -> None:
    resolved = parse_tool_result("resolve_company", mixed()["resolve"])
    assert (resolved.tickers, resolved.exchanges) == (("LOT", "LOTWW"), ("Nasdaq",))


def test_the_mixed_case_check_differs_only_in_its_exchanges() -> None:
    check = parse_tool_result("check_standards", mixed()["check"])
    source = check.tier_source
    assert (source.how, source.sec_exchanges) == ("directory_mixed", ("Nasdaq",))
    back = source.model_copy(update={"sec_exchanges": ("Nasdaq", "Nasdaq")})
    recorded = parse_tool_result("check_standards", texts_v2()["lotus"]["check"])
    assert check.model_copy(update={"tier_source": back}) == recorded


@pytest.mark.parametrize("tool", OTHERS)
def test_the_mixed_case_other_tools_answer_as_recorded(tool: str) -> None:
    assert mixed()[tool] == texts_v2()["lotus"][tool]


def test_a_merger_partner_with_a_null_exchange_is_read() -> None:
    """Before D95 the partner's record was malformed_payload, so Lotus fell back to candidates."""
    partner = texts_with(LOTUS, routes(LCAA, "lcaa", ["LCAA"], [None]))
    route = parse_tool_result("classify_pathway", partner["route"])
    assert route.counterparty is not None
    assert (route.counterparty_lookup.status, route.outcome, route.route) == (
        "read",
        "route",
        "de_spac",
    )
    assert route.counterparty.cik == "0001841024"
    assert partner == texts_v2()["lotus"]


@pytest.mark.parametrize("build", [v1, v2], ids=["v1", "v2"])
def test_the_memo_shows_the_ticker_and_no_exchange(
    build: Callable[[dict[str, str]], FactSet],
) -> None:
    facts = build(soud())
    company = {fact.id for fact in facts.facts if fact.id.startswith("company.")}
    assert company == {"company.cik", "company.name", "company.entity_type", "company.ticker.soud"}


def test_the_mixed_case_memo_is_the_recorded_one() -> None:
    recorded = texts_v2()["lotus"]
    assert fact_set_digest(v1(mixed())) == fact_set_digest(v1(recorded))
    assert fact_set_digest(v2(mixed())) == fact_set_digest(v2(recorded))
