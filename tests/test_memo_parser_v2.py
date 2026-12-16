"""parse_tool_result for all seven tools (D88, commit 3c): each recorded result of the nine
companies parses as its own tool's model and re-dumps byte for byte, and a name that is none of the
seven is refused in fixed words."""

from __future__ import annotations

from typing import cast

import pytest

from listinglens.core.errors import ToolResultRejected
from listinglens.memo.results import MODELS, ToolName, parse_tool_result
from tests.memo_results_v2 import COMPANIES, texts_v2

TOOLS: dict[str, ToolName] = {
    "resolve": "resolve_company",
    "filings": "list_filings",
    "financials": "extract_financials",
    "check": "check_standards",
    "structure": "get_issuer_structure",
    "route": "classify_pathway",
    "flags": "list_red_flags",
}


@pytest.mark.parametrize("call", list(TOOLS))
def test_each_tools_recorded_results_parse_and_reserialize_byte_for_byte(call: str) -> None:
    tool = TOOLS[call]
    for label in COMPANIES:
        text = texts_v2()[label][call]
        parsed = parse_tool_result(tool, text)
        assert type(parsed) is MODELS[tool], (label, call)
        assert parsed.model_dump_json(by_alias=True) == text, (label, call)


def test_a_name_that_is_none_of_the_seven_tools_is_refused() -> None:
    with pytest.raises(ToolResultRejected) as caught:
        parse_tool_result(cast(ToolName, "get_filing"), "{}")
    assert (caught.value.tool, caught.value.field) == ("get_filing", "<tool>")
    assert caught.value.detail == "it is not one of the seven tools"


def test_a_result_of_one_new_tool_is_refused_as_another() -> None:
    text = texts_v2()["agmh"]["route"]
    with pytest.raises(ToolResultRejected) as caught:
        parse_tool_result("list_red_flags", text)
    assert caught.value.tool == "list_red_flags"
