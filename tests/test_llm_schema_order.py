"""The second text form of a schema (D90): ordered_json is canonical_json's form with each
properties map in its node's required list's order, then any optional property sorted. The check
accepts either form and refuses any other order. project_model sorts unless asked for the declared
order, and v2's narrative in declared order is its sections in reading order and a claim's fields
as kind, text, refs and basis, the orders the v2 prompt states."""

from __future__ import annotations

import hashlib
import json

import pytest

from listinglens.core.errors import InputValidationError
from listinglens.llm.projector import project_model
from listinglens.llm.schema import canonical_json, check_schema_text, ordered_json
from listinglens.memo.narrative import Narrative
from listinglens.memo.narrative_v2 import SECTIONS_V2, NarrativeV2
from tests.llm_schema_support import closed, string

# Typed from the prototype the plan built with plain json, outside the code (D90).
DECLARED_V2_SHA = "576e1f8ba720a4ad6697f56a17ba04639dcf1ffd609f463860ae47fc882a718e"
SORTED_V2_SHA = "a7c813c676d4298c548e7e062a6d5f4a61ea917924a82cb11cb161206d16ca1f"
V1_SHA = "b6bfb94af4f4b237d9f4ba18ee3fea54329a8a6d704eb1f4502b58e3bd16a6ee"
CLAIM_FIELDS = ["kind", "text", "refs", "basis"]
BOOLEAN = {"type": "boolean"}


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def test_a_properties_map_follows_its_required_list_and_every_other_key_is_sorted() -> None:
    schema = closed({"zeta": string(), "alpha": BOOLEAN, "mid": string()}, title="T")
    schema["required"] = ["zeta", "alpha", "mid"]
    text = ordered_json(schema)
    assert text == (
        '{"additionalProperties":false,"properties":{"zeta":{"type":"string"},'
        '"alpha":{"type":"boolean"},"mid":{"type":"string"}},'
        '"required":["zeta","alpha","mid"],"title":"T","type":"object"}'
    )
    assert json.loads(text) == json.loads(canonical_json(schema))
    assert canonical_json(schema).index('"alpha"') < canonical_json(schema).index('"zeta"')


def test_an_optional_property_comes_after_the_required_ones_in_sorted_order() -> None:
    schema = closed({"b": string(), "a": string()})
    schema["properties"] = {"z": BOOLEAN, "b": string(), "y": BOOLEAN, "a": string()}
    schema["required"] = ["b", "a"]
    assert list(json.loads(ordered_json(schema))["properties"]) == ["b", "a", "y", "z"]
    check_schema_text(ordered_json(schema))


def test_a_property_named_like_a_keyword_is_a_name_and_its_schema_is_walked() -> None:
    inner = closed({"y": string(), "x": string()})
    schema = closed({"required": inner, "properties": BOOLEAN})
    text = ordered_json(schema)
    found = json.loads(text)
    assert list(found["properties"]) == ["required", "properties"]
    assert list(found["properties"]["required"]["properties"]) == ["y", "x"]
    assert found["properties"]["required"]["required"] == ["y", "x"]
    check_schema_text(text)


def test_definitions_union_members_and_items_are_ordered_and_definition_names_sorted() -> None:
    item = closed({"q": string(), "p": string()})
    listed = {"type": "array", "items": {"$ref": "#/$defs/Item"}}
    schema = closed({"other": {"$ref": "#/$defs/Other"}, "list": listed})
    schema["$defs"] = {"Item": item, "Other": {"anyOf": [closed({"d": BOOLEAN, "c": BOOLEAN})]}}
    found = json.loads(ordered_json(schema))
    assert list(found) == sorted(found) and list(found["$defs"]) == ["Item", "Other"]
    assert list(found["properties"]) == ["other", "list"]
    assert list(found["$defs"]["Item"]["properties"]) == ["q", "p"]
    assert list(found["$defs"]["Other"]["anyOf"][0]["properties"]) == ["d", "c"]
    check_schema_text(ordered_json(schema))
    array = closed({"rows": {"type": "array", "items": closed({"n": string(), "m": string()})}})
    rows = json.loads(ordered_json(array))["properties"]["rows"]["items"]["properties"]
    assert list(rows) == ["n", "m"]


def test_the_check_accepts_both_forms_and_refuses_any_other_order() -> None:
    schema = closed({"c": string(), "a": string(), "b": string()})
    check_schema_text(canonical_json(schema))
    check_schema_text(ordered_json(schema))
    assert canonical_json(schema) != ordered_json(schema)
    shuffled = ordered_json(schema).replace(
        '"c":{"type":"string"},"a":{"type":"string"}', '"a":{"type":"string"},"c":{"type":"string"}'
    )
    assert shuffled not in (canonical_json(schema), ordered_json(schema))
    assert json.loads(shuffled) == schema
    with pytest.raises(InputValidationError, match="the schema text is not canonical JSON"):
        check_schema_text(shuffled)
    keys_unsorted = '{"type":"object","additionalProperties":false,"properties":{},"required":[]}'
    with pytest.raises(InputValidationError, match="the schema text is not canonical JSON"):
        check_schema_text(keys_unsorted)


def test_the_projector_sorts_unless_asked_for_the_declared_order() -> None:
    assert project_model(Narrative) == project_model(Narrative, order="sorted")
    assert sha(project_model(Narrative).schema_text) == V1_SHA
    assert sha(project_model(NarrativeV2).schema_text) == SORTED_V2_SHA
    declared = project_model(NarrativeV2, order="declared")
    assert declared.dropped == project_model(NarrativeV2).dropped
    assert len(declared.schema_text) == 1_201 and sha(declared.schema_text) == DECLARED_V2_SHA


def test_v2_in_declared_order_is_the_reading_order_of_its_sections_and_its_claim_fields() -> None:
    found = json.loads(project_model(NarrativeV2, order="declared").schema_text)
    assert tuple(found["properties"]) == SECTIONS_V2 == tuple(found["required"])
    assert list(found["$defs"]["Claim"]["properties"]) == CLAIM_FIELDS
    assert list(found["$defs"]["Section"]["properties"]) == ["claims"]
    assert found == json.loads(project_model(NarrativeV2).schema_text)
    assert tuple(NarrativeV2.model_fields) == SECTIONS_V2
