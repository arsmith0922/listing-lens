"""The memo command end to end (D74, D88), with no model, no network and no SEC: the seven tools
through our own server (in process, and as a child over stdio) on the fixed day of
tests/memo_results.py, the fake model answering the v2 request with the hand-built v2 draft, the
record's time fixed. The v2 page and plain text are pinned to the byte on both paths, record.json
is a v2 record as record_json writes it, the console says what was made, and nothing leaves the
machine. Also: the
entry point, --help without a key, the arguments the tools are sent, and the Budget's arithmetic.
D89's replay of run 3's two agmh recordings through the command was retired by D90, whose declared
schema changed the command's first request: the rejection stays pinned on the recordings in
tests/test_llm_recordings_run3.py. Beside the golden, run 4's passing agmh.one draft is replayed
through the command (D91), whose first request it answers byte for byte. Its page and text are
pinned since D92 dropped the writer's two quotation marks around the route's phrase, and putting
them back gives D91's two digests."""

from __future__ import annotations

import asyncio
import hashlib
import html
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
from listinglens.memo.narrative_v2 import NarrativeV2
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
HTML = "e7a6da6f495d81c6b345f16fbac7fdf2c16e364627b1f27929dac174ac7f8fe1"
TEXT = "792740103bf4976cda6e2514b190328a937fa9b5f382ed31fa6d6c369783c059"
FOLDER = "AGMH-20261122T120000Z"
COST = "Cost: 0.04550750 dollars, 12,141 tokens, price table version 1. Model calls made: 1."
RUN4_AGMH = (
    REPO / "tests" / "fixtures" / "llm" / "live_writer" / "run-4" / "memo.writer-878470243a02.json"
)
# The replay's cost line (12,274 input, 4,158 output and 3,742 cache-read tokens, D89's count), and
# its record's size and sha256 (D91), and its page's and text's (D92). D91's page and text held the
# writer's two marks around the route's phrase, which the program now drops.
REPLAY_COST = "Cost: 0.06650220 dollars, 20,174 tokens, price table version 1. Model calls made: 1."
REPLAY_RECORD = (93_813, "ec08c60cc4df229a280afc3da5f56ff444df86b2d5acf5a680e6cf0b6e125a2f")
REPLAY_PAGE = (49_489, "42864cd952c748655c8e1c4542ab475185fa8a6238ab5f2597a348bb85d70226")
REPLAY_TEXT = (22_044, "e55a159f4d663ed3e48635f8857e6cc03d4b574b81b3d971c103359c192a93bd")
D91_PAGE = (49_501, "77637895278cf0c2b2564fd46aecfaaeddc7d99afc61acbbec4798cf9dfa9b48")
D91_TEXT = (22_046, "244cdc74c818b37be3f5259dad97409846f158e132f775111a56f2dd5da2997e")
PHRASE = '"this is an initial public offering"'


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sized(text: str) -> tuple[int, str]:
    data = text.encode("ascii")
    return len(data), hashlib.sha256(data).hexdigest()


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


def test_the_command_makes_the_memo_of_run_4s_agmh_draft_beside_the_golden(
    memo_folder: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The fake client holds only run 4's agmh.one recording, and the command's first request is
    that recording's byte for byte, so the memo is the one a real model draft makes. Its record is
    pinned, and its page and text: the route's phrase stands between one pair of quotation marks,
    the program's, and the writer's two marks put back around it give D91's page and text."""
    recording = load_recording(RUN4_AGMH)
    model = Model((recording,))
    code = command.main(
        [*AGMH, "--out", "out"],
        open_tools=in_process(tmp_path),
        model_source=model,
        now=fixed_clock,
    )
    captured = capsys.readouterr()
    assert (code, captured.err) == (0, "")
    assert model.client is not None and model.client.unused() == ()
    fingerprint = recording.fingerprint
    assert model.client.calls == (("bound", fingerprint), ("complete", fingerprint))
    assert fingerprint.startswith("878470243a02")
    (folder,) = (memo_folder / "out").iterdir()
    assert folder.name == FOLDER
    assert sorted(p.name for p in folder.iterdir()) == ["memo.html", "memo.txt", "record.json"]
    for name in ("memo.html", "memo.txt", "record.json"):
        content = (folder / name).read_bytes()
        assert content.isascii() and b"\r" not in content
    text = (folder / "memo.txt").read_text("ascii")
    assert captured.out == text + REPLAY_COST + "\n" + f"Saved in {Path('out') / FOLDER}\n"
    data = (folder / "record.json").read_bytes()
    record = MemoRecordV2.model_validate_json(data)
    assert data == record_json(record).encode("ascii")
    assert (len(data), hashlib.sha256(data).hexdigest()) == REPLAY_RECORD
    assert record.narrative == NarrativeV2.model_validate_json(recording.response.text)
    page = (folder / "memo.html").read_text("ascii")
    assert (sized(page), sized(text)) == (REPLAY_PAGE, REPLAY_TEXT)
    doubled = f'"{PHRASE}"'
    assert (text.count(PHRASE), page.count(html.escape(PHRASE))) == (1, 1)
    assert '""' not in text and html.escape('""') not in page
    assert sized(text.replace(PHRASE, doubled)) == D91_TEXT
    assert sized(page.replace(html.escape(PHRASE), html.escape(doubled))) == D91_PAGE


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
    the three tiers in full: 25,764 tokens, run 3's count plus the 135 grown since (D90), the same
    estimate the drafting script's budget test makes) and a retry bounded by it plus the whole
    output limit and 2,000 tokens for the retry turn, priced by the Meter's own rule."""
    assert Budget(max_attempts=2, max_tokens=120_000, max_dollars=Decimal("1.00")) == command.BUDGET
    prices = load_price_table().prices_for("claude-sonnet-5-5")
    first, retry = bound(25_764), bound(25_764 + 12_000 + 2_000)
    assert (first, retry) == (28_597, 43_997)
    worst_first = worst_case_cost(prices, input_bound=first, max_tokens=12_000)
    worst_retry = worst_case_cost(prices, input_bound=retry, max_tokens=12_000)
    assert (worst_first, worst_retry) == (Decimal("0.23438800"), Decimal("0.29598800"))
    assert worst_first + worst_retry == Decimal("0.53037600") <= command.BUDGET.max_dollars
    tokens_before_retry = (25_764 + 12_000) + retry + 12_000
    assert tokens_before_retry == 93_761 <= command.BUDGET.max_tokens
