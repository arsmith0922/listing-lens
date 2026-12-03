"""The live smoke's list_red_flags call (D84): its two limits are the tests' own, and each
overrun of a call it measures is a finding with its id, never a failure."""

from __future__ import annotations

import importlib
from pathlib import Path
from types import ModuleType

import pytest

from tests.test_server_calls import FLAGS_WIRE_CEILING
from tests.test_server_text_limits import CLIENT_SAVE_CHARS

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


@pytest.fixture
def checks(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    return importlib.import_module("smoke_mcp_checks")


def test_the_smoke_s_limits_are_the_tests_own(checks: ModuleType) -> None:
    assert checks.FLAGS_WIRE_CEILING == FLAGS_WIRE_CEILING
    assert checks.CLIENT_SAVE_CHARS == CLIENT_SAVE_CHARS


def test_each_overrun_is_a_finding(checks: ModuleType) -> None:
    assert checks.flags_findings(CLIENT_SAVE_CHARS, FLAGS_WIRE_CEILING) == []
    found = checks.flags_findings(CLIENT_SAVE_CHARS + 1, FLAGS_WIRE_CEILING + 1)
    assert [fid for fid, _ in found] == ["save", "L4"]
    assert "50,001 characters" in found[0][1] and "60,001 bytes" in found[1][1]
    assert [fid for fid, _ in checks.flags_findings(10, FLAGS_WIRE_CEILING + 1)] == ["L4"]
