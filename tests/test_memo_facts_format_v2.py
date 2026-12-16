"""The format pin of memo-facts-v2 (D88, commit 3c), in the shape of test_memo_facts_format.py:
"memo-facts-v2" is coupled to the v2 set of Xiao-I built from its seven recorded results at
2026-10-31 (its digest and its bytes) and to the complete field sets of every stored model, v2's
included. A change to what a v2 set stores fails here until a decision bumps the format and this
pin together. The v1 pin is its own file and is unchanged."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from typing import get_args

from listinglens.memo.build import build_fact_set_v2
from listinglens.memo.canonical import canonical_json, dumps, fact_set_digest
from listinglens.memo.facts import FactSet
from tests.memo_results_v2 import results_v2
from tests.test_memo_policy import FIELD_SETS, memo_models

PINNED_FORMAT = "memo-facts-v2"
GOLDEN_DIGEST = "b99ca0193c69553aa93c68e2a943e505b396e44ea470ebff4f7f7484f327a933"
GOLDEN_BYTES = 83_672
PINNED_DIGEST = "fcaa05403a8690ff13b2c3b1e5f70df2bedbbfa800ed0767e7ff737f819b1834"
FAILURE = "a stored v2 fact's shape changed: a decision must bump the format first"


def parts() -> dict[str, object]:
    fact_set = build_fact_set_v2(results_v2("aixi")).facts
    return {
        "format": fact_set.format,
        "golden_digest": fact_set_digest(fact_set),
        "golden_bytes": len(canonical_json(fact_set)),
        "fields": {name: list(cls.model_fields) for name, cls in sorted(memo_models().items())},
    }


def pin_of(content: Mapping[str, object]) -> str:
    return hashlib.sha256(dumps(dict(content)).encode("ascii")).hexdigest()


def test_the_v2_format_is_coupled_to_the_built_set_and_the_field_sets() -> None:
    assert PINNED_FORMAT in get_args(FactSet.model_fields["format"].annotation)
    content = parts()
    assert content["format"] == PINNED_FORMAT, FAILURE
    assert content["golden_digest"] == GOLDEN_DIGEST, FAILURE
    assert content["golden_bytes"] == GOLDEN_BYTES, FAILURE
    assert pin_of(content) == PINNED_DIGEST, FAILURE


def test_the_pinned_field_sets_are_the_ones_the_policy_test_holds() -> None:
    fields = parts()["fields"]
    assert fields == {name: list(names) for name, names in sorted(FIELD_SETS.items())}, FAILURE


def test_each_input_of_the_pin_changes_the_digest_when_it_changes() -> None:
    content = parts()
    base = pin_of(content)
    for name in content:
        assert pin_of({**content, name: "changed"}) != base
    fields = {name: ["x"] for name in FIELD_SETS} | {"Fact": ["id"]}
    assert pin_of({**content, "fields": fields}) != base
