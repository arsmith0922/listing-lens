"""The memo command end to end (D74, D88), with no model, no network and no SEC: the seven tools
through our own server (in process, and as a child over stdio) on the fixed day of
tests/memo_results.py, the fake model answering the v2 request with the hand-built v2 draft, the
record's time fixed. The v2 page and plain text are pinned to the byte on both paths, record.json
is a v2 record as record_json writes it, the console says what was made, and nothing leaves the
machine. Also: the
entry point, --help without a key, the arguments the tools are sent, the Budget's arithmetic, and
run 3's two agmh recordings replayed through the command (D89)."""

from __future__ import annotations

import asyncio
import hashlib
import tomllib
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from mcp.client.stdio import StdioServerParameters

from listinglens.llm import load_price_table, load_recording
from listinglens.llm.anthropic_client import BOUND_MARGIN_PERCENT, BOUND_PAD_TOKENS
from listinglens.llm.budget import Budget
from listinglens.llm.cost import worst_case_cost
from listinglens.memo.results import ToolName
from listinglens.workflow import command
from listinglens.workflow.mcp_client import SERVER_ARGS
from listinglens.workflow.record_v2 import MemoRecordV2, record_json
from listinglens.workflow.run import ToolCaller
from tests.command_support import (
    AGMH,
    CONTACT,
    KEY_CANARY,
    REPO,
    Broken,
    Model,
    as_child,
    fixed_clock,
    in_process,
    memo_folder,
)
from tests.server_support import Stack
from tests.stdio_recorded_server import STDERR_CANARY
from tests.tools_stack import recorded_routes

__all__ = ["memo_folder"]
HTML = "a9ab0be0ff95816b41882d47ee49309ea5bf81084aecce3f56bd8c1a35e9f0cc"
TEXT = "792740103bf4976cda6e2514b190328a937fa9b5f382ed31fa6d6c369783c059"
FOLDER = "AGMH-20261122T120000Z"
COST = "Cost: 0.04550750 dollars, 12,141 tokens, price table version 1. Model calls made: 1."


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def assert_the_oracle(out: Path, stdout: str) -> None:
    (folder,) = out.iterdir()
    assert folder.name == FOLDER
    assert sorted(p.name for p in folder.iterdir()) == ["memo.html", "memo.txt", "record.json"]
    assert (sha(folder / "memo.html"), sha(folder / "memo.txt")) == (HTML, TEXT)
    data = (folder / "record.json").read_bytes()
    record = MemoRecordV2.model_validate_json(data)
    assert data == record_json(record).encode("ascii") and len(data) == 91_700
    for name in ("memo.html", "memo.txt", "record.json"):
        content = (folder / name).read_bytes()
        assert content.isascii() and b"\r" not in content
    text = (folder / "memo.txt").read_text("ascii")
    assert stdout == text + COST + "\n" + f"Saved in {Path('out') / FOLDER}\n"


