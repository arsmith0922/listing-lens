"""list_red_flags through the tool service (D82), on the recorded stack at 2026-10-31 and
2026-11-25: each of the twelve asking for exactly its documents (the IPO header and the Form 25s,
never the counterparty, then since D84 the 6-K notice search and the 6-Ks it reads), its flags,
counts, history and deadlines the hand oracles' apart from the 6-K kinds, which
tests/test_tools_notices.py checks, capped as approved; the same lookups as classify_pathway's,
through one shared step; GE's whole result written by hand; a Form 25 that cannot be read, or one
read as struck; and the arguments."""

from __future__ import annotations

import ast
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from listinglens.core.errors import CompanyNotFound
from listinglens.tools.args import (
    ClassifyPathwayArgs,
    GetIssuerStructureArgs,
    ListRedFlagsArgs,
)
from listinglens.tools.models_flags import FlagView, ListRedFlagsResult
from tests.conftest import EDGAR_FIXTURES_DIR, Route
from tests.flags_oracles import AT_2026_11_25
from tests.flags_oracles_more import AT_2026_10_31
from tests.flags_rows import Dl, F
from tests.flags_tool_literals import GE
from tests.issuer_support import RECORDED
from tests.notice_flags_oracles import AT_2026_11_25 as SIX_AT_2026_11_25
from tests.notice_tool_oracles import SIX_CONTEXT, SIX_FLAGS, notice_requests
from tests.test_tools_classify_pathway import LUCID, S1, header_requests
from tests.test_tools_form25_lookups import NUMBERS, W, raw_url
from tests.tools_stack import NOW, form25_url, recorded_service
from tests.warning_tool_oracles import (
    EXPECTED,
    WARNING_CONTEXT,
    WARNING_FLAGS,
    at_earlier,
    warning_requests,
)

DAY = datetime(2026, 11, 25, 12, 0, tzinfo=UTC)
SERVICE = Path(__file__).resolve().parents[1] / "src" / "listinglens" / "tools" / "service.py"
STEPS = SERVICE.with_name("route_steps.py")
# What each company asks for beyond get_issuer_structure's reads, in order: classify_pathway's,
# without the counterparty (D82), then the notice step's (D84, in notice_requests), then the
# auditor-change and going-concern searches' (D87, in warning_requests).
EXTRA: dict[str, list[str]] = {
    "lucid": [*header_requests(LUCID, S1), form25_url("lucid", W)],
    **{s: [form25_url(s, NUMBERS[s])] for s in ("lcaa", "luckin", "puda", "credit_suisse")},
}


def call(
    tmp_path: Path, stem: str, start: datetime = DAY, overrides: dict[str, Route] | None = None
) -> tuple[ListRedFlagsResult, list[str]]:
    with recorded_service(tmp_path, overrides=overrides, start=start) as (service, routed, _):
        result = service.list_red_flags(ListRedFlagsArgs(cik=str(RECORDED[stem])))
    return result, list(routed.requested)


def shown(flags: tuple[FlagView, ...]) -> list[F]:
    return [
        F(
            kind=f.kind,
            on=f.on.isoformat(),
            accession=f.filing.accession_no or "",
            item=f.item,
            period=None if f.period is None else f.period.isoformat(),
            report=None if f.report is None else f.report.accession_no,
        )
        for f in flags
    ]


def deadline_view(result: ListRedFlagsResult) -> Dl:
    d = result.deadlines
    return Dl(
        status=d.status,
        side=d.side,
        year_end=d.fiscal_year_end,
        first=None if d.first_annual_report is None else d.first_annual_report.accession_no,
        latest=None if d.latest_annual_report is None else d.latest_annual_report.accession_no,
        changes=tuple(change.accession_no or "" for change in d.cycle_changes),
        checked=d.years_checked,
        next=None if d.next_deadline is None else d.next_deadline.isoformat(),
        stop=None
        if d.stopped_by is None
        else (d.stopped_by.kind, d.stopped_by.filing.accession_no or ""),
    )


@pytest.mark.parametrize("start", [NOW, DAY], ids=["2026-10-31", "2026-11-25"])
@pytest.mark.parametrize("stem", sorted(RECORDED))
def test_each_company_through_the_tool(tmp_path: Path, stem: str, start: datetime) -> None:
    cik = str(RECORDED[stem])
    with recorded_service(tmp_path / "s", start=start) as (service, routed, _):
        service.get_issuer_structure(GetIssuerStructureArgs(cik=cik))
        asked = list(routed.requested)
    result, requested = call(tmp_path / "f", stem, start)
    before = [*asked, *EXTRA.get(stem, []), *notice_requests(stem, start.date())]
    assert requested == [*before, *warning_requests(stem, start.date(), fetched=before)]
    window, history, context_in, context_before, facts = AT_2026_11_25[stem]
    if start == NOW:
        context_in, context_before = AT_2026_10_31.get(stem, (context_in, context_before))
    six_before = len(SIX_AT_2026_11_25.get(stem, ([], [], {}, {}))[1])  # the same at both days
    # D87's kinds are written in tests/warning_tool_oracles.py and checked in
    # tests/test_tools_warnings.py; here they only count toward the history's ten.
    found = EXPECTED[stem] if start == DAY else at_earlier(stem)
    first = result.window.first_day
    warning_before = sum(s.on < first for s in (*found.changes, *found.doubts))
    skip = SIX_FLAGS | WARNING_FLAGS
    assert [f for f in shown(result.flags) if f.kind not in skip] == window
    older = [f for f in shown(result.history) if f.kind not in skip]
    assert older == history[: len(older)]  # the newest of D82's, whatever else is newer
    assert result.history_omitted == max(len(history) + six_before + warning_before - 10, 0)
    counts = {c.kind: (c.in_window, c.before_window) for c in result.flag_counts}
    counts = {k: n for k, n in counts.items() if k not in skip}
    assert {k: n for k, (n, _) in counts.items() if n} == _by_kind(window)
    assert {k: n for k, (_, n) in counts.items() if n} == _by_kind(history)
    context = [c for c in result.context if c.kind not in SIX_CONTEXT | WARNING_CONTEXT]
    assert {c.kind: c.in_window for c in context if c.in_window} == context_in
    assert {c.kind: c.before_window for c in context if c.before_window} == context_before
    assert all(len(c.cited) == min(c.in_window, 5) for c in result.context)
    assert deadline_view(result) == facts


