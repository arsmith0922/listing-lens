"""The live smoke's calls for AGM Group (D84, D88): get_issuer_structure, classify_pathway and
list_red_flags in the memo's order, each read by its own model. Their limits are the tests' own,
and each overrun of a call it measures is a finding with its id, never a failure."""

from __future__ import annotations

import asyncio
import importlib
from pathlib import Path
from types import ModuleType

import pytest
from mcp import Client
from mcp.types import CallToolResult

from tests.memo_results import DAY1
from tests.server_support import recorded_server
from tests.test_server_calls import FLAGS_WIRE_CEILING, ROUTE_WIRE_CEILING, STRUCTURE_WIRE_CEILING
from tests.test_server_text_limits import CLIENT_SAVE_CHARS

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
SECRET = "canary-3f9a@example.com"


@pytest.fixture
def checks(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    return importlib.import_module("smoke_mcp_checks")


@pytest.fixture
def smoke(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    return importlib.import_module("smoke_mcp")


def test_the_smoke_s_limits_are_the_tests_own(checks: ModuleType) -> None:
    assert checks.FLAGS_WIRE_CEILING == FLAGS_WIRE_CEILING
    assert checks.CLIENT_SAVE_CHARS == CLIENT_SAVE_CHARS
    assert checks.STRUCTURE_WIRE_CEILING == STRUCTURE_WIRE_CEILING
    assert checks.ROUTE_WIRE_CEILING == ROUTE_WIRE_CEILING


def test_each_overrun_is_a_finding(checks: ModuleType) -> None:
    assert checks.flags_findings(CLIENT_SAVE_CHARS, FLAGS_WIRE_CEILING) == []
    found = checks.flags_findings(CLIENT_SAVE_CHARS + 1, FLAGS_WIRE_CEILING + 1)
    assert [fid for fid, _ in found] == ["save", "L4"]
    assert "50,001 characters" in found[0][1] and "85,001 bytes" in found[1][1]
    assert [fid for fid, _ in checks.flags_findings(10, FLAGS_WIRE_CEILING + 1)] == ["L4"]


def test_the_structure_and_route_overruns_are_s4_and_r4_in_l4s_words(checks: ModuleType) -> None:
    assert checks.wire_findings("get_issuer_structure", STRUCTURE_WIRE_CEILING) == []
    assert checks.wire_findings("classify_pathway", ROUTE_WIRE_CEILING) == []
    assert checks.wire_findings("get_issuer_structure", STRUCTURE_WIRE_CEILING + 1) == [
        ("S4", "14,001 bytes on the wire against the 14,000 ceiling")
    ]
    assert checks.wire_findings("classify_pathway", ROUTE_WIRE_CEILING + 1) == [
        ("R4", "32,001 bytes on the wire against the 32,000 ceiling")
    ]
    (_, l4), *_ = checks.flags_findings(10, FLAGS_WIRE_CEILING + 1)
    assert l4 == "85,001 bytes on the wire against the 85,000 ceiling"


class Spy:
    """Passes each call to the real client and keeps its tool name and arguments."""

    def __init__(self, client: Client) -> None:
        self.client = client
        self.sent: list[tuple[str, dict[str, str]]] = []

    async def call_tool(self, name: str, arguments: dict[str, str]) -> CallToolResult:
        self.sent.append((name, dict(arguments)))
        return await self.client.call_tool(name, arguments)


def test_the_three_agmh_calls_are_made_in_the_memos_order_and_each_is_read_and_measured(
    smoke: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run = importlib.import_module("smoke_mcp_run")
    rep = run.Report(SECRET)

    async def go() -> list[tuple[str, dict[str, str]]]:
        async with Client(recorded_server(tmp_path, start=DAY1)) as client:
            spy = Spy(client)
            await smoke.smoke_agmh(rep, spy)
            return spy.sent

    sent = asyncio.run(go())
    tools = ["get_issuer_structure", "classify_pathway", "list_red_flags"]
    assert sent == [(tool, {"cik": "1705402"}) for tool in tools]
    assert [label for label, *_ in rep.rows] == [f"AGMH {tool}" for tool in tools]
    assert [wire for _, _, wire, _ in rep.rows] == [6_294, 21_512, 79_711]  # the suite's wire_bytes
    assert (rep.failures, rep.findings) == ([], [])
    printed = capsys.readouterr().out
    assert printed.count("  PASS  AGMH ") == 3 and "FINDING" not in printed


def test_an_overrun_on_a_newer_call_is_a_finding_never_a_failure(
    smoke: ModuleType, checks: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(checks.OWN_CEILINGS, "classify_pathway", ("R4", 100))
    run = importlib.import_module("smoke_mcp_run")
    rep = run.Report(SECRET)

    async def go() -> None:
        async with Client(recorded_server(tmp_path, start=DAY1)) as client:
            await smoke.smoke_agmh(rep, client)

    asyncio.run(go())
    assert rep.failures == []
    assert rep.findings == [
        ("R4", "new", "AGMH classify_pathway: 21,512 bytes on the wire against the 100 ceiling")
    ]
