"""The record of a v2 memo (D88, rulings 2 to 5 of commit 4): MemoRecordV2 beside MemoRecord with
the same fields, load_record reading the format first, the validator reading each record under its
own layout, and the v2 record's ASCII escape and its round trip. A v1 record loads, holds together
and is written byte for byte as before."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest
from pydantic import ValidationError

from listinglens.core.errors import RecordInvalid
from listinglens.memo.checker import CheckFinding
from listinglens.memo.narrative_v2 import NarrativeV2
from listinglens.memo.statements import STATEMENT_IDS
from listinglens.memo.statements_v2 import STATEMENT_IDS_V2
from listinglens.workflow.record import MemoRecord
from listinglens.workflow.record_v2 import (
    RECORD_FORMAT_V2,
    MemoRecordV2,
    load_record,
    record_json,
)
from listinglens.workflow.verify import FORMAT_V2, check_record
from tests.memo_v2_draft import agmh_sections, fact, narrative_v2_of
from tests.record_support import record_of, retried_record_of
from tests.record_support_v2 import ABOVE, DASH, agmh_built, edited_facts, record_v2

LIVE = Path(__file__).parent / "fixtures" / "memos" / "agmh-live-1" / "record.json"
FACT_SET_WORDS = "the fact set's format is not the record's"
FINDING_WORDS = "a first finding names a rule this format's checker does not have"


def accused() -> NarrativeV2:
    sections = agmh_sections()
    sections["red_flags"] = [
        *sections["red_flags"],
        fact("The notices suggest fraud.", "flags.window"),
    ]
    return narrative_v2_of(sections)


Make = Callable[[], MemoRecord | MemoRecordV2]
REFUSED: dict[str, tuple[str, str, Make]] = {
    "the v1 format on a v2 record": (
        "format",
        "the format is not the current one",
        lambda: record_v2().model_copy(update={"format": "memo-record-v1"}),
    ),
    "a v1 fact set on a v2 record": (
        "format",
        FACT_SET_WORDS,
        lambda: record_v2().model_copy(update={"fact_set": record_of("agmh.one").fact_set}),
    ),
    "a v2 fact set on a v1 record": (
        "format",
        FACT_SET_WORDS,
        lambda: record_of("agmh.one").model_copy(update={"fact_set": agmh_built().facts}),
    ),
    "the v1 statements on a v2 record": (
        "statements",
        "the statements are not the current ones in order",
        lambda: record_v2().model_copy(update={"statements": STATEMENT_IDS}),
    ),
    "the v2 statements in another order": (
        "statements",
        "the statements are not the current ones in order",
        lambda: record_v2().model_copy(update={"statements": STATEMENT_IDS_V2[::-1]}),
    ),
    "a v2 narrative with an accusation word": (
        "narrative",
        "it fails the checker: accusation_phrase",
        lambda: record_v2().model_copy(update={"narrative": accused()}),
    ),
    "a v2 rule among a v1 record's first findings": (
        "attempts",
        FINDING_WORDS,
        lambda: retried_record_of("agmh.one").model_copy(
            update={
                "first_findings": (
                    CheckFinding(rule="accusation_phrase", section="filings", claim_index=0),
                )
            }
        ),
    ),
}


def test_the_v2_record_holds_together_and_has_the_v1_records_fields() -> None:
    record = record_v2()
    check_record(record)
    assert list(MemoRecordV2.model_fields) == list(MemoRecord.model_fields)
    assert MemoRecordV2.model_fields["narrative"].annotation is NarrativeV2
    assert RECORD_FORMAT_V2 == FORMAT_V2 == record.format == "memo-record-v2"
    assert record.statements == STATEMENT_IDS_V2


@pytest.mark.parametrize("scenario", sorted(REFUSED))
def test_each_misuse_is_refused_by_its_check_with_its_words(scenario: str) -> None:
    check, words, make = REFUSED[scenario]
    with pytest.raises(RecordInvalid) as refused:
        check_record(make())
    assert (refused.value.check, refused.value.detail) == (check, words)


def test_a_v2_record_loads_with_its_own_model() -> None:
    record = record_v2()
    loaded = load_record(record_json(record))
    assert isinstance(loaded, MemoRecordV2) and loaded == record


def test_agmh_live_1_loads_as_a_v1_record_holds_together_and_writes_its_saved_bytes() -> None:
    saved = LIVE.read_bytes()
    loaded = load_record(saved)
    assert type(loaded) is MemoRecord
    check_record(loaded)
    assert record_json(loaded).encode("ascii") == saved


def test_an_unknown_format_keeps_todays_check_and_words() -> None:
    text = LIVE.read_text(encoding="ascii")
    unknown = text.replace('"format":"memo-record-v1"', '"format":"memo-record-v3"', 1)
    assert unknown != text
    with pytest.raises(RecordInvalid) as refused:
        load_record(unknown)
    assert (refused.value.check, refused.value.detail) == (
        "format",
        "the format is not the current one",
    )
    with pytest.raises(ValidationError):
        load_record("not a record")


def test_the_v2_record_is_ascii_with_lowercase_escapes_and_round_trips() -> None:
    record = record_v2()
    text = record_json(record)
    assert text.isascii()
    counts = [text.count(escape) for escape in ("\\u201c", "\\u201d", "\\u2019", "\\t")]
    assert counts == [17, 17, 9, 4]
    assert "\\u201C" not in text and "\\u201D" not in text
    assert json.loads(text) == json.loads(record.model_dump_json())
    assert load_record(text) == record


def test_the_fourth_character_and_one_above_u_ffff_are_escaped_and_round_trip() -> None:
    record = record_v2(fact_set=edited_facts())
    text = record_json(record)
    assert text.isascii()
    assert "\\u2014\\ud83d\\ude00" in text
    loaded = load_record(text)
    assert loaded == record
    assert any(q.anchor_text.endswith(DASH + ABOVE) for q in loaded.fact_set.quotes.values())


def test_a_v1_record_is_written_as_model_dump_json_writes_it() -> None:
    record = record_of("agmh.one")
    assert record_json(record) == record.model_dump_json()