def _by_kind(flags: list[F]) -> dict[str, int]:
    found: dict[str, int] = {}
    for flag in flags:
        found[flag.kind] = found.get(flag.kind, 0) + 1
    return found


@pytest.mark.parametrize("stem", sorted(RECORDED))
def test_the_lookups_are_classify_pathway_s_through_one_shared_step(
    tmp_path: Path, stem: str
) -> None:
    with recorded_service(tmp_path, start=DAY) as (service, _, _):
        flags = service.list_red_flags(ListRedFlagsArgs(cik=str(RECORDED[stem])))
        route = service.classify_pathway(ClassifyPathwayArgs(cik=str(RECORDED[stem])))
    assert flags.ipo_header_lookup == route.ipo_header_lookup
    assert flags.form25_lookups == route.form25_lookups


def calls_in(path: Path) -> list[str]:
    return [
        node.func.id if isinstance(node.func, ast.Name) else node.func.attr
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name | ast.Attribute)
    ]


def test_the_form_25_steps_exist_once_in_the_route_steps() -> None:
    """One shared step (D82): the IPO header, the Form 25 loop and the reader each called once,
    in the route steps since D96, and the service calls the step once from each tool."""
    service, steps = calls_in(SERVICE), calls_in(STEPS)
    assert service.count("removal_step") == 2
    for name in ("read_form25", "removal_to_check", "ipo_header_to_check", "_form25_lookups"):
        assert (service.count(name), steps.count(name)) == (0, 1), name


def test_ge_on_the_tool_day_is_the_hand_written_result(tmp_path: Path) -> None:
    result, _ = call(tmp_path, "ge", NOW)
    assert result.model_dump(mode="json") == GE


def test_a_form_25_that_cannot_be_read_is_shown_and_never_flagged(tmp_path: Path) -> None:
    """Lucid's 25-NSE unread: no reading, so it stays the company's delisting and the notice of
    2021-10-08 is matched to it as own_delisting."""
    result, _ = call(tmp_path, "lucid", overrides={raw_url("lucid", W): (404, b"not found")})
    assert [(f.status, f.error) for f in result.form25_lookups] == [
        ("unavailable", "filing_not_found")
    ]
    matched = next(c for c in result.context if c.kind == "listing_notice_matched")
    assert matched.before_window == 1
    assert "exchange_struck_class" not in {f.kind for f in (*result.flags, *result.history)}


def test_a_class_removal_marked_b_is_an_exchange_struck_class(tmp_path: Path) -> None:
    """Lucid's warrants' 25-NSE served marked 12d2-2(b): a struck class on 2021-10-12, and the
    notice of 2021-10-08 near it a flag, since only a class removal marked (a) explains one."""
    marked = (
        (EDGAR_FIXTURES_DIR / "form25_lucid_25nse.xml")
        .read_bytes()
        .replace(b"17 CFR 240.12d2-2(a)(2)", b"17 CFR 240.12d2-2(b)")
    )
    result, _ = call(tmp_path, "lucid", overrides={raw_url("lucid", W): (200, marked)})
    struck = [f for f in shown(result.history) if f.kind == "exchange_struck_class"]
    assert struck == [F("exchange_struck_class", "2021-10-12", W)]
    notices = [f.on for f in shown(result.history) if f.kind == "listing_notice"]
    assert "2021-10-08" in notices
    assert result.history_omitted == 0


def test_an_unread_ipo_header_is_shown_and_the_form_25_still_read(tmp_path: Path) -> None:
    page = header_requests(LUCID, S1)[1]
    result, _ = call(tmp_path, "lucid", overrides={page: (503, b"busy")})
    assert (result.ipo_header_lookup.status, result.ipo_header_lookup.error) == (
        "unavailable",
        "upstream_error",
    )
    assert [f.status for f in result.form25_lookups] == ["read"]


def test_an_unknown_company_is_company_not_found(tmp_path: Path) -> None:
    with recorded_service(tmp_path) as (service, _, _), pytest.raises(CompanyNotFound):
        service.list_red_flags(ListRedFlagsArgs(cik="9999999"))


@pytest.mark.parametrize("extra", [{"cutoff": "2020-01-01"}, {"as_of": "2020-01-01"}])
def test_the_tool_takes_exactly_one_company_and_no_date(extra: dict[str, str]) -> None:
    assert set(ListRedFlagsArgs.model_fields) == {"cik", "ticker", "name"}
    with pytest.raises(ValidationError):
        ListRedFlagsArgs.model_validate({"cik": "1679788", **extra})