def test_the_command_makes_the_golden_memo_through_the_server_in_process(
    memo_folder: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    stack, model = Stack(), Model()
    code = command.main(
        [*AGMH, "--out", "out"],
        open_tools=in_process(tmp_path, stack),
        model_source=model,
        now=fixed_clock,
    )
    captured = capsys.readouterr()
    assert (code, captured.err) == (0, "")
    assert_the_oracle(memo_folder / "out", captured.out)
    assert model.client is not None and model.client.unused() == ()
    assert [kind for kind, _ in model.client.calls] == ["bound", "complete"]
    assert stack.routed is not None and stack.routed.requested
    assert set(stack.routed.requested) <= set(recorded_routes())
    assert CONTACT not in captured.out and KEY_CANARY not in captured.out
    with pytest.raises(RuntimeError):
        asyncio.get_running_loop()


def test_the_command_makes_the_same_memo_through_the_server_as_a_child_over_stdio(
    memo_folder: Path,
    tmp_path: Path,
    capfd: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The child refuses to start if a key reached its environment, and writes a canary to its
    stderr, which the command discards."""
    monkeypatch.setenv("LISTINGLENS_ANTHROPIC_API_KEY", KEY_CANARY)
    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY_CANARY)
    cache = tmp_path / "child-cache"
    cache.mkdir()
    model = Model()
    code = command.main(
        [*AGMH, "--out", "out"], open_tools=as_child(cache), model_source=model, now=fixed_clock
    )
    captured = capfd.readouterr()
    assert (code, captured.err) == (0, "")
    assert_the_oracle(memo_folder / "out", captured.out)
    assert STDERR_CANARY not in captured.out + captured.err
    assert model.client is not None and model.client.unused() == ()


class Recorder:
    """A tool caller that writes down what each tool was sent and passes the call on."""

    def __init__(self, inner: ToolCaller) -> None:
        self.inner = inner
        self.sent: list[tuple[str, dict[str, str | int]]] = []

    async def call(self, tool: ToolName, arguments: Mapping[str, str | int]) -> str:
        self.sent.append((tool, dict(arguments)))
        return await self.inner.call(tool, arguments)


def test_the_tools_are_sent_the_validated_arguments_and_the_resolved_cik(
    memo_folder: Path, tmp_path: Path
) -> None:
    opener = in_process(tmp_path)
    recorders: list[Recorder] = []

    @asynccontextmanager
    async def recording() -> AsyncIterator[ToolCaller]:
        async with opener() as tools:
            recorders.append(Recorder(tools))
            yield recorders[-1]

    argv = ["--cik", "1705402", "--listing-type", "continued", "--pathway", "traditional_ipo"]
    command.main(
        [*argv, "--tier", "capital", "--limit", "5", "--out", "o"],
        open_tools=recording,
        model_source=Model(),
        now=fixed_clock,
    )
    padded = "0001705402"
    assert recorders[0].sent == [
        ("resolve_company", {"cik": "1705402"}),
        ("list_filings", {"cik": padded, "limit": 5}),
        ("extract_financials", {"cik": padded}),
        ("check_standards", {"cik": padded, "listing_type": "continued",
                             "pathway": "traditional_ipo", "tier": "capital"}),
        ("get_issuer_structure", {"cik": padded}),
        ("classify_pathway", {"cik": padded}),
        ("list_red_flags", {"cik": padded}),
    ]  # fmt: skip


def test_without_injected_tools_the_command_starts_our_server_with_its_own_settings(
    memo_folder: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[StdioServerParameters] = []

    def capture(params: StdioServerParameters) -> Broken:
        seen.append(params)
        return Broken()

    monkeypatch.setattr(command, "stdio_tools", capture)
    code = command.main([*AGMH, "--out", "out"], model_source=Model(), now=fixed_clock)
    assert code == 4 and len(seen) == 1
    assert seen[0].args == list(SERVER_ARGS) and seen[0].cwd == str(tmp_path / "cache")
    assert seen[0].env == {
        "SEC_EDGAR_CONTACT": CONTACT, "LISTINGLENS_CACHE_DIR": str(tmp_path / "cache")
    }  # fmt: skip


def test_help_needs_no_key_and_the_entry_point_is_in_the_project(
    memo_folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert command.main(["--help"]) == 0
    assert capsys.readouterr().out.startswith("usage: listinglens-memo")
    project = tomllib.loads((REPO / "pyproject.toml").read_text("utf-8"))["project"]
    assert project["scripts"] == {
        "listinglens-server": "listinglens.server.startup:main",
        "listinglens-memo": "listinglens.workflow.command:main",
    }
    assert "/memos/" in (REPO / ".gitignore").read_text("utf-8").splitlines()


def test_the_record_time_is_utc_in_whole_seconds() -> None:
    now = command._now()
    assert now.microsecond == 0 and now.utcoffset() == timedelta(0)


def bound(count: int) -> int:
    return (count * (100 + BOUND_MARGIN_PERCENT) + 99) // 100 + BOUND_PAD_TOKENS


def test_the_budget_holds_a_first_call_and_its_retry_before_either_is_sent() -> None:
    """The largest first prompt a v2 run can send (trans_american.three, an initial listing with
    the three tiers in full: 25,779 tokens by D88's fit on run 2's counted bounds, the same estimate
    the drafting script's budget test makes) and a retry bounded by it plus the whole output limit
    and 2,000 tokens for the retry turn, priced by the Meter's own rule."""
    assert Budget(max_attempts=2, max_tokens=120_000, max_dollars=Decimal("1.00")) == command.BUDGET
    prices = load_price_table().prices_for("claude-sonnet-5-5")
    first, retry = bound(25_779), bound(25_779 + 12_000 + 2_000)
    assert (first, retry) == (28_613, 44_013)
    worst_first = worst_case_cost(prices, input_bound=first, max_tokens=12_000)
    worst_retry = worst_case_cost(prices, input_bound=retry, max_tokens=12_000)
    assert (worst_first, worst_retry) == (Decimal("0.234452"), Decimal("0.296052"))
    assert worst_first + worst_retry == Decimal("0.530504") <= command.BUDGET.max_dollars
    tokens_before_retry = (25_779 + 12_000) + retry + 12_000
    assert tokens_before_retry == 93_792 <= command.BUDGET.max_tokens


# Run 3's agmh.one recordings (D89): the first attempt and its retry, as the run made them.
RUN3 = REPO / "tests" / "fixtures" / "llm" / "live_writer" / "run-3"
RUN3_AGMH = ("memo.writer-ea26c5d46a38.json", "memo.writer_retry-eb989719dd41.json")
REJECTED_LINES = [
    "No memo: the draft failed the checker twice (quantity_word).",
    "Cost: 0.07555460 dollars, 35,314 tokens, price table version 1. Model calls made: 2.",
]


def test_run_3s_agmh_recordings_replayed_through_the_command_save_nothing_and_exit_6(
    memo_folder: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Run 3 has no passing agmh draft, so the golden test keeps the hand-built one (D89). The
    command's own first request and its retry are run 3's two agmh requests, byte for byte, so
    the fake client answers both from the recordings. The retry fails the checker on one quantity
    word, and the command stops with the rule and the cost of the two calls the run recorded."""
    first, retry = (load_recording(RUN3 / name) for name in RUN3_AGMH)
    model = Model((first, retry))
    code = command.main(
        [*AGMH, "--out", "out"],
        open_tools=in_process(tmp_path),
        model_source=model,
        now=fixed_clock,
    )
    captured = capsys.readouterr()
    assert (code, captured.out, captured.err.splitlines()) == (6, "", REJECTED_LINES)
    out = memo_folder / "out"
    assert not out.exists() or list(out.iterdir()) == []
    assert model.client is not None and model.client.unused() == ()
    assert [(kind, fingerprint[:12]) for kind, fingerprint in model.client.calls] == [
        ("bound", "ea26c5d46a38"),
        ("complete", "ea26c5d46a38"),
        ("bound", "eb989719dd41"),
        ("complete", "eb989719dd41"),
    ]
