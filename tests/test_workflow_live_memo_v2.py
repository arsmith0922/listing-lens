"""The second live memo, kept as a fixture (D93): AGM Group, made by listinglens-memo at 18:47:47
UTC on December 19, 2026, the first v2 record kept as evidence. The record loads by its own format
under today's checker, the page and the plain text are rebuilt from it to the byte, the manifest
gives the run's bytes and its time, the run's facts and its one call's cost are pinned (the cost
twice, by the shipped price table and by hand from the rates of its version), the files hold no
address, key, local path or trace id, the page passes the v2 page checks, D92's two rules are seen
on the writer's own words, and the v2 checker is held to the one the record was kept under (D90).
It reads only the fixture and the shipped price table: no model, no network, no clock."""

from __future__ import annotations

import base64
import hashlib
import html
import json
import re
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from listinglens.llm import load_price_table
from listinglens.llm.cost import price_usage
from listinglens.llm.ledger import RunTotals
from listinglens.memo.narrative_v2 import SECTIONS_V2
from listinglens.memo.render_fill_v2 import render_memo_v2
from listinglens.memo.render_sources import ALLOWED_HOSTS
from listinglens.memo.values import CompanyValue, CountValue, VerdictValue
from listinglens.workflow.record_v2 import RECORD_FORMAT_V2, MemoRecordV2, load_record, record_json
from listinglens.workflow.save import folder_name, memo_files
from listinglens.workflow.verify import check_record
from tests.page_support import walk

