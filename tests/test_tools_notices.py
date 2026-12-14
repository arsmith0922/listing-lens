"""list_red_flags' 6-K notice part through the tool (D84), on the recorded stack at 2026-10-31 and
2026-11-25: for each company whose record holds a 6-K, the search and the documents it reads, in
order and within the bound; its 6-K flags and context as written by hand; each quote commit 2's
oracle for the document read; the mentions; and the notice search whole. CNFinance's and DDC's
whole results through the tool. The step exists once, outside the service, and calls the
recorder's own functions."""

from __future__ import annotations

import ast
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from listinglens.tools.args import GetIssuerStructureArgs, ListRedFlagsArgs
from listinglens.tools.models_flags import ListRedFlagsResult
from listinglens.tools.models_removal import QuoteView
from listinglens.tools.models_warnings import PassageQuoteView
from tests.flags_rows import F
from tests.notice_flags_oracles import AT_2026_11_25, WHOLE
from tests.notice_oracles import AGM, NoticeOracle
from tests.notice_oracles_more import MORE
from tests.notice_tool_oracles import (
    AGM_LIMIT_REACHED,
    AT_2026_10_31_CONTEXT,
    CIKS,
    DOCS,
    SIX_CONTEXT,
    SIX_FLAGS,
    notice_requests,
    read_at,
)
from tests.test_tools_list_red_flags import deadline_view, shown
from tests.tools_stack import NOW, recorded_service
from tests.warning_tool_oracles import WARNING_CONTEXT, WARNING_FLAGS, warning_requests

DAY = datetime(2026, 11, 25, 12, 0, tzinfo=UTC)
TOOLS = Path(__file__).resolve().parents[1] / "src" / "listinglens" / "tools"
BOUND = 28  # beyond get_issuer_structure's reads: D82's five, three pages and 20 documents
ORACLES: dict[tuple[str, str], NoticeOracle] = {(o.filing, o.document): o for o in (*AGM, *MORE)}
DAYS = pytest.mark.parametrize("start", [NOW, DAY], ids=["2026-10-31", "2026-11-25"])


def call(tmp_path: Path, stem: str, start: datetime) -> tuple[ListRedFlagsResult, list[str]]:
    """The tool's result, and its requests beyond get_issuer_structure's."""
    cik = str(CIKS[stem])
    with recorded_service(tmp_path / "s", start=start) as (service, routed, _):
        service.get_issuer_structure(GetIssuerStructureArgs(cik=cik))
        asked = list(routed.requested)
    with recorded_service(tmp_path / "f", start=start) as (service, routed, _):
        result = service.list_red_flags(ListRedFlagsArgs(cik=cik))
    assert routed.requested[: len(asked)] == asked
    return result, list(routed.requested[len(asked) :])


def quoted(
    quote: QuoteView | PassageQuoteView | None, accession: str, document: str, section: str
) -> bool:
    """Whether the quote is commit 2's oracle for the document read: a text quote (D84)."""
    oracle = ORACLES[(accession, document)]
    return isinstance(quote, QuoteView) and (
        quote.accession_no,
        quote.document_name,
        quote.section_label,
        quote.char_start,
        quote.char_end,
        quote.anchor_text,
    ) == (accession, document, section, oracle.start, oracle.end, oracle.anchor)


def six_part(stem: str, day: date) -> tuple[list[F], list[F], dict[str, int], dict[str, int]]:
    """The 6-K flags in and before the window and the two 6-K context kinds' counts."""
    if stem in WHOLE[day.isoformat()]:
        window, history, context_in, context_before, _ = WHOLE[day.isoformat()][stem]
        six = (
            [f for f in window if f.kind in SIX_FLAGS],
            [f for f in history if f.kind in SIX_FLAGS],
        )
        keep = (
            {k: n for k, n in context_in.items() if k in SIX_CONTEXT},
            {k: n for k, n in context_before.items() if k in SIX_CONTEXT},
        )
        return six[0], six[1], keep[0], keep[1]
    if stem not in AT_2026_11_25:
        return [], [], {}, {}
    window, history, context_in, context_before = AT_2026_11_25[stem]
    if day == NOW.date():
        window = [f for f in window if date.fromisoformat(f.on) <= day]
        context_in, context_before = AT_2026_10_31_CONTEXT.get(stem, (context_in, context_before))
    return window, history, context_in, context_before


