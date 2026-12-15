"""The quote table of a memo-facts-v2 set (D88, ruling 1): flag quotes only, keyed by the flag's
fact id, each the kind of quote its flag's kind carries (a text quote for an exchange notice, a
passage for a going-concern doubt or a reported auditor change) and from its flag's own filing,
the one the flag's id is built from. Every flag of a quoted kind has its quote, a table with none
is left out of the set's text, and a memo-facts-v1 set holds none (test_memo_facts_v2_guard)."""

from __future__ import annotations

from datetime import date

import pytest
from pydantic import ValidationError

from listinglens.core.errors import FactInvalid
from listinglens.memo.canonical import canonical_json
from tests.memo_v2_sets import (
    CIK,
    HIGH,
    LATE,
    MEDIUM,
    NOTICE,
    OLDER,
    QUOTE,
    Row,
    count,
    flag,
    load,
    quotes,
    row,
    sample,
)

SECOND = "flag.exchange_deficiency_notice.2026-05-04.0000000042-26-000010"
SECOND_ROW = row("0000000042-26-000010", "6-K", date(2026, 5, 4))
SECOND_QUOTE: dict[str, object] = QUOTE | {
    "accession_no": "0000000042-26-000010",
    "anchor_text": "the Company has 180 calendar days to regain compliance",
    "char_start": 300,
    "char_end": 354,
}
PASSAGE: dict[str, object] = QUOTE | {"kind": "passage", "byte_start": 140, "byte_end": 201}
KIND = "count.flags.window.kind.exchange_deficiency_notice"


def two_notices() -> dict[str, Row]:
    """The sample with a second exchange notice in the window, and its counts."""
    rows = sample()
    rows[SECOND] = Row("primary", flag(on=date(2026, 5, 4), filed=date(2026, 5, 4)), (SECOND_ROW,))
    notice = "exchange_deficiency_notice"
    rows["count.flags.window.all"] = Row(
        "primary", count("flags.window.all", 3), (NOTICE, SECOND_ROW, LATE), (HIGH, MEDIUM, SECOND)
    )
    rows["count.flags.window.high"] = Row(
        "context", count("flags.window.high", 2), (NOTICE, SECOND_ROW), (HIGH, SECOND)
    )
    rows[KIND] = Row(
        "context",
        count("flags.window.kind." + notice, 2, notice),
        (NOTICE, SECOND_ROW),
        (HIGH, SECOND),
    )
    return rows


def test_the_quote_table_holds_each_quote_under_its_flag() -> None:
    fact_set = load(sample())
    assert list(fact_set.quotes) == [HIGH]
    assert fact_set.quotes[HIGH].model_dump(mode="json") == QUOTE
    assert '"quotes":{"flag.exchange_deficiency_notice.2026-03-02' in canonical_json(fact_set)
    load(two_notices(), {HIGH: QUOTE, SECOND: SECOND_QUOTE})


def test_a_quote_moved_to_another_flag_of_its_kind_is_refused() -> None:
    swapped = {HIGH: SECOND_QUOTE, SECOND: QUOTE}
    with pytest.raises(FactInvalid, match="a quote is not from its flag's own filing"):
        load(two_notices(), swapped)


@pytest.mark.parametrize(
    "change",
    [
        {"accession_no": "0000000042-25-000004"},
        {"accession_no": "0000000042-26-000099"},
        {"cik": "0000000043"},
    ],
    ids=["another_flags_filing", "no_flags_filing", "another_company"],
)
def test_a_quote_held_to_another_filing_is_refused(change: dict[str, object]) -> None:
    with pytest.raises(FactInvalid, match="a quote is not from its flag's own filing"):
        load(sample(), {HIGH: QUOTE | change})


@pytest.mark.parametrize("key", ["route", "count.flags.window.all", "flags.window", "nothing.here"])
def test_a_quote_keyed_to_a_fact_that_is_not_a_flag_is_refused(key: str) -> None:
    with pytest.raises(FactInvalid, match="a quote is keyed to a fact that is not a flag"):
        load(sample(), dict(sorted((quotes() | {key: QUOTE}).items())))


@pytest.mark.parametrize(
    ("key", "quote"),
    [(HIGH, PASSAGE), (MEDIUM, QUOTE | {"accession_no": LATE.accession_no}), (OLDER, PASSAGE)],
    ids=["passage_on_a_notice", "a_late_filing_notice", "a_missed_annual_report"],
)
def test_a_quote_its_flags_kind_does_not_carry_is_refused(
    key: str, quote: dict[str, object]
) -> None:
    with pytest.raises(FactInvalid, match="a quote is not the kind its flag's kind carries"):
        load(sample(), quotes() | {key: quote})


def test_a_flag_of_a_quoted_kind_has_its_quote() -> None:
    with pytest.raises(FactInvalid, match="a flag of a quoted kind has no quote"):
        load(sample(), {})
    with pytest.raises(FactInvalid, match="a flag of a quoted kind has no quote"):
        load(two_notices(), quotes())


def test_the_quote_table_is_sorted() -> None:
    with pytest.raises(FactInvalid, match="the quote table is not sorted"):
        load(two_notices(), {SECOND: SECOND_QUOTE, HIGH: QUOTE})


@pytest.mark.parametrize(
    "quote",
    [
        QUOTE | {"byte_start": 1, "byte_end": 2},
        {key: item for key, item in PASSAGE.items() if key != "byte_end"},
        QUOTE | {"kind": "reading"},
        QUOTE | {"document_name": "../notice.htm"},
        QUOTE | {"anchor_text": ""},
        QUOTE | {"char_start": -1},
        QUOTE | {"url": "https://www.sec.gov/"},
    ],
    ids=["text_with_bytes", "passage_without_end", "kind", "path", "empty", "negative", "url"],
)
def test_a_quote_holds_the_parts_of_its_kind_and_nothing_else(quote: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        load(sample(), {HIGH: quote})


def test_a_quote_ends_after_it_begins() -> None:
    with pytest.raises(FactInvalid, match="a quote ends before it begins"):
        load(sample(), {HIGH: QUOTE | {"char_end": 120}})


def test_the_anchor_text_keeps_the_filings_own_characters() -> None:
    text = "the \u201cNotice\u201d\tstated the Company\u2019s shares"
    fact_set = load(sample(), {HIGH: QUOTE | {"anchor_text": text}})
    assert fact_set.quotes[HIGH].anchor_text == text
    assert canonical_json(fact_set).isascii()
    assert fact_set.quotes[HIGH].cik == CIK
