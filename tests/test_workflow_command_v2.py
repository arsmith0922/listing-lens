"""The memo command on seven tools and v2 (D88, commit 6a): a run whose calls cross midnight UTC
stops with the approved day line, exit 4 and nothing saved. A refusal or an error from any of the
three newer tools stops the memo with exit 4, never a memo with a section missing. A saved memo's
record is memo-record-v2 as record_json writes it. A draft the checker fails twice names its rules
in sorted order."""

from __future__ import annotations

import hashlib
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from mcp import Client

from listinglens.core.errors import ToolCallFailed
from listinglens.memo.prompt_v2 import SYSTEM_PROMPT_V2
from listinglens.memo.results import ToolName
from listinglens.memo.statements_v2 import STATEMENT_IDS_V2
from listinglens.workflow import command
from listinglens.workflow.mcp_client import McpTools
from listinglens.workflow.record_v2 import MemoRecordV2, load_record, record_json
from listinglens.workflow.run import OpenTools, ToolCaller
from tests.command_support import (
    AGMH,
    Model,
    fixed_clock,
    in_process,
    memo_folder,
    replies,
    swapped,
)
from tests.memo_results import DAY1
from tests.memo_results_v2 import NEXT_DAY
from tests.server_support import recorded_server
from tests.trace_support import spoiled_draft

__all__ = ["memo_folder"]
NEWER: tuple[ToolName, ...] = ("get_issuer_structure", "classify_pathway", "list_red_flags")
# The approved day line (116 characters), typed fresh.
DAY_LINE = (
    "No memo: the tools answered on two different days, because the run crossed midnight UTC. "
    "Run listinglens-memo again."
)


class TwoDays:
    """The first four calls answered on one day and the three newer calls on the next."""

    def __init__(self, today: ToolCaller, tomorrow: ToolCaller) -> None:
        self.today, self.tomorrow = today, tomorrow

    async def call(self, tool: ToolName, arguments: Mapping[str, str | int]) -> str:
        return await (self.tomorrow if tool in NEWER else self.today).call(tool, arguments)


def two_days(tmp_path: Path) -> OpenTools:
    @asynccontextmanager
    async def opened() -> AsyncIterator[ToolCaller]:
        async with (
            Client(recorded_server(tmp_path / "today", start=DAY1)) as today,
            Client(recorded_server(tmp_path / "tomorrow", start=NEXT_DAY)) as tomorrow,
        ):
            yield TwoDays(McpTools(today), McpTools(tomorrow))

    return opened


class Failing:
    """Passes calls on, but one tool answers with an error."""

    def __init__(self, inner: ToolCaller, tool: ToolName) -> None:
        self.inner, self.tool = inner, tool

    async def call(self, tool: ToolName, arguments: Mapping[str, str | int]) -> str:
        if tool == self.tool:
            raise ToolCallFailed(tool, "it answered with an error")
        return await self.inner.call(tool, arguments)


def failing(tmp_path: Path, tool: ToolName) -> OpenTools:
    opener = in_process(tmp_path)

    @asynccontextmanager
    async def opened() -> AsyncIterator[ToolCaller]:
        async with opener() as tools:
            yield Failing(tools, tool)

    return opened


def run(
    folder: Path, opener: OpenTools, capsys: pytest.CaptureFixture[str], model: Model | None = None
) -> tuple[int, str, str]:
    code = command.main(
        [*AGMH, "--out", "out"], open_tools=opener, model_source=model or Model(), now=fixed_clock
    )
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_a_run_whose_calls_cross_midnight_utc_stops_with_the_day_line_and_saves_nothing(
    memo_folder: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert len(DAY_LINE) == 116
    code, out, err = run(memo_folder, two_days(tmp_path), capsys)
    assert (code, out, err) == (4, "", DAY_LINE + "\n")  # no cost line: no model was asked
    assert not (memo_folder / "out").exists() or not any((memo_folder / "out").iterdir())


@pytest.mark.parametrize("tool", NEWER)
def test_a_newer_tools_refusal_or_error_stops_the_memo_with_exit_4(
    memo_folder: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str], tool: ToolName
) -> None:
    code, out, err = run(memo_folder, swapped(tmp_path / "refused", tool, None), capsys)
    assert (code, out) == (4, "") and err.startswith(f"No memo: the result of {tool} was refused (")
    code, out, err = run(memo_folder, failing(tmp_path / "error", tool), capsys)
    assert (code, out, err) == (4, "", f"No memo: the tool {tool} returned an error.\n")
    assert not (memo_folder / "out").exists() or not any((memo_folder / "out").iterdir())


def test_the_saved_record_is_memo_record_v2_as_record_json_writes_it(
    memo_folder: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _, _ = run(memo_folder, in_process(tmp_path), capsys)
    (folder,) = (memo_folder / "out").iterdir()
    text = (folder / "record.json").read_text("ascii")
    record = load_record(text)
    assert code == 0 and isinstance(record, MemoRecordV2) and record_json(record) == text
    assert (record.format, record.fact_set.format) == ("memo-record-v2", "memo-facts-v2")
    assert record.statements == STATEMENT_IDS_V2 and record.attempts == 1
    assert record.writer.prompt_sha256 == hashlib.sha256(SYSTEM_PROMPT_V2.encode()).hexdigest()


def test_a_draft_failing_the_checker_twice_names_its_rules_in_sorted_order(
    memo_folder: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, err = run(memo_folder, in_process(tmp_path), capsys, Model(replies(spoiled_draft())))
    assert (code, out) == (6, "")
    assert err.splitlines() == [
        "No memo: the draft failed the checker twice (digit_in_text, quantity_word).",
        "Cost: 0.09101500 dollars, 24,282 tokens, price table version 1. Model calls made: 2.",
    ]
