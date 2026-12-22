"""The executable inventory of the three new tools (D65, D88): every field of every model the
results of get_issuer_structure, classify_pathway and list_red_flags use has one line saying what
the memo does with it, in v1's words, a dropped field with its reason. Each tool has its own table,
and a model two tools share has its lines once. v1's table and its 232 are unchanged."""

from __future__ import annotations

import inspect

from pydantic import BaseModel

from listinglens.tools import (
    models_abandonment,
    models_flags,
    models_notices,
    models_removal,
    models_route,
    models_settle,
    models_structure,
    models_warnings,
)
from tests import memo_inventory_flags, memo_inventory_route, memo_inventory_structure
from tests.test_memo_inventory import WORDS

MODULES = (
    models_structure,
    models_route,
    models_abandonment,
    models_removal,
    models_settle,
    models_flags,
    models_notices,
    models_warnings,
)
SEMICOLON = "\x3b"  # new lines hold none (3c build instruction)
TABLES = (memo_inventory_structure.LINES, memo_inventory_route.LINES, memo_inventory_flags.LINES)


def result_models() -> dict[str, type[BaseModel]]:
    found: dict[str, type[BaseModel]] = {}
    for module in MODULES:
        for name, member in inspect.getmembers(module, inspect.isclass):
            if issubclass(member, BaseModel) and member.__module__ == module.__name__:
                found[name] = member
    return found


def keys(table: str) -> list[str]:
    return [line.partition(" | ")[0] for line in table.strip().splitlines()]


def lines() -> dict[str, str]:
    found: dict[str, str] = {}
    for table in TABLES:
        for line in table.strip().splitlines():
            key, _, disposition = line.partition(" | ")
            assert key not in found, f"two lines for {key}"
            found[key] = disposition
    return found


def test_every_field_of_the_three_results_has_a_line_and_every_line_a_field() -> None:
    actual = {
        f"{name}.{field}" for name, model in result_models().items() for field in model.model_fields
    }
    table = set(lines())
    assert sorted(actual - table) == [], "a field without a decision"
    assert sorted(table - actual) == [], "a line for a field that is gone"
    assert len(actual) == 330


def test_each_tool_has_its_own_table_and_a_shared_model_its_lines_once() -> None:
    sizes = [len(keys(table)) for table in TABLES]
    assert sizes == [53, 134, 143]
    models = [{key.split(".")[0] for key in keys(table)} for table in TABLES]
    assert not (models[0] & models[1] or models[0] & models[2] or models[1] & models[2])
    assert {"SecRecordCitationView", "FormerNameView"} <= models[0]
    assert {"QuoteView", "Form25LookupView", "IpoHeaderLookupView"} <= models[1]


def test_every_line_starts_with_a_known_word_and_a_dropped_field_gives_its_reason() -> None:
    for key, disposition in lines().items():
        word = disposition.split(" ")[0].rstrip(":")
        assert word in WORDS, key
        assert SEMICOLON not in disposition, key
        if word == "dropped":
            assert disposition.startswith("dropped: ") and len(disposition) > 25, key


def test_the_three_results_start_with_the_base_fields() -> None:
    for model in (
        models_structure.GetIssuerStructureResult,
        models_route.ClassifyPathwayResult,
        models_flags.ListRedFlagsResult,
    ):
        assert list(model.model_fields)[:3] == ["company", "evaluated_on", "scope_note"]
