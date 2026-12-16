"""The quote table of a memo-facts-v2 set (D88, ruling 1, commit 3c): each entry is its flag's tool
quote copied by model_dump, byte for byte, curly quotation marks, tabs and edge spaces included,
and no quote of any of the seven results reaches the writer's view, its v2 user turn or a fact's
value (the leak test, D53 and D66, rerun on the v2 user turn in commit 4)."""

from __future__ import annotations

import json
from functools import cache

import pytest

from listinglens.memo.build import build_fact_set_v2
from listinglens.memo.facts import FactSet
from listinglens.memo.ids import flag_id
from listinglens.memo.prompt_v2 import user_turn_v2
from listinglens.memo.results import parse_tool_result
from listinglens.memo.values_v2 import FlagValue
from listinglens.memo.view import build_writer_view
from listinglens.tools.models_flags import ListRedFlagsResult
from tests.memo_results_v2 import COMPANIES, assemble_v2, results_v2, texts_v2

LEFT_QUOTE = "\u201c"


@cache
def built(label: str) -> FactSet:
    return build_fact_set_v2(results_v2(label)).facts


def tool_quotes(flags: ListRedFlagsResult, fact_set: FactSet) -> dict[str, dict[str, object]]:
    """Each quoted tool flag's quote, dumped, under the id of its flag fact."""
    values = {fact.id: fact.value for fact in fact_set.facts if isinstance(fact.value, FlagValue)}
    found: dict[str, dict[str, object]] = {}
    for view in (*flags.flags, *flags.history):
        if view.quote is None:
            continue
        keys = [
            key
            for key, value in values.items()
            if (value.flag, value.on) == (view.kind, view.on)
            and key == flag_id(value, str(view.filing.accession_no))
        ]
        (key,) = keys
        found[key] = view.quote.model_dump()
    return found


def anchors(document: object) -> list[str]:
    """Every anchor_text anywhere in a dumped result."""
    if isinstance(document, dict):
        own = [document["anchor_text"]] if "anchor_text" in document else []
        return own + [text for item in document.values() for text in anchors(item)]
    if isinstance(document, list):
        return [text for item in document for text in anchors(item)]
    return []


@pytest.mark.parametrize("label", list(COMPANIES))
def test_each_entry_is_its_tool_quote_byte_for_byte(label: str) -> None:
    fact_set = built(label)
    wanted = tool_quotes(results_v2(label).flags, fact_set)
    assert {key: quote.model_dump() for key, quote in fact_set.quotes.items()} == wanted


def test_the_recorded_quotes_keep_their_curly_marks_and_tabs() -> None:
    texts = [quote.anchor_text for label in COMPANIES for quote in built(label).quotes.values()]
    assert len(texts) == 45  # 16 + 7 + 10 + 2 + 4 + 6
    assert sum(text.count(LEFT_QUOTE) for text in texts) > 0
    assert any("\t" in text for text in texts)
    every = [
        text
        for label in COMPANIES
        for result in texts_v2()[label].values()
        for text in anchors(json.loads(result))
    ]
    assert len(every) == 86  # every quote of the 63 results, each walked by the leak test


@pytest.mark.parametrize("label", list(COMPANIES))
def test_no_quote_of_the_seven_results_reaches_the_writer_or_a_fact(label: str) -> None:
    found = [text for text in texts_v2()[label].values() for text in anchors(json.loads(text))]
    fact_set = built(label)
    view = build_writer_view(fact_set).text
    turn = user_turn_v2(build_writer_view(fact_set))
    plain = "\n".join(json.dumps(json.loads(row), ensure_ascii=False) for row in view.splitlines())
    values = [
        json.dumps(fact.value.model_dump(mode="json"), ensure_ascii=False)
        for fact in fact_set.facts
    ]
    hits = [
        text
        for text in found
        if text in view or text in turn or text in plain or any(text in v for v in values)
    ]
    assert hits == []


def test_an_edge_space_and_a_tab_in_a_quote_are_kept() -> None:
    """No recorded quote starts or ends with a space, so one is edited in and parsed by its own
    tool model, which takes it."""
    recorded = dict(texts_v2()["agmh"])
    document = json.loads(recorded["flags"])
    quote = document["flags"][0]["quote"]
    quote["anchor_text"] = quote["anchor_text"] + " \t"
    recorded["flags"] = json.dumps(document)
    results = assemble_v2(recorded)
    assert results.flags == parse_tool_result("list_red_flags", recorded["flags"])
    fact_set = build_fact_set_v2(results).facts
    (key,) = [key for key, q in fact_set.quotes.items() if q.anchor_text.endswith(" \t")]
    assert fact_set.quotes[key].model_dump() == quote