FOLDER = Path(__file__).parent / "fixtures" / "memos" / "agmh-live-2"
NAMES = ("record.json", "memo.html", "memo.txt")
SAVED = {name: (FOLDER / name).read_bytes() for name in NAMES}
PINNED = {
    "record.json": ("7b091d3a45b1493409db8059a659b0717deea4f7721af0409b4c5d32c5cf15e9", 94_379),
    "memo.html": ("005f740f9a23fd5a9612461549889c00ea716b8e315dd06c863ee59aaf7adeaf", 50_233),
    "memo.txt": ("27743bc14d92455e21c63f03614790841cac78f606ff6b8cb18e6dd4a9c003d5", 22_384),
}
RECORDED_AT = "2026-12-19T18:47:47Z"
# Claude Sonnet 5.5 in the price table of version 1, dollars per million tokens, written out here.
RATES = {
    "input": Decimal("2.00"),
    "cache_write_5m": Decimal("2.50"),
    "cache_write_1h": Decimal("4.00"),
    "cache_read": Decimal("0.10"),
    "output": Decimal("10.00"),
}
CHARGE = Decimal("0.07793100")
TRACE = b"a06315815214276bbaf6a960aa78ca36"  # the run's Langfuse trace id, printed, never saved
EMAIL = re.compile(rb"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
BANNED = (b"sk-ant", b"LISTINGLENS_", b"SEC_EDGAR", b"C:\\", b"\\Users\\")
BANNED_V2 = (*BANNED, b"sk-lf-", b"pk-lf-", TRACE)  # D75's, Langfuse's key prefixes, the trace id
FLAG_COUNTS = {
    "flags.window.all": 14,
    "flags.window.high": 9,
    "flags.window.medium": 5,
    "flags.window.kind.exchange_deficiency_notice": 5,
    "flags.window.kind.exchange_delisting_step": 2,
    "flags.window.kind.late_filing_notice": 3,
    "flags.window.kind.missed_annual_report": 2,
    "flags.window.kind.reported_auditor_change": 2,
    "flags.before.all": 13,
    "flags.before.high": 6,
    "flags.before.medium": 7,
    "flags.before.omitted": 3,
}
FILING_COUNTS = {
    "filings.returned": 20,
    "filings.total_matching": 259,
    "filings.omitted": 239,
    "filings.form.6-k": 11,
    "filings.form.20-f": 1,
}
PHRASE = "this is an initial public offering"
KEPT_UNDER = ("memo-record-v2", "78766850b6a996c448dfdfb5cf2039f0027252d682b5ff779f0051110652b379")
FORMAT_RULE = (
    "agmh-live-2 was kept under memo-record-v2 at this digest: a change to the v2 checker needs a "
    "new format or a rule version, and a decision on how this record is read (D90, D93)"
)


def record() -> MemoRecordV2:
    loaded = load_record(SAVED["record.json"])
    assert isinstance(loaded, MemoRecordV2)
    return loaded


def test_the_saved_files_are_the_bytes_of_the_live_run() -> None:
    for name, (digest, size) in PINNED.items():
        assert (hashlib.sha256(SAVED[name]).hexdigest(), len(SAVED[name])) == (digest, size), name
    assert not SAVED["record.json"].endswith(b"\n")
    for name in ("memo.html", "memo.txt"):
        assert SAVED[name].endswith(b"\n") and not SAVED[name].endswith(b"\n\n")


def test_the_manifest_gives_each_files_bytes_and_the_time_of_the_run() -> None:
    entries = json.loads((FOLDER / "manifest.json").read_bytes())
    expected = [
        {
            "bytes": size,
            "file": name,
            "recorded_at": RECORDED_AT,
            "sha256": digest,
            "source": "live",
        }
        for name, (digest, size) in sorted(PINNED.items())
    ]
    assert entries == expected
    assert datetime.fromisoformat(RECORDED_AT) == record().created_at


def test_the_record_loads_by_its_format_as_v2_and_holds_together() -> None:
    loaded = record()
    assert loaded.format == RECORD_FORMAT_V2 == "memo-record-v2"
    check_record(loaded)
    assert record_json(loaded).encode("ascii") == SAVED["record.json"]


def test_the_page_and_the_text_are_rebuilt_from_the_record_to_the_byte() -> None:
    loaded = record()
    rebuilt = memo_files(loaded)
    assert sorted(rebuilt) == sorted(NAMES)
    for name, saved in SAVED.items():
        assert rebuilt[name].encode("ascii") == saved, name
    assert folder_name(loaded) == "AGMH-20261219T184747Z"


def test_the_runs_facts_are_pinned() -> None:
    loaded = record()
    context = loaded.run_context
    values = [fact.value for fact in loaded.fact_set.facts]
    company = {value.field: value.text for value in values if isinstance(value, CompanyValue)}
    counts = {value.name: value.count for value in values if isinstance(value, CountValue)}
    assert loaded.created_at == datetime(2026, 12, 19, 18, 47, 47, tzinfo=UTC)
    assert context.evaluated_on == date(2026, 12, 19)
    assert (context.listing_type, context.pathway) == ("continued", "traditional_ipo")
    assert (context.tier_how, context.requested_tier) == ("directory", None)
    assert context.directory.stamp == "1218202618:01"
    assert (loaded.writer.model, loaded.writer.effort) == ("claude-sonnet-5-5", "medium")
    assert (loaded.attempts, loaded.first_findings) == (1, ())
    assert [call.purpose for call in loaded.calls] == ["memo.writer"]
    assert loaded.totals == RunTotals(
        attempts=1, tokens=20_422, dollars=CHARGE, failed_calls=0, price_table_version=1
    )
    assert (company["name"], company["cik"], company["ticker"]) == (
        "AGM GROUP HOLDINGS, INC.",
        "0001705402",
        "AGMH",
    )
    verdicts = [(value.tier, value.verdict) for value in values if isinstance(value, VerdictValue)]
    assert verdicts == [("capital", "cannot_determine")]
    assert {name: n for name, n in counts.items() if name.startswith("flags.")} == FLAG_COUNTS
    assert {name: n for name, n in counts.items() if name in FILING_COUNTS} == FILING_COUNTS
    claims = loaded.narrative.claims()
    assert len(claims) == 33
    assert {section for section, _, _ in claims} == set(SECTIONS_V2) and len(SECTIONS_V2) == 10


def test_the_calls_cost_is_its_usage_at_the_shipped_prices_and_by_hand() -> None:
    loaded = record()
    table = load_price_table()
    assert table.table_version == loaded.totals.price_table_version == 1
    (call,) = loaded.calls
    usage = call.usage
    assert usage is not None
    shipped = price_usage(usage, table.prices_for(call.requested_model)).total
    by_hand = (
        usage.input_tokens * RATES["input"]
        + usage.cache_write_5m_tokens * RATES["cache_write_5m"]
        + usage.cache_write_1h_tokens * RATES["cache_write_1h"]
        + usage.cache_read_tokens * RATES["cache_read"]
        + usage.output_tokens * RATES["output"]
    ) / Decimal(1_000_000)
    assert shipped == by_hand == call.charged_usd == loaded.totals.dollars == CHARGE
    assert call.charged_tokens == usage.prompt_tokens + usage.output_tokens == loaded.totals.tokens
    assert (usage.input_tokens, usage.cache_write_5m_tokens, usage.output_tokens) == (
        12_278,
        3_742,
        4_402,
    )


def test_the_files_are_ascii_with_lf_and_hold_no_address_key_local_path_or_trace() -> None:
    for name, data in SAVED.items():
        assert data.isascii() and b"\r" not in data, name
        assert EMAIL.search(data) is None, name
        assert [banned for banned in BANNED_V2 if banned in data] == [], name
        assert b"langfuse" not in data.lower(), name


def test_the_page_passes_the_v2_page_checks() -> None:
    # Imported here, not at the top, as in D75's test: test_memo_page_safety builds D73's pages
    # when it is imported, and the v2 checks import it, so a change that broke them would
    # otherwise stop this file from being collected and hide which checks above still hold.
    from tests.test_memo_page_safety import REL, csp_of
    from tests.test_memo_page_safety_v2 import allowed_href_v2, allowed_v2

    loaded = record()
    parsed = walk(SAVED["memo.html"].decode("ascii"))
    assert parsed.declarations == ["doctype html"]
    assert [(tag, attrs) for tag, attrs in parsed.starts if not allowed_v2(tag, attrs)] == []
    (style,) = [text for tag, text in parsed.texts if tag == "style"]
    digest = base64.b64encode(hashlib.sha256(style.encode("ascii")).digest()).decode("ascii")
    assert csp_of(parsed) == (
        f"default-src 'none'\x3b style-src 'sha256-{digest}'\x3b base-uri 'none'\x3b "
        "form-action 'none'"
    )
    memo = render_memo_v2(loaded.narrative, loaded.fact_set)
    shown = [
        flag
        for section in memo.sections
        for claim in section.claims
        if claim.disclosure is not None
        for flag in claim.disclosure.flags
    ]
    checked = {link for source in memo.sources for link in source.links}
    checked |= {flag.flag.link for flag in shown if flag.quote is None}
    documents = {flag.document for flag in shown if flag.quote is not None}
    ids = {value for _, attrs in parsed.starts if (value := attrs.get("id"))}
    links = [attrs for tag, attrs in parsed.starts if tag == "a"]
    hrefs = [attrs["href"] or "" for attrs in links]
    assert hrefs and all(allowed_href_v2(href) for href in hrefs)
    assert all(href[1:] in ids for href in hrefs if href.startswith("#"))
    external = [attrs for attrs in links if not (attrs["href"] or "").startswith("#")]
    outside = {attrs["href"] or "" for attrs in external}
    assert {href for href in outside if "#" not in href} <= checked
    assert {href.split("#")[0] for href in outside if "#" in href} <= documents
    assert all(h.startswith("https://") and h.split("/")[2] in ALLOWED_HOSTS for h in outside)
    assert all(attrs.get("rel") == REL for attrs in external)


def test_d92_drops_the_writers_own_marks_around_the_phrase_in_the_live_memo() -> None:
    assert 'settled by the phrase "{route:phrase}".' in record().narrative.route.claims[0].text
    text, page = (SAVED[name].decode("ascii") for name in ("memo.txt", "memo.html"))
    marked = f'"{PHRASE}"'
    assert (text.count(PHRASE), text.count(marked), text.count('""')) == (1, 1, 0)
    escaped = (html.escape(marked), html.escape('""'))
    assert (page.count(PHRASE), page.count(escaped[0]), page.count(escaped[1])) == (1, 1, 0)


def test_d92_keeps_the_writers_article_before_the_form() -> None:
    written = record().narrative.filings.claims[1].text
    assert "The latest is a {filing.0001185185-26-005460:form_type} filed" in written
    for name in ("memo.txt", "memo.html"):
        assert SAVED[name].decode("ascii").count("The latest is a 6-K filed") == 1, name


def test_the_v2_checker_is_still_the_one_this_record_was_kept_under() -> None:
    """D90's rule, in force from D93: while agmh-live-2 is kept, the v2 record format and the
    digest of what decides the v2 checker's verdict stay the ones it was kept under. The format
    pin alone can be moved with its name kept, as D90 did before any v2 record was kept."""
    # Imported here, as the page checks are, so that this file is collected even if it breaks.
    from tests.test_workflow_record_format_v2 import decider, pin_of

    assert record().format == KEPT_UNDER[0]
    assert (RECORD_FORMAT_V2, pin_of(decider())) == KEPT_UNDER, FORMAT_RULE