@DAYS
@pytest.mark.parametrize("stem", sorted(DOCS))
def test_each_notice_company_through_the_tool(tmp_path: Path, stem: str, start: datetime) -> None:
    day = start.date()
    result, requested = call(tmp_path, stem, start)
    # D87's two searches come after the notice step; tests/test_tools_warnings.py checks them.
    pages = [url for url in warning_requests(stem, day) if "search-index" in url]
    before = requested[: requested.index(pages[0])] if pages else requested
    assert requested == [*before, *warning_requests(stem, day, fetched=before)]
    if stem in WHOLE["2026-11-25"]:
        assert before == notice_requests(stem, day)
    assert before[-len(notice_requests(stem, day)) :] == notice_requests(stem, day)
    assert len(before) <= BOUND
    docs = {d.accession: d for d in read_at(stem, day)}
    window, history, context_in, context_before = six_part(stem, day)
    assert [f for f in shown(result.flags) if f.kind in SIX_FLAGS] == window
    assert [f for f in shown(result.history) if f.kind in SIX_FLAGS] == history
    context = [c for c in result.context if c.kind in SIX_CONTEXT]
    assert {c.kind: c.in_window for c in context if c.in_window} == context_in
    assert {c.kind: c.before_window for c in context if c.before_window} == context_before
    for flag in (f for f in (*result.flags, *result.history) if f.kind not in WARNING_FLAGS):
        filed = flag.filing.accession_no or ""
        wanted = flag.kind in SIX_FLAGS
        assert (flag.quote is not None) == wanted
        if wanted:
            assert quoted(flag.quote, filed, docs[filed].document, "Exchange notice")
    for entry in (e for c in context for e in c.cited):
        filed = entry.filing.accession_no or ""
        assert quoted(entry.quote, filed, docs[filed].document, "Exchange notice")
    mentions = [d for d in docs.values() if d.mention]
    assert [m.filing.accession_no for m in result.mentions] == [d.accession for d in mentions]
    for mention, doc in zip(result.mentions, mentions, strict=True):
        assert quoted(mention.quote, doc.accession, doc.document, "Search match")
    limit = AGM_LIMIT_REACHED if stem == "agmh" else ()
    search = result.notice_search
    read = len(docs)
    assert (search.status, search.error, search.truncated) == ("read", None, False)
    assert (search.matched, search.read, search.limit_reached, search.not_in_record) == (
        read + len(limit),
        read,
        len(limit),
        0,
    )
    rules = (None, None) if read == 0 else ("1", "1")
    assert (search.text_rules, search.reading_rules) == rules
    assert [
        (n.status, n.filing.accession_no if n.filing else None) for n in search.notice_lookups
    ] == [("limit_reached", accession) for accession in limit]
    assert all(c.looked_for for c in result.flag_counts)


@DAYS
@pytest.mark.parametrize("stem", ["cnfinance", "ddc"])
def test_cnfinance_and_ddc_whole_through_the_tool(
    tmp_path: Path, stem: str, start: datetime
) -> None:
    result, _ = call(tmp_path, stem, start)
    window, history, context_in, context_before, facts = WHOLE[start.date().isoformat()][stem]
    # D87's kinds are written in tests/warning_tool_oracles.py and checked there.
    assert [f for f in shown(result.flags) if f.kind not in WARNING_FLAGS] == window
    assert [f for f in shown(result.history) if f.kind not in WARNING_FLAGS] == history
    context = [c for c in result.context if c.kind not in WARNING_CONTEXT]
    assert {c.kind: c.in_window for c in context if c.in_window} == context_in
    assert {c.kind: c.before_window for c in context if c.before_window} == context_before
    assert deadline_view(result) == facts


def test_agm_group_s_counts_reach_every_reading(tmp_path: Path) -> None:
    """Twenty read: seven flags in the window, three before it, regained six in it (five cited)
    and one before it, and three mentions; the two oldest past the limit, cited."""
    result, _ = call(tmp_path, "agmh", NOW)
    counts = {c.kind: (c.in_window, c.before_window) for c in result.flag_counts}
    assert (counts["exchange_deficiency_notice"], counts["exchange_delisting_step"]) == (
        (5, 3),
        (2, 0),
    )
    regained = next(c for c in result.context if c.kind == "regained_compliance")
    assert (regained.in_window, regained.before_window, len(regained.cited), regained.omitted) == (
        6,
        1,
        5,
        1,
    )
    assert len(result.mentions) == 3
    assert [str(n.filing.filed_date) for n in result.notice_search.notice_lookups if n.filing] == [
        "2020-02-05",
        "2018-11-16",
    ]


def _calls(path: Path) -> list[str]:
    return [
        node.func.id if isinstance(node.func, ast.Name) else node.func.attr
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name | ast.Attribute)
    ]


def test_the_notice_step_exists_once_outside_the_service() -> None:
    """The service calls the step once and none of its parts; the step calls each of the
    recorder's functions, and the reader, once."""
    parts = ("search_needed", "notice_query", "search_documents", "notice_plan", "read_notice")
    service = _calls(TOOLS / "service.py")
    assert service.count("notice_step") == 1
    assert not set(parts) & set(service)
    step = _calls(TOOLS / "notices_step.py")
    for name in (*parts, "primary_document"):
        assert step.count(name) == 1, name
