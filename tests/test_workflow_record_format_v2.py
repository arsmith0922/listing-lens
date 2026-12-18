"""The format pin of the v2 memo record (D88, commit 4, beside D72's for v1): "memo-record-v2" is
coupled to a digest over what decides the v2 checker's verdict (its 27 rules and their words, D69's
lists and the accusation list D90 froze, the ten sections and their table, where a count and a
primary fact go, the fields, the limits, the six statements) and over the v2 record's field sets.
If any of it changes, the digest changes and this test fails until a decision bumps the record
format and this pin together. D90 moved the pin for its empty-section rule and kept the name,
since no v2 record had been kept. Once one is kept as evidence, a change needs a new format."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping

import pytest
from pydantic import BaseModel

from listinglens.llm.ledger import CallRecord, RunTotals
from listinglens.memo import narrative as nar
from listinglens.memo import narrative_v2 as nv2
from listinglens.memo import rules_accusation as ra
from listinglens.memo import rules_text as rt
from listinglens.memo.canonical import dumps
from listinglens.memo.checker import CheckFinding
from listinglens.memo.checker_rules import MESSAGES_V2, RULE_ORDER_V2, message_of
from listinglens.memo.context import DirectoryContext, RunContext
from listinglens.memo.placeholders import FIELDS_V2, PLACEHOLDER
from listinglens.memo.statements_v2 import STATEMENT_IDS_V2
from listinglens.workflow.record import WriterIdentity
from listinglens.workflow.record_v2 import RECORD_FORMAT_V2, MemoRecordV2
from tests.memo_v2_draft import agmh_view
from tests.test_memo_lists_frozen import live

PINNED_FORMAT = "memo-record-v2"
PINNED_DIGEST = "78766850b6a996c448dfdfb5cf2039f0027252d682b5ff779f0051110652b379"
FAILURE = "the v2 checker changed: a decision must bump the v2 record format first"
COUNT_NAMES = (
    "filings.total",
    "gaps",
    "figures.total",
    "tier.capital.findings_breached",
    "tier.global.rules_not_measured",
    "flags.window.all",
    "flags.window.kind.late_filing_notice",
    "flags.before.omitted",
    "context.window.comment_letter",
    "other",
)
PRIMARY_CASES = (
    ("incorporation", "issuer.incorporation"),
    ("route_question", "route.question"),
    ("lookup", "lookup.classify_pathway.ipo_header"),
    ("lookup", "lookup.list_red_flags.form25"),
    ("flag", "flag.bankruptcy.2026-01-02.0000000000-26-000001"),
    ("count", "count.flags.window.all"),
    ("count", "count.tier.capital.findings_breached"),
    ("finding", "find.x"),
)
RECORD_MODELS: tuple[type[BaseModel], ...] = (
    MemoRecordV2,
    WriterIdentity,
    CallRecord,
    RunTotals,
    RunContext,
    DirectoryContext,
    CheckFinding,
)


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def decider() -> dict[str, object]:
    """Everything that decides whether a stored v2 narrative passes, and the record's field sets.
    The view is AGM Group's v2 view, whose facts commit 3c pins."""
    view = agmh_view()
    return {
        "format": RECORD_FORMAT_V2,
        "rules": [[rule, message_of(rule)] for rule in RULE_ORDER_V2],
        "frozen_lists": sha(dumps(live())),
        "accusations": list(ra.ACCUSATION_PHRASES),
        "statements": list(STATEMENT_IDS_V2),
        "sections": list(nv2.SECTIONS_V2),
        "section_kinds": {name: sorted(kinds) for name, kinds in nv2.SECTION_KINDS_V2.items()},
        "breached_count": nar.BREACHED_COUNT,
        "sections_of_count": {name: list(nv2.sections_of_count_v2(name)) for name in COUNT_NAMES},
        "primary_sections": [[k, i, nv2.primary_section_v2(k, i)] for k, i in PRIMARY_CASES],
        "placeholder_pattern": PLACEHOLDER.pattern,
        "placeholder_fields": {kind: list(fields) for kind, fields in FIELDS_V2.items()},
        "limits": [
            nar.MAX_PROSE,
            nar.MAX_PLACEHOLDERS,
            nar.RAW_TEXT_MAX,
            nar.MAX_REFS,
            nar.MAX_BASIS,
            nar.MAX_CLAIMS_PER_SECTION,
            nar.MAX_CLAIMS,
            nar.MAX_DRAFT_PROSE,
        ],
        "record_fields": {m.__name__: list(m.model_fields) for m in RECORD_MODELS},
        "view": sha(view.text),
        "view_primary": list(view.primary),
    }


def pin_of(parts: Mapping[str, object]) -> str:
    return sha(dumps(dict(parts)))


def test_the_v2_record_format_is_coupled_to_the_v2_checker_and_the_records_field_sets() -> None:
    assert RECORD_FORMAT_V2 == PINNED_FORMAT, FAILURE
    assert pin_of(decider()) == PINNED_DIGEST, FAILURE


def test_each_part_of_the_pin_changes_the_digest_when_it_changes() -> None:
    base = decider()
    seen = {pin_of(base)}
    for name, value in base.items():
        seen.add(pin_of({**base, name: [value, "changed"]}))
    assert len(seen) == len(base) + 1


def test_the_pin_covers_every_v2_rule_and_its_words_in_order() -> None:
    rules = decider()["rules"]
    assert isinstance(rules, list) and len(rules) == len(RULE_ORDER_V2) == 27
    assert [pair[0] for pair in rules] == list(RULE_ORDER_V2)
    assert all(pair[1] == message_of(pair[0]) and pair[1] for pair in rules)


def test_the_pin_changes_when_a_v2_rule_word_list_table_or_field_changes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    base = pin_of(decider())
    with monkeypatch.context() as patch:
        patch.setitem(MESSAGES_V2, "accusation_phrase", MESSAGES_V2["accusation_phrase"] + " ")
        assert pin_of(decider()) != base
    with monkeypatch.context() as patch:
        patch.setattr(ra, "ACCUSATION_PHRASES", (*ra.ACCUSATION_PHRASES, "other"))
        assert pin_of(decider()) != base
    with monkeypatch.context() as patch:
        patch.setitem(nv2.SECTION_KINDS_V2, "red_flags", frozenset({"flag"}))
        assert pin_of(decider()) != base
    with monkeypatch.context() as patch:
        patch.setitem(FIELDS_V2, "flag", (*FIELDS_V2["flag"], "window"))
        assert pin_of(decider()) != base
    with monkeypatch.context() as patch:
        patch.setattr(rt, "PREDICTION_WINDOW", rt.PREDICTION_WINDOW + 1)
        assert pin_of(decider()) != base
    assert pin_of(decider()) == base
